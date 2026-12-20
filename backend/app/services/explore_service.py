from __future__ import annotations

import hashlib
import time
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app import models
from app.engines.extraction import extract_with_rules
from app.engines.normalization import normalize_field_value
from app.services.product_matching_service import build_exact_variant_key, match_shopping_listings
from app.services.shopping_search_service import execute_shopping_search

# Simple bounded in-memory TTL cache for Explore queries (avoids hitting API rate limits on filter/sort tweaks)
_EXPLORE_CACHE: Dict[str, tuple[float, Dict[str, Any]]] = {}
_CACHE_TTL_SECONDS = 120
_MAX_CACHE_ENTRIES = 100


def _cache_key(
    owner_id: int,
    query: str,
    category: Optional[str],
    brand: Optional[str],
    direct_urls: List[str],
    include_demo: bool,
) -> str:
    raw = f"{owner_id}|{query.strip().lower()}|{(category or '').lower()}|{(brand or '').lower()}|{','.join(sorted(direct_urls))}|{include_demo}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _deduplicate_listings(listings: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    seen: set[str] = set()
    out: List[Dict[str, Any]] = []
    for item in listings:
        fp = (
            f"{(item.get('platform') or '').lower()}|"
            f"{(item.get('sku') or item.get('product_url') or item.get('title') or '').strip().lower()}|"
            f"{item.get('ram') or ''}|{item.get('storage') or ''}"
        )
        if fp in seen:
            continue
        seen.add(fp)
        out.append(item)
    return out


def _enrich_listing(item: Dict[str, Any]) -> Dict[str, Any]:
    specs = item.get("specs") or {}
    # Extract deterministic fields if not already populated
    raw_text = item.get("raw_text") or ""
    if raw_text and not specs.get("processor"):
        ext = extract_with_rules(raw_text, source_title=item.get("platform") or "Listing")
        for sp in ext.get("specifications", []):
            fk = sp.get("field_key")
            if fk and fk not in specs and sp.get("raw_value"):
                specs[fk] = sp["raw_value"]
    enriched = dict(item)
    enriched["specs"] = specs
    enriched["variant_key"] = build_exact_variant_key(item)
    # Only surface verified fields; never fabricate original_price, discount, rating, or availability
    enriched["availability"] = specs.get("availability") or ("In stock (listed)" if item.get("price_inr") is not None else "Check retailer")
    enriched["original_price_inr"] = specs.get("original_price_inr")
    enriched["discount_pct"] = specs.get("discount_pct")
    enriched["rating"] = specs.get("rating")
    enriched["review_count"] = specs.get("review_count")
    return enriched


def explore_search(
    db: Session,
    owner_id: int,
    query: str,
    category: Optional[str] = None,
    brand: Optional[str] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    retailer: Optional[str] = None,
    availability: Optional[str] = None,
    sort: str = "relevance",
    direct_urls: Optional[List[str]] = None,
    include_demo: bool = False,
) -> Dict[str, Any]:
    urls = [u.strip() for u in (direct_urls or []) if u.strip()]
    ck = _cache_key(owner_id, query, category, brand, urls, include_demo)
    now = time.time()

    cached = _EXPLORE_CACHE.get(ck)
    if cached and (now - cached[0]) < _CACHE_TTL_SECONDS:
        base_result = cached[1]
        cache_hit = True
    else:
        base_result = execute_shopping_search(
            db=db,
            owner_id=owner_id,
            query=query,
            category=category,
            budget_inr=max_price,
            brand=brand,
            direct_urls=urls,
            include_demo=include_demo,
        )
        if len(_EXPLORE_CACHE) >= _MAX_CACHE_ENTRIES:
            _EXPLORE_CACHE.clear()
        _EXPLORE_CACHE[ck] = (now, base_result)
        cache_hit = False

    enriched = [_enrich_listing(it) for it in base_result.get("listings", [])]
    deduped = _deduplicate_listings(enriched)

    # Apply Explore filters
    filtered: List[Dict[str, Any]] = []
    for it in deduped:
        price = it.get("price_inr")
        if min_price is not None and (price is None or price < min_price):
            continue
        if max_price is not None and (price is None or price > max_price):
            continue
        if brand and brand.strip().lower() not in (it.get("brand") or it.get("title") or "").lower():
            continue
        if retailer and retailer.strip().lower() != "all":
            if retailer.strip().lower() not in (it.get("platform") or "").lower():
                continue
        if availability and availability.strip().lower() == "in_stock":
            if "check" in (it.get("availability") or "").lower() and price is None:
                continue
        filtered.append(it)

    # Sorting
    if sort == "price_asc":
        filtered.sort(key=lambda x: (x.get("price_inr") is None, x.get("price_inr") or 0.0))
    elif sort == "price_desc":
        filtered.sort(key=lambda x: (x.get("price_inr") is None, -(x.get("price_inr") or 0.0)))
    elif sort == "rating_desc":
        filtered.sort(key=lambda x: (x.get("rating") is None, -(x.get("rating") or 0.0)))

    # Recompute variant matches for filtered results
    matches = match_shopping_listings(filtered) if filtered else []

    return {
        "search_id": base_result.get("search_id"),
        "query": query,
        "category": category or "all",
        "is_demo": bool(base_result.get("is_demo")),
        "cache_hit": cache_hit,
        "total_results": len(filtered),
        "listings": filtered,
        "matches": matches,
        "coverage": base_result.get("source_coverage") or base_result.get("coverage", []),
        "available_brands": sorted({it["brand"] for it in deduped if it.get("brand")}),
        "available_retailers": sorted({it["platform"] for it in deduped if it.get("platform")}),
    }


def _listing_row_to_dict(row: models.ShoppingListing) -> Dict[str, Any]:
    return _enrich_listing(
        {
            "id": row.id,
            "platform": row.platform,
            "seller": row.seller,
            "title": row.title,
            "brand": row.brand,
            "model_number": row.model_number,
            "sku": row.sku,
            "ram": row.ram,
            "storage": row.storage,
            "colour": row.colour,
            "region_variant": row.region_variant,
            "price_inr": row.price_inr,
            "currency": row.currency,
            "image_url": row.image_url,
            "product_url": row.product_url,
            "specs": row.specs_json or {},
            "raw_text": row.raw_text or "",
            "is_demo": row.is_demo,
            "fetched_at": row.fetched_at.isoformat() if row.fetched_at else None,
        }
    )


def get_explore_product_detail(
    db: Session, owner_id: int, listing_id: int
) -> Optional[Dict[str, Any]]:
    row = db.get(models.ShoppingListing, listing_id)
    if row is None or row.owner_id != owner_id:
        return None
    primary = _listing_row_to_dict(row)
    siblings_rows = (
        db.query(models.ShoppingListing)
        .filter(
            models.ShoppingListing.search_id == row.search_id,
            models.ShoppingListing.owner_id == owner_id,
        )
        .all()
    )
    siblings = [_listing_row_to_dict(s) for s in siblings_rows]
    exact_matches = [
        s for s in siblings if s["id"] != primary["id"] and s["variant_key"] == primary["variant_key"]
    ]
    variant_warnings: List[str] = []
    for s in siblings:
        if s["id"] != primary["id"] and s["variant_key"] != primary["variant_key"]:
            diffs = []
            if s.get("ram") != primary.get("ram"):
                diffs.append(f"RAM ({s.get('ram') or 'N/A'} vs {primary.get('ram') or 'N/A'})")
            if s.get("storage") != primary.get("storage"):
                diffs.append(f"Storage ({s.get('storage') or 'N/A'} vs {primary.get('storage') or 'N/A'})")
            if s.get("region_variant") != primary.get("region_variant"):
                diffs.append(
                    f"Region ({s.get('region_variant') or 'N/A'} vs {primary.get('region_variant') or 'N/A'})"
                )
            if diffs:
                variant_warnings.append(
                    f"{s['platform']} listing '{s['title']}' is a different variant: {', '.join(diffs)}."
                )

    return {
        "listing": primary,
        "exact_retailer_matches": exact_matches,
        "variant_warnings": variant_warnings[:8],
    }


def compare_explore_listings(
    db: Session, owner_id: int, listing_ids: List[int]
) -> Dict[str, Any]:
    rows = (
        db.query(models.ShoppingListing)
        .filter(
            models.ShoppingListing.id.in_(listing_ids),
            models.ShoppingListing.owner_id == owner_id,
        )
        .all()
    )
    if len(rows) != len(listing_ids):
        raise ValueError("One or more requested listings were not found.")

    by_id = {r.id: _listing_row_to_dict(r) for r in rows}
    items = [by_id[lid] for lid in listing_ids]

    variant_keys = {it["variant_key"] for it in items}
    variant_mismatch = len(variant_keys) > 1
    variant_warning = (
        "Variant mismatch detected: selected listings differ in model, RAM, storage, colour, or region. "
        "Do not treat different hardware configurations as identical."
        if variant_mismatch
        else None
    )

    prices = [it["price_inr"] for it in items if it.get("price_inr") is not None]
    lowest_price = min(prices) if prices else None
    highest_price = max(prices) if prices else None
    price_spread = (highest_price - lowest_price) if (lowest_price is not None and highest_price is not None) else None

    spec_fields = [
        ("processor", "Processor"),
        ("ram", "RAM"),
        ("storage", "Storage"),
        ("display", "Display"),
        ("battery", "Battery"),
        ("graphics", "Graphics"),
        ("os", "Operating System"),
        ("warranty", "Warranty"),
        ("return_policy", "Return / Replacement"),
    ]

    spec_rows: List[Dict[str, Any]] = []
    conflicting_fields: List[str] = []
    missing_summary: Dict[int, List[str]] = {it["id"]: [] for it in items}

    for fk, label in spec_fields:
        values: Dict[str, str] = {}
        norm_set: set[str] = set()
        for it in items:
            raw_val = it.get(fk) or (it.get("specs") or {}).get(fk)
            if raw_val:
                val_str = str(raw_val)
                values[str(it["id"])] = val_str
                norm = normalize_field_value(fk, val_str)
                norm_set.add(str(norm.normalized or val_str).lower())
            else:
                values[str(it["id"])] = "Not available"
                missing_summary[it["id"]].append(label)
        is_conflict = len(norm_set) > 1
        if is_conflict:
            conflicting_fields.append(label)
        spec_rows.append(
            {
                "field_key": fk,
                "label": label,
                "values": values,
                "status": "DIFFERENT_VARIANT" if (is_conflict and variant_mismatch) else ("CONFLICTING" if is_conflict else ("CONSISTENT" if len(norm_set) == 1 else "MISSING")),
            }
        )

    return {
        "items": items,
        "variant_mismatch": variant_mismatch,
        "variant_warning": variant_warning,
        "pricing": {
            "lowest_price_inr": lowest_price,
            "highest_price_inr": highest_price,
            "price_spread_inr": price_spread,
        },
        "spec_rows": spec_rows,
        "conflicting_fields": conflicting_fields,
        "missing_fields_by_listing": {str(k): v for k, v in missing_summary.items()},
        "evidence_note": (
            "Specs shown are extracted directly from retrieved retailer listings. "
            "Missing fields are marked 'Not available'. Click 'Verify with VERIXA' on any listing to run full Evidence Guard and claim verification."
        ),
    }
