from __future__ import annotations

from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app import models
from app.services.product_matching_service import match_shopping_listings
from app.services.recommendation_service import parse_nl_shopping_query, rank_listings_transparently
from app.services.shopping_source_adapters import (
    fetch_direct_product_urls,
    get_all_adapters,
    query_demo_catalog,
)


def execute_shopping_search(
    db: Session,
    owner_id: int,
    query: str,
    category: Optional[str] = None,
    budget_inr: Optional[float] = None,
    brand: Optional[str] = None,
    min_ram_gb: Optional[int] = None,
    min_storage_gb: Optional[int] = None,
    intended_usage: Optional[str] = None,
    direct_urls: Optional[List[str]] = None,
    include_demo: bool = False,
) -> Dict[str, Any]:
    """
    Run Smart Shopping search across configured authorized adapters + any user-supplied URLs.
    Never fabricates listings or pretends unconfigured platforms were searched.
    """
    nl = parse_nl_shopping_query(query)
    eff_budget = budget_inr if budget_inr is not None else nl["budget_inr"]
    eff_cat = category if (category and category != "all") else nl["category"]
    eff_ram = min_ram_gb if min_ram_gb is not None else nl["min_ram_gb"]
    eff_storage = min_storage_gb if min_storage_gb is not None else nl["min_storage_gb"]
    eff_usage = intended_usage or (", ".join(nl["usage"]) if nl["usage"] else None)

    all_listings = []
    coverage_list: List[Dict[str, Any]] = []

    for adapter in get_all_adapters():
        res, cov = adapter.search(query=query, category=eff_cat, budget_inr=eff_budget, brand=brand)
        all_listings.extend(res)
        coverage_list.append({
            "platform": cov.platform,
            "display_name": cov.display_name,
            "available": cov.available,
            "status": cov.status,
            "message": cov.message,
            "required_env_vars": cov.required_env_vars,
            "results_count": cov.results_count,
        })

    if direct_urls:
        url_res, url_cov = fetch_direct_product_urls(direct_urls)
        all_listings.extend(url_res)
        coverage_list.append({
            "platform": url_cov.platform,
            "display_name": url_cov.display_name,
            "available": url_cov.available,
            "status": url_cov.status,
            "message": url_cov.message,
            "required_env_vars": [],
            "results_count": url_cov.results_count,
        })

    if include_demo:
        demo_res, demo_cov = query_demo_catalog(query=query, category=eff_cat, budget_inr=eff_budget, brand=brand)
        all_listings.extend(demo_res)
        coverage_list.append({
            "platform": demo_cov.platform,
            "display_name": demo_cov.display_name,
            "available": demo_cov.available,
            "status": demo_cov.status,
            "message": demo_cov.message,
            "required_env_vars": [],
            "results_count": demo_cov.results_count,
        })

    search_row = models.ShoppingSearch(
        owner_id=owner_id,
        query=query.strip()[:500],
        category=eff_cat,
        budget_inr=eff_budget,
        requirements_json={
            "brand": brand,
            "min_ram_gb": eff_ram,
            "min_storage_gb": eff_storage,
            "intended_usage": eff_usage,
        },
        source_coverage_json=coverage_list,
        is_demo=bool(include_demo),
    )
    db.add(search_row)
    db.flush()

    listing_dicts: List[Dict[str, Any]] = []
    listing_rows: List[models.ShoppingListing] = []
    for item in all_listings:
        row = models.ShoppingListing(
            search_id=search_row.id,
            owner_id=owner_id,
            platform=item.platform,
            seller=item.seller,
            title=item.title[:300],
            brand=item.brand,
            model_number=item.model_number,
            sku=item.sku,
            ram=item.ram,
            storage=item.storage,
            colour=item.colour,
            region_variant=item.region_variant,
            price_inr=item.price_inr,
            currency=item.currency,
            image_url=item.image_url,
            product_url=item.product_url,
            specs_json=item.specs,
            raw_text=item.raw_text,
            is_demo=item.is_demo,
            fetched_at=item.fetched_at,
        )
        db.add(row)
        db.flush()
        listing_rows.append(row)
        listing_dicts.append({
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
            "specs": row.specs_json,
            "is_demo": row.is_demo,
            "fetched_at": row.fetched_at,
        })

    # Exact product matching
    match_groups = match_shopping_listings(listing_dicts)
    row_by_id = {r.id: r for r in listing_rows}
    saved_matches: List[Dict[str, Any]] = []
    for mg in match_groups:
        pm = models.ProductMatch(
            search_id=search_row.id,
            owner_id=owner_id,
            canonical_key=mg["canonical_key"],
            brand=mg["brand"],
            model_number=mg["model_number"],
            sku=mg["sku"],
            variant_label=mg["variant_label"],
            match_status=mg["match_status"],
            listing_ids_json=mg["listing_ids"],
            reason=mg["reason"],
        )
        db.add(pm)
        db.flush()
        for lid in mg["listing_ids"]:
            if lid in row_by_id:
                row_by_id[lid].match_group_id = pm.id
                row_by_id[lid].match_status = mg["match_status"]
        saved_matches.append({
            "id": pm.id,
            "canonical_key": pm.canonical_key,
            "brand": pm.brand,
            "model_number": pm.model_number,
            "sku": pm.sku,
            "variant_label": pm.variant_label,
            "match_status": pm.match_status,
            "listing_ids": pm.listing_ids_json,
            "reason": pm.reason,
        })

    # Transparent recommendations
    recs = rank_listings_transparently(
        listing_dicts,
        budget_inr=eff_budget,
        min_ram_gb=eff_ram,
        min_storage_gb=eff_storage,
        preferred_brand=brand,
        intended_usage=eff_usage,
    )
    saved_recs: List[Dict[str, Any]] = []
    for rec in recs:
        pr = models.ProductRecommendation(
            search_id=search_row.id,
            owner_id=owner_id,
            listing_id=rec["listing_id"],
            rank=rec["rank"],
            score_breakdown_json=rec["score_breakdown"],
            why_matches=rec["why_matches"],
            evidence_supported=rec["evidence_supported"],
            unverified_notes=rec["unverified_notes"],
            compromises=rec["compromises"],
            buyer_checks=rec["buyer_checks"],
        )
        db.add(pr)
        saved_recs.append(rec)

    db.commit()

    # Attach match_status onto returned listings
    for ld in listing_dicts:
        r = row_by_id[ld["id"]]
        ld["match_group_id"] = r.match_group_id
        ld["match_status"] = r.match_status
        ld["linked_analysis_id"] = r.linked_analysis_id

    return {
        "search_id": search_row.id,
        "query": search_row.query,
        "parsed_requirements": {
            "category": eff_cat,
            "budget_inr": eff_budget,
            "min_ram_gb": eff_ram,
            "min_storage_gb": eff_storage,
            "intended_usage": eff_usage,
            "brand": brand,
        },
        "source_coverage": coverage_list,
        "listings": listing_dicts,
        "matches": saved_matches,
        "recommendations": saved_recs,
        "is_demo": bool(include_demo),
        "created_at": search_row.created_at,
    }
