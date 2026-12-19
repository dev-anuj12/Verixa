from __future__ import annotations

import re
from collections import defaultdict
from typing import Any, Dict, List, Optional, Tuple

from app.engines.normalization import normalize_model_number, normalize_storage_or_ram


def _norm_str(val: Optional[str]) -> str:
    return re.sub(r"\s+", " ", (val or "").strip()).lower()


def _norm_mem(val: Optional[str]) -> str:
    if not val:
        return ""
    return normalize_storage_or_ram(val).normalized.lower()


def build_exact_variant_key(listing: Dict[str, Any]) -> Tuple[str, bool]:
    """
    Build canonical identity key separating brand, model, SKU, RAM, storage, colour, and region.
    Returns (key, is_exact_anchored).
    """
    brand = _norm_str(listing.get("brand"))
    model = normalize_model_number(listing.get("model_number")) or ""
    sku = normalize_model_number(listing.get("sku")) or ""
    ram = _norm_mem(listing.get("ram"))
    storage = _norm_mem(listing.get("storage"))
    colour = _norm_str(listing.get("colour"))
    region = (listing.get("region_variant") or "").strip().upper()

    anchor = sku or model
    if brand and anchor:
        return f"{brand}|{anchor}|{ram}|{storage}|{colour}|{region}", True
    # Fallback to normalized title + variant attributes when SKU/model is missing -> uncertain match
    title_slug = re.sub(r"[^a-z0-9]+", "-", _norm_str(listing.get("title")))[:60]
    return f"unanchored|{title_slug}|{ram}|{storage}|{colour}", False


def match_shopping_listings(listings: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Group retrieved listings by exact product variant.
    - Identical brand+model/SKU+RAM+storage+colour+region across platforms -> EXACT_MATCH
    - Missing SKU/model anchor -> POSSIBLE_MATCH (flagged for manual confirmation)
    - Same base brand/title but different RAM/storage/colour/region -> VARIANT_SEPARATED
    """
    by_key: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    key_anchored: Dict[str, bool] = {}

    for item in listings:
        key, anchored = build_exact_variant_key(item)
        by_key[key].append(item)
        key_anchored[key] = anchored

    groups: List[Dict[str, Any]] = []
    for idx, (key, items) in enumerate(by_key.items(), start=1):
        anchored = key_anchored[key]
        first = items[0]
        platforms = sorted({str(i.get("platform") or "Source") for i in items})
        if anchored and len(items) >= 2:
            status = "EXACT_MATCH"
            reason = (
                f"Matched exact brand, model/SKU, RAM, storage, colour, and region across "
                f"{len(items)} listing(s) ({', '.join(platforms)})."
            )
        elif not anchored:
            status = "POSSIBLE_MATCH"
            reason = (
                "Missing exact SKU or model number; grouped by title similarity. "
                "Manual confirmation required before treating as identical."
            )
        else:
            status = "EXACT_MATCH"
            reason = "Single distinct variant listing; isolated from differing RAM/storage/region variants."

        variant_parts = [
            p
            for p in (
                first.get("ram"),
                first.get("storage"),
                first.get("colour"),
                first.get("region_variant"),
            )
            if p
        ]
        groups.append({
            "group_index": idx,
            "canonical_key": key,
            "brand": first.get("brand"),
            "model_number": first.get("model_number"),
            "sku": first.get("sku"),
            "variant_label": " · ".join(variant_parts) if variant_parts else "Standard",
            "match_status": status,
            "listing_ids": [i["id"] for i in items],
            "reason": reason,
        })
    return groups
