from __future__ import annotations

from typing import Any, Dict, List

from app.schemas import AnalysisDetailOut


def build_provenance_layers(detail: AnalysisDetailOut) -> Dict[str, Any]:
    """
    Group source provenance cleanly into:
      - invoice_extracted
      - seller_reported
      - manufacturer_reported
      - independently_verified
    """
    invoice_sources: List[str] = []
    seller_sources: List[str] = []
    manufacturer_sources: List[str] = []
    independent_sources: List[str] = []

    for s in detail.sources:
        if s.fetch_status != "ok":
            continue
        low = s.title.lower()
        if "invoice" in low or s.source_type == "invoice":
            invoice_sources.append(s.title)
        elif s.reliability_category == "Manufacturer":
            manufacturer_sources.append(s.title)
        elif s.reliability_category == "Certification body":
            independent_sources.append(s.title)
        elif s.reliability_category == "Seller":
            seller_sources.append(s.title)

    return {
        "invoice_extracted": invoice_sources,
        "seller_reported": seller_sources,
        "manufacturer_reported": manufacturer_sources,
        "independently_verified": independent_sources,
        "note": (
            "An invoice is proof of purchase and printed billing terms — not independent "
            "verification that every technical or marketing claim is true."
        ),
    }
