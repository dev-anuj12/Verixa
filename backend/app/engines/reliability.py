from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List, Optional
from urllib.parse import urlparse


@dataclass
class ReliabilityAssessment:
    category: str  # Manufacturer, Certification body, Seller, User text, Unknown
    factors: List[str] = field(default_factory=list)
    reason: str = ""


CERT_BODY_KEYWORDS = (
    "iec ", "iso ", "ul ", "tuv", "tüv", "fcc", "energy star", "certification",
    "certificate", "compliance report", "lab test", "accredited", "intertek", "sgs",
)
CERT_DOMAINS = (
    "ul.com", "tuv.com", "fcc.gov", "energystar.gov", "iso.org", "iec.ch", "sgs.com", "intertek.com",
)
MANUFACTURER_KEYWORDS = (
    "manufacturer specification", "official specification", "official datasheet",
    "technical specification sheet", "manufacturer datasheet", "product datasheet",
    "official product sheet", "manufacturer sheet", "engineering specification",
)
SELLER_KEYWORDS = (
    "seller brochure", "seller listing", "retailer", "buy now", "add to cart",
    "free shipping", "limited time offer", "discount", "marketplace", "store listing",
    "dealer", "reseller", "special offer", "in stock", "order today", "promo",
)
SELLER_DOMAINS = (
    "amazon.", "bestbuy.", "walmart.", "ebay.", "flipkart.", "newegg.", "target.", "aliexpress.", "shopify.",
)


def classify_source_reliability(
    source_type: str,
    title: str,
    filename: Optional[str] = None,
    url: Optional[str] = None,
    raw_text: Optional[str] = None,
    product_brand: Optional[str] = None,
) -> ReliabilityAssessment:
    """
    Deterministic rule-based source reliability classification.
    Returns category, listed factors, and plain-language reason (NO AI numeric score).
    """
    factors: List[str] = []
    meta_blob = " ".join(x for x in (title, filename or "", url or "") if x).lower()
    text_head = (raw_text or "")[:1200].lower()

    if source_type == "manual":
        factors.append("Submitted directly as manual user text")
        factors.append("No independent document metadata or publisher URL")
        return ReliabilityAssessment(
            category="User text",
            factors=factors,
            reason="Classified as User text because the content was pasted manually without verifiable publisher metadata.",
        )

    # Check URL domain hints if URL exists
    domain = ""
    if url:
        try:
            domain = (urlparse(url).hostname or "").lower()
        except Exception:
            domain = ""

    if domain:
        if any(cd in domain for cd in CERT_DOMAINS):
            factors.append(f"Domain '{domain}' matches a known certification body")
            return ReliabilityAssessment(
                category="Certification body",
                factors=factors,
                reason=f"Classified as Certification body based on authoritative testing/standards domain '{domain}'.",
            )
        if any(sd in domain for sd in SELLER_DOMAINS):
            factors.append(f"Domain '{domain}' matches a retail/marketplace seller")
            return ReliabilityAssessment(
                category="Seller",
                factors=factors,
                reason=f"Classified as Seller because URL domain '{domain}' belongs to a retail marketplace.",
            )
        if product_brand and re.sub(r"[^a-z0-9]", "", product_brand.lower()) in re.sub(r"[^a-z0-9]", "", domain):
            factors.append(f"Domain '{domain}' references the product brand '{product_brand}'")
            factors.append("First-party manufacturer domain match")
            return ReliabilityAssessment(
                category="Manufacturer",
                factors=factors,
                reason=f"Classified as Manufacturer because URL domain '{domain}' corresponds to brand '{product_brand}'.",
            )

    # Certification body check on title/filename/header
    if any(k in meta_blob for k in ("cert", "compliance", "fcc", "ul_", "iec", "iso", "tuv", "energy_star")):
        factors.append("Document title/filename indicates certification or compliance testing")
        if any(k in text_head for k in CERT_BODY_KEYWORDS):
            factors.append("Header text references recognized testing standards")
        return ReliabilityAssessment(
            category="Certification body",
            factors=factors,
            reason="Classified as Certification body based on certification/compliance document identifiers.",
        )

    # Manufacturer sheet check (prioritize explicit manufacturer/datasheet markers over seller wording)
    has_mfg_meta = any(k in meta_blob for k in ("manufacturer", "datasheet", "official", "spec_sheet", "spec-sheet", "mfg"))
    has_mfg_head = any(k in text_head for k in MANUFACTURER_KEYWORDS)
    if has_mfg_meta or has_mfg_head:
        if has_mfg_meta:
            factors.append("Title/filename identifies a manufacturer or official datasheet")
        if has_mfg_head:
            factors.append("Document header declares official/manufacturer specifications")
        if source_type == "pdf":
            factors.append("Structured PDF datasheet format")
        return ReliabilityAssessment(
            category="Manufacturer",
            factors=factors,
            reason="Classified as Manufacturer based on official datasheet metadata and document header.",
        )

    # Seller check
    has_seller_meta = any(k in meta_blob for k in ("seller", "brochure", "listing", "retail", "store", "dealer", "shop", "marketplace"))
    has_seller_head = any(k in text_head for k in SELLER_KEYWORDS)
    if has_seller_meta or has_seller_head:
        if has_seller_meta:
            factors.append("Title/filename indicates a seller brochure or retail listing")
        if has_seller_head:
            factors.append("Text contains retail/promotional listing language")
        factors.append("Third-party sellers may summarize or introduce specification errors")
        return ReliabilityAssessment(
            category="Seller",
            factors=factors,
            reason="Classified as Seller because the source exhibits retail listing or promotional brochure indicators.",
        )

    # Fallback Unknown
    factors.append(f"Source type: {source_type.upper()}")
    factors.append("No manufacturer, certification body, or seller indicators matched")
    return ReliabilityAssessment(
        category="Unknown",
        factors=factors,
        reason="Classified as Unknown because publisher origin could not be deterministically established from metadata or header text.",
    )
