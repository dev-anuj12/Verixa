from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from app.engines.normalization import normalize_storage_or_ram


def _mem_gb(val: Optional[str]) -> Optional[float]:
    if not val:
        return None
    n = normalize_storage_or_ram(val)
    return n.numeric_value if n.unit == "GB" else None


def parse_nl_shopping_query(query: str) -> Dict[str, Any]:
    """Extract transparent budget, category, RAM/storage hints, and usage from natural language."""
    low = query.lower()
    budget: Optional[float] = None
    m = re.search(r"(?:under|below|max|within|<=?)\s*(?:₹|rs\.?|inr)?\s*([\d,]+)", low)
    if m:
        try:
            budget = float(m.group(1).replace(",", ""))
        except ValueError:
            budget = None

    category: Optional[str] = None
    if any(w in low for w in ("laptop", "ultrabook", "notebook", "macbook")):
        category = "laptop"
    elif any(w in low for w in ("phone", "smartphone", "5g", "mobile")):
        category = "smartphone"

    req_ram: Optional[int] = None
    rm = re.search(r"(\d+)\s*gb\s*ram", low)
    if rm:
        req_ram = int(rm.group(1))

    req_storage: Optional[int] = None
    sm = re.search(r"(\d+)\s*(gb|tb)\s*(?:ssd|storage)", low)
    if sm:
        val = int(sm.group(1))
        req_storage = val * 1024 if sm.group(2) == "tb" else val

    usage: List[str] = []
    for u in ("coding", "programming", "college", "gaming", "editing", "travel", "office"):
        if u in low:
            usage.append(u)

    return {
        "budget_inr": budget,
        "category": category,
        "min_ram_gb": req_ram,
        "min_storage_gb": req_storage,
        "usage": usage,
    }


def rank_listings_transparently(
    listings: List[Dict[str, Any]],
    budget_inr: Optional[float] = None,
    min_ram_gb: Optional[int] = None,
    min_storage_gb: Optional[int] = None,
    preferred_brand: Optional[str] = None,
    intended_usage: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """
    Transparent rule-based ranking (NO arbitrary AI trust scores, NO 'guaranteed best' claims).
    Ranks strictly by countable criteria:
      1. Budget & spec requirement match count
      2. Spec evidence completeness & warranty presence
      3. Price competitiveness within exact matching variants
    """
    if not listings:
        return []

    # Group prices by exact variant key to evaluate price competitiveness honestly
    prices_by_variant: Dict[str, List[float]] = {}
    for l in listings:
        key = f"{(l.get('brand') or '').lower()}|{(l.get('model_number') or l.get('title') or '').lower()}|{(l.get('ram') or '').lower()}"
        if l.get("price_inr") is not None:
            prices_by_variant.setdefault(key, []).append(float(l["price_inr"]))

    scored: List[tuple[float, Dict[str, Any]]] = []
    for l in listings:
        specs = l.get("specs") or {}
        why: List[str] = []
        supported: List[str] = []
        unverified: List[str] = []
        compromises: List[str] = []
        checks: List[str] = []

        points = 0.0
        # 1. Budget fit
        price = l.get("price_inr")
        if budget_inr is not None and price is not None:
            if float(price) <= budget_inr:
                points += 3.0
                why.append(f"Within budget (₹{int(float(price)):,} ≤ ₹{int(budget_inr):,}).")
            else:
                compromises.append(f"Exceeds stated budget by ₹{int(float(price) - budget_inr):,}.")
        elif price is None:
            unverified.append("Price is Not available in retrieved listing.")

        # 2. RAM requirement
        ram_gb = _mem_gb(l.get("ram") or specs.get("ram"))
        if min_ram_gb is not None:
            if ram_gb is not None and ram_gb >= min_ram_gb:
                points += 2.0
                why.append(f"Meets RAM requirement ({int(ram_gb)} GB ≥ {min_ram_gb} GB).")
            elif ram_gb is not None:
                compromises.append(f"RAM ({int(ram_gb)} GB) is below requested {min_ram_gb} GB.")
            else:
                unverified.append("RAM specification is missing.")
        elif ram_gb is not None and ram_gb >= 16 and intended_usage and "coding" in intended_usage.lower():
            points += 1.0
            why.append(f"{int(ram_gb)} GB RAM suits multitasking/coding workloads.")

        # 3. Storage requirement
        st_gb = _mem_gb(l.get("storage") or specs.get("storage"))
        if min_storage_gb is not None:
            if st_gb is not None and st_gb >= min_storage_gb:
                points += 2.0
                why.append(f"Meets storage requirement ({int(st_gb)} GB ≥ {min_storage_gb} GB).")
            elif st_gb is not None:
                compromises.append(f"Storage ({int(st_gb)} GB) is below requested {min_storage_gb} GB.")

        # 4. Brand preference
        if preferred_brand:
            if l.get("brand") and preferred_brand.lower() in l["brand"].lower():
                points += 1.5
                why.append(f"Matches preferred brand ({l['brand']}).")

        # 5. Warranty clarity & evidence coverage
        if specs.get("warranty"):
            points += 1.5
            supported.append(f"Warranty stated: {specs['warranty']}.")
        else:
            unverified.append("Warranty duration not stated in this listing.")
            checks.append("Confirm manufacturer warranty duration and regional validity before purchase.")

        # 6. Exact variant price competitiveness
        vkey = f"{(l.get('brand') or '').lower()}|{(l.get('model_number') or l.get('title') or '').lower()}|{(l.get('ram') or '').lower()}"
        vprices = prices_by_variant.get(vkey, [])
        if price is not None and len(vprices) >= 2 and float(price) == min(vprices):
            points += 1.0
            why.append(f"Lowest listed price (₹{int(float(price)):,}) among identical-variant listings.")

        # Spec coverage count
        present_specs = [k for k in ("processor", "ram", "storage", "display", "battery", "os", "warranty") if specs.get(k) or l.get(k)]
        points += len(present_specs) * 0.25
        supported.append(f"{len(present_specs)} of 7 core specs present in listing metadata.")

        if not l.get("model_number") and not l.get("sku"):
            unverified.append("Exact model/SKU not specified — verify variant before ordering.")
            checks.append("Confirm exact model number / SKU on the seller page.")

        checks.append("Run full VERIXA verification to cross-check seller claims against manufacturer datasheet.")

        scored.append((
            points,
            {
                "listing_id": l["id"],
                "score_breakdown": {
                    "requirement_points": round(points, 2),
                    "core_specs_present": len(present_specs),
                    "core_specs_total": 7,
                    "method": "Transparent requirement + spec-coverage + variant-price criteria (no AI trust score).",
                },
                "why_matches": why or ["Matches search query keywords."],
                "evidence_supported": supported,
                "unverified_notes": unverified,
                "compromises": compromises,
                "buyer_checks": checks,
            },
        ))

    scored.sort(key=lambda pair: -pair[0])
    ranked: List[Dict[str, Any]] = []
    for idx, (_pts, rec) in enumerate(scored, start=1):
        rec["rank"] = idx
        ranked.append(rec)
    return ranked
