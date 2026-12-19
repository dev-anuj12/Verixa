from __future__ import annotations

import hashlib
import hmac
import json
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.config import settings
from app.engines.extraction import extract_with_rules
from app.engines.identity import extract_source_identity
from app.engines.normalization import normalize_field_value
from app.services.integration_status_service import (
    record_provider_failure,
    record_provider_success,
)
from app.services.url_fetcher import URLFetchError, UnsafeURLError, fetch_url_safely

logger = logging.getLogger("verixa.shopping_adapters")


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class AdapterCoverage:
    platform: str
    display_name: str
    available: bool
    status: str  # ready, requires_credentials, unavailable, searched, skipped
    message: str
    required_env_vars: List[str] = field(default_factory=list)
    results_count: int = 0


@dataclass
class RetrievedListing:
    platform: str
    seller: Optional[str]
    title: str
    brand: Optional[str]
    model_number: Optional[str]
    sku: Optional[str]
    ram: Optional[str]
    storage: Optional[str]
    colour: Optional[str]
    region_variant: Optional[str]
    price_inr: Optional[float]
    currency: str
    image_url: Optional[str]
    product_url: Optional[str]
    specs: Dict[str, Any]
    raw_text: str
    is_demo: bool = False
    fetched_at: datetime = field(default_factory=_utcnow)


class ShoppingSourceAdapter(ABC):
    platform_id: str
    display_name: str
    required_env_vars: List[str] = []

    @abstractmethod
    def availability(self) -> AdapterCoverage:
        raise NotImplementedError

    @abstractmethod
    def search(
        self,
        query: str,
        category: Optional[str] = None,
        budget_inr: Optional[float] = None,
        brand: Optional[str] = None,
    ) -> tuple[List[RetrievedListing], AdapterCoverage]:
        raise NotImplementedError


class AmazonIndiaAdapter(ShoppingSourceAdapter):
    platform_id = "amazon_in"
    display_name = "Amazon India"
    required_env_vars = ["AMAZON_PAAPI_ACCESS_KEY", "AMAZON_PAAPI_SECRET_KEY", "AMAZON_PARTNER_TAG"]

    def _is_configured(self) -> bool:
        return bool(
            settings.amazon_paapi_access_key.strip()
            and settings.amazon_paapi_secret_key.strip()
            and settings.amazon_partner_tag.strip()
        )

    def availability(self) -> AdapterCoverage:
        if self._is_configured():
            return AdapterCoverage(
                platform=self.platform_id,
                display_name=self.display_name,
                available=True,
                status="ready",
                message="Amazon PA-API 5.0 credentials configured.",
                required_env_vars=self.required_env_vars,
            )
        return AdapterCoverage(
            platform=self.platform_id,
            display_name=self.display_name,
            available=False,
            status="requires_credentials",
            message=(
                "Amazon India PA-API 5.0 requires Associate API credentials "
                "(AMAZON_PAAPI_ACCESS_KEY, AMAZON_PAAPI_SECRET_KEY, AMAZON_PARTNER_TAG). "
                "VERIXA never scrapes behind CAPTCHAs or anti-bot walls."
            ),
            required_env_vars=self.required_env_vars,
        )

    def _sign_paapi_headers(self, payload_bytes: bytes, amz_date: str, date_stamp: str) -> Dict[str, str]:
        """Build AWS Signature Version 4 headers for Amazon PA-API 5.0 SearchItems."""
        host = settings.amazon_paapi_host.strip() or "webservices.amazon.in"
        region = settings.amazon_paapi_region.strip() or "eu-west-1"
        service = "ProductAdvertisingAPI"
        target = "com.amazon.paapi5.v1.ProductAdvertisingAPIv1.SearchItems"
        canonical_uri = "/paapi5/searchitems"

        payload_hash = hashlib.sha256(payload_bytes).hexdigest()
        canonical_headers = (
            f"content-encoding:amz-1.0\n"
            f"content-type:application/json; charset=utf-8\n"
            f"host:{host}\n"
            f"x-amz-date:{amz_date}\n"
            f"x-amz-target:{target}\n"
        )
        signed_headers = "content-encoding;content-type;host;x-amz-date;x-amz-target"
        canonical_request = (
            f"POST\n{canonical_uri}\n\n{canonical_headers}\n{signed_headers}\n{payload_hash}"
        )
        credential_scope = f"{date_stamp}/{region}/{service}/aws4_request"
        string_to_sign = (
            f"AWS4-HMAC-SHA256\n{amz_date}\n{credential_scope}\n"
            f"{hashlib.sha256(canonical_request.encode('utf-8')).hexdigest()}"
        )

        def _sign(key: bytes, msg: str) -> bytes:
            return hmac.new(key, msg.encode("utf-8"), hashlib.sha256).digest()

        k_date = _sign(("AWS4" + settings.amazon_paapi_secret_key.strip()).encode("utf-8"), date_stamp)
        k_region = _sign(k_date, region)
        k_service = _sign(k_region, service)
        k_signing = _sign(k_service, "aws4_request")
        signature = hmac.new(k_signing, string_to_sign.encode("utf-8"), hashlib.sha256).hexdigest()

        auth_header = (
            f"AWS4-HMAC-SHA256 Credential={settings.amazon_paapi_access_key.strip()}/{credential_scope}, "
            f"SignedHeaders={signed_headers}, Signature={signature}"
        )
        return {
            "content-encoding": "amz-1.0",
            "content-type": "application/json; charset=utf-8",
            "host": host,
            "x-amz-date": amz_date,
            "x-amz-target": target,
            "Authorization": auth_header,
        }

    def search(
        self,
        query: str,
        category: Optional[str] = None,
        budget_inr: Optional[float] = None,
        brand: Optional[str] = None,
    ) -> tuple[List[RetrievedListing], AdapterCoverage]:
        cov = self.availability()
        if not cov.available:
            return [], cov

        import httpx

        host = settings.amazon_paapi_host.strip() or "webservices.amazon.in"
        endpoint = f"https://{host}/paapi5/searchitems"
        out: List[RetrievedListing] = []
        search_index = "Electronics" if category in ("laptop", "smartphone") else "All"

        try:
            with httpx.Client(timeout=float(settings.url_fetch_timeout_seconds)) as client:
                for page in (1, 2):
                    now = _utcnow()
                    amz_date = now.strftime("%Y%m%dT%H%M%SZ")
                    date_stamp = now.strftime("%Y%m%d")
                    body: Dict[str, Any] = {
                        "Keywords": query,
                        "PartnerTag": settings.amazon_partner_tag.strip(),
                        "PartnerType": "Associates",
                        "Marketplace": "www.amazon.in",
                        "SearchIndex": search_index,
                        "ItemPage": page,
                        "ItemCount": 10,
                        "Resources": [
                            "Images.Primary.Large",
                            "ItemInfo.Title",
                            "ItemInfo.ByLineInfo",
                            "ItemInfo.Features",
                            "Offers.Listings.Price",
                            "Offers.Listings.MerchantInfo",
                        ],
                    }
                    if brand:
                        body["Brand"] = brand
                    if budget_inr:
                        body["MaxPrice"] = int(budget_inr * 100)  # PA-API uses lowest currency unit (paise)
                    payload_bytes = json.dumps(body, separators=(",", ":")).encode("utf-8")
                    headers = self._sign_paapi_headers(payload_bytes, amz_date, date_stamp)
                    r = client.post(endpoint, content=payload_bytes, headers=headers)
                    if r.status_code == 429:
                        record_provider_failure(self.platform_id, "rate_limited", "Amazon PA-API 429 TooManyRequests")
                        cov.status = "unavailable"
                        cov.message = "Amazon PA-API 5.0 rate limit reached (HTTP 429)."
                        return out, cov
                    if r.status_code in (401, 403):
                        record_provider_failure(self.platform_id, "auth_failed", f"Amazon PA-API HTTP {r.status_code}")
                        cov.status = "unavailable"
                        cov.message = f"Amazon PA-API 5.0 authentication failed (HTTP {r.status_code})."
                        return [], cov
                    if r.status_code != 200:
                        record_provider_failure(self.platform_id, "error", f"Amazon PA-API HTTP {r.status_code}")
                        cov.status = "unavailable"
                        cov.message = f"Amazon PA-API 5.0 returned HTTP {r.status_code}."
                        return out, cov

                    data = r.json()
                    items = ((data.get("SearchResult") or {}).get("Items")) or []
                    if not items:
                        break
                    for item in items:
                        title = (((item.get("ItemInfo") or {}).get("Title") or {}).get("DisplayValue") or "").strip()
                        if not title:
                            continue
                        p_brand = ((((item.get("ItemInfo") or {}).get("ByLineInfo") or {}).get("Brand") or {}).get("DisplayValue") or "").strip() or None
                        listing0 = (((item.get("Offers") or {}).get("Listings")) or [{}])[0]
                        price_val = ((listing0.get("Price") or {}).get("Amount"))
                        if budget_inr and price_val is not None and float(price_val) > budget_inr:
                            continue
                        seller = ((listing0.get("MerchantInfo") or {}).get("Name") or "Amazon India Seller")
                        img = ((((item.get("Images") or {}).get("Primary") or {}).get("Large") or {}).get("URL"))
                        feats = ((((item.get("ItemInfo") or {}).get("Features") or {}).get("DisplayValues")) or [])
                        ident = extract_source_identity(title + "\n" + " ".join(feats[:4]), title)
                        raw_txt = f"Product Name: {title}\nBrand: {p_brand or ''}\nPrice: INR {price_val or ''}\n" + "\n".join(feats[:5])
                        out.append(
                            RetrievedListing(
                                platform=self.display_name,
                                seller=seller,
                                title=title,
                                brand=p_brand or ident.get("brand"),
                                model_number=ident.get("model_number"),
                                sku=str(item.get("ASIN") or "") or None,
                                ram=ident.get("ram"),
                                storage=ident.get("storage"),
                                colour=ident.get("colour"),
                                region_variant=ident.get("region_code") or "IN",
                                price_inr=float(price_val) if price_val is not None else None,
                                currency="INR",
                                image_url=img,
                                product_url=item.get("DetailPageURL"),
                                specs={"features": feats[:5]},
                                raw_text=raw_txt,
                                is_demo=False,
                                fetched_at=_utcnow(),
                            )
                        )
                    if len(items) < 10:
                        break
        except httpx.TimeoutException:
            record_provider_failure(self.platform_id, "timeout", "Amazon PA-API request timed out.")
            cov.status = "unavailable"
            cov.message = "Amazon PA-API 5.0 request timed out."
            return out, cov
        except Exception as exc:
            record_provider_failure(self.platform_id, "error", str(exc))
            cov.status = "unavailable"
            cov.message = f"Amazon PA-API 5.0 error: {exc}"
            return out, cov

        record_provider_success(self.platform_id)
        cov.status = "searched"
        cov.results_count = len(out)
        cov.message = f"Searched Amazon PA-API 5.0 ({len(out)} matching listing(s))."
        return out, cov


class FlipkartAdapter(ShoppingSourceAdapter):
    platform_id = "flipkart"
    display_name = "Flipkart"
    required_env_vars = ["FLIPKART_AFFILIATE_ID", "FLIPKART_AFFILIATE_TOKEN"]

    def _is_configured(self) -> bool:
        return bool(
            settings.flipkart_affiliate_id.strip() and settings.flipkart_affiliate_token.strip()
        )

    def availability(self) -> AdapterCoverage:
        if self._is_configured():
            return AdapterCoverage(
                platform=self.platform_id,
                display_name=self.display_name,
                available=True,
                status="ready",
                message="Flipkart Affiliate API credentials configured.",
                required_env_vars=self.required_env_vars,
            )
        return AdapterCoverage(
            platform=self.platform_id,
            display_name=self.display_name,
            available=False,
            status="requires_credentials",
            message=(
                "Flipkart Affiliate Product Feed API requires FLIPKART_AFFILIATE_ID and "
                "FLIPKART_AFFILIATE_TOKEN. You can still paste a public product URL below."
            ),
            required_env_vars=self.required_env_vars,
        )

    def search(
        self,
        query: str,
        category: Optional[str] = None,
        budget_inr: Optional[float] = None,
        brand: Optional[str] = None,
    ) -> tuple[List[RetrievedListing], AdapterCoverage]:
        cov = self.availability()
        if not cov.available:
            return [], cov
        import httpx

        out: List[RetrievedListing] = []
        try:
            next_url: Optional[str] = "https://affiliate-api.flipkart.net/affiliate/1.0/search.json"
            params: Optional[Dict[str, Any]] = {"query": query, "resultCount": 10}
            headers = {
                "Fk-Affiliate-Id": settings.flipkart_affiliate_id.strip(),
                "Fk-Affiliate-Token": settings.flipkart_affiliate_token.strip(),
            }
            with httpx.Client(timeout=float(settings.url_fetch_timeout_seconds)) as client:
                for _page in range(2):
                    if not next_url:
                        break
                    r = client.get(next_url, params=params, headers=headers)
                    params = None
                    if r.status_code == 429:
                        record_provider_failure(self.platform_id, "rate_limited", "Flipkart Affiliate API HTTP 429")
                        cov.status = "unavailable"
                        cov.message = "Flipkart Affiliate API rate limit reached (HTTP 429)."
                        return out, cov
                    if r.status_code in (401, 403):
                        record_provider_failure(self.platform_id, "auth_failed", f"Flipkart Affiliate API HTTP {r.status_code}")
                        cov.status = "unavailable"
                        cov.message = f"Flipkart Affiliate API token invalid or expired (HTTP {r.status_code})."
                        return [], cov
                    if r.status_code != 200:
                        record_provider_failure(self.platform_id, "error", f"Flipkart Affiliate API HTTP {r.status_code}")
                        cov.status = "unavailable"
                        cov.message = f"Flipkart Affiliate API returned HTTP {r.status_code}."
                        return out, cov
                    data = r.json()
                    for item in data.get("products", []):
                        base = item.get("productBaseInfoV1") or {}
                        title = str(base.get("title") or "").strip()
                        if not title:
                            continue
                        price_obj = base.get("flipkartSpecialPrice") or base.get("maximumRetailPrice") or {}
                        price_val = price_obj.get("amount")
                        if budget_inr and price_val and float(price_val) > budget_inr:
                            continue
                        p_brand = str(base.get("productBrand") or "").strip() or None
                        if brand and p_brand and brand.lower() not in p_brand.lower():
                            continue
                        img_urls = base.get("imageUrls") or {}
                        img = img_urls.get("400x400") or img_urls.get("200x200") or None
                        desc = str(base.get("productDescription") or "")[:300]
                        ident = extract_source_identity(f"{title}\n{desc}", title)
                        raw_txt = f"Product Name: {title}\nBrand: {p_brand or ''}\nPrice: INR {price_val or ''}"
                        out.append(
                            RetrievedListing(
                                platform=self.display_name,
                                seller=str((item.get("productShippingInfoV1") or {}).get("sellerName") or "Flipkart Seller"),
                                title=title,
                                brand=p_brand or ident.get("brand"),
                                model_number=ident.get("model_number"),
                                sku=str(base.get("productId") or "") or None,
                                ram=ident.get("ram"),
                                storage=ident.get("storage"),
                                colour=ident.get("colour"),
                                region_variant=ident.get("region_code") or "IN",
                                price_inr=float(price_val) if price_val is not None else None,
                                currency="INR",
                                image_url=img,
                                product_url=base.get("productUrl"),
                                specs={"description": desc},
                                raw_text=raw_txt,
                                is_demo=False,
                                fetched_at=_utcnow(),
                            )
                        )
                    next_url = data.get("nextUrl")
        except httpx.TimeoutException:
            record_provider_failure(self.platform_id, "timeout", "Flipkart Affiliate API request timed out.")
            cov.status = "unavailable"
            cov.message = "Flipkart Affiliate API request timed out."
            return out, cov
        except Exception as exc:
            record_provider_failure(self.platform_id, "error", str(exc))
            cov.status = "unavailable"
            cov.message = f"Flipkart Affiliate API error: {exc}"
            return out, cov

        record_provider_success(self.platform_id)
        cov.status = "searched"
        cov.results_count = len(out)
        cov.message = f"Searched Flipkart Affiliate API ({len(out)} matching listing(s))."
        return out, cov


class CromaAdapter(ShoppingSourceAdapter):
    platform_id = "croma"
    display_name = "Croma"

    def availability(self) -> AdapterCoverage:
        return AdapterCoverage(
            platform=self.platform_id,
            display_name=self.display_name,
            available=False,
            status="requires_credentials",
            message="Croma does not expose an open public search API. Submit a Croma product URL directly to inspect it.",
            required_env_vars=[],
        )

    def search(self, query: str, category: Optional[str] = None, budget_inr: Optional[float] = None, brand: Optional[str] = None):
        return [], self.availability()


class RelianceDigitalAdapter(ShoppingSourceAdapter):
    platform_id = "reliance_digital"
    display_name = "Reliance Digital"

    def availability(self) -> AdapterCoverage:
        return AdapterCoverage(
            platform=self.platform_id,
            display_name=self.display_name,
            available=False,
            status="requires_credentials",
            message="Reliance Digital does not expose an open public search API. Submit a product URL directly to inspect it.",
            required_env_vars=[],
        )

    def search(self, query: str, category: Optional[str] = None, budget_inr: Optional[float] = None, brand: Optional[str] = None):
        return [], self.availability()


def _infer_platform_from_url(url: str) -> str:
    low = url.lower()
    if "amazon.in" in low:
        return "Amazon India (Direct URL)"
    if "flipkart.com" in low:
        return "Flipkart (Direct URL)"
    if "croma.com" in low:
        return "Croma (Direct URL)"
    if "reliancedigital.in" in low:
        return "Reliance Digital (Direct URL)"
    return "Public Product URL"


def fetch_direct_product_urls(urls: List[str]) -> tuple[List[RetrievedListing], AdapterCoverage]:
    """Compliant, SSRF-safe extraction of user-provided product URLs."""
    cleaned = [u.strip() for u in urls if u and u.strip()]
    if not cleaned:
        return [], AdapterCoverage(
            platform="direct_urls",
            display_name="Direct Product URLs",
            available=True,
            status="skipped",
            message="No direct product URLs submitted.",
            results_count=0,
        )

    listings: List[RetrievedListing] = []
    errors: List[str] = []
    for u in cleaned[:6]:
        try:
            doc = fetch_url_safely(u)
            extracted = extract_with_rules(doc.raw_text, fallback_date_meta=doc.published_date_meta)
            id_map = extract_source_identity(doc.raw_text)
            spec_map: Dict[str, Any] = {}
            price_inr: Optional[float] = None
            currency = "INR"
            for s in extracted.specs:
                spec_map[s.field_key] = s.value
                if s.field_key == "price":
                    np = normalize_field_value("price", s.value)
                    if np.numeric_value is not None:
                        price_inr = np.numeric_value
                        currency = np.currency or "INR"

            listings.append(
                RetrievedListing(
                    platform=_infer_platform_from_url(doc.final_url),
                    seller=None,
                    title=spec_map.get("name") or doc.title,
                    brand=spec_map.get("brand") or (id_map["brand"][0] if "brand" in id_map else None),
                    model_number=spec_map.get("model") or (id_map["model"][0] if "model" in id_map else None),
                    sku=id_map["sku"][0] if "sku" in id_map else None,
                    ram=spec_map.get("ram") or (id_map["ram"][0] if "ram" in id_map else None),
                    storage=spec_map.get("storage") or (id_map["storage"][0] if "storage" in id_map else None),
                    colour=id_map["colour"][0] if "colour" in id_map else None,
                    region_variant=id_map["region_code"][0] if "region_code" in id_map else None,
                    price_inr=price_inr,
                    currency=currency,
                    image_url=doc.primary_image_url,
                    product_url=doc.final_url,
                    specs=spec_map,
                    raw_text=doc.raw_text,
                    is_demo=False,
                )
            )
        except (UnsafeURLError, URLFetchError) as exc:
            errors.append(f"{u}: {exc}")

    msg = f"Fetched {len(listings)} of {len(cleaned)} submitted URL(s)."
    if errors:
        msg += " Failed: " + "; ".join(errors)
    return listings, AdapterCoverage(
        platform="direct_urls",
        display_name="Direct Product URLs",
        available=True,
        status="searched" if listings else "unavailable",
        message=msg,
        results_count=len(listings),
    )


# Explicitly opt-in DEMO DATA catalog for judges when external APIs are unconfigured.
# NEVER returned in normal user searches unless include_demo=True.
DEMO_SHOPPING_CATALOG: List[Dict[str, Any]] = [
    {
        "platform": "Amazon India (DEMO DATA)",
        "seller": "Appario Retail Pvt Ltd (Demo)",
        "title": "AeroTech Aero 14 Ultrabook (Intel Core Ultra 5, 16GB RAM, 512GB SSD)",
        "brand": "AeroTech",
        "model_number": "AX14-2025",
        "sku": "AX14-2025-IN",
        "ram": "16 GB",
        "storage": "512 GB",
        "colour": "Silver",
        "region_variant": "IN",
        "price_inr": 57990.0,
        "category": "laptop",
        "specs": {
            "processor": "Intel Core Ultra 5 125H",
            "ram": "16 GB LPDDR5",
            "storage": "512 GB NVMe SSD",
            "display": "14 inch FHD IPS 60Hz",
            "battery": "9 hours video playback",
            "warranty": "1 year limited manufacturer warranty",
            "os": "Windows 11 Home",
        },
        "claims": [
            "IP53 splash-resistant chassis tested to IEC 60529 standards.",
        ],
    },
    {
        "platform": "Flipkart (DEMO DATA)",
        "seller": "MegaDealz Electronics (Demo)",
        "title": "AeroTech Aero 14 Ultrabook (16GB RAM / 512GB SSD, Silver)",
        "brand": "AeroTech",
        "model_number": "AX14-2025",
        "sku": "AX14-2025-IN",
        "ram": "16 GB",
        "storage": "512 GB",
        "colour": "Silver",
        "region_variant": "IN",
        "price_inr": 56490.0,
        "category": "laptop",
        "specs": {
            "processor": "Intel Core Ultra 5 125H",
            "ram": "16 GB LPDDR5",
            "storage": "512 GB NVMe SSD",
            "display": "14 inch FHD IPS 60Hz",
            "battery": "20 hours battery life",
        },
        "claims": [
            "Up to 20-hour battery life on a single charge.",
            "Built with military-grade durability for college and travel.",
            "Returns opened after delivery are subject to a 15% restocking fee.",
        ],
    },
    {
        "platform": "Croma (DEMO DATA)",
        "seller": "Croma Retail (Demo)",
        "title": "AeroTech Aero 14 Ultrabook (8GB RAM, 512GB SSD, Silver)",
        "brand": "AeroTech",
        "model_number": "AX14-2025-8G",
        "sku": "AX14-2025-8G-IN",
        "ram": "8 GB",
        "storage": "512 GB",
        "colour": "Silver",
        "region_variant": "IN",
        "price_inr": 51990.0,
        "category": "laptop",
        "specs": {
            "processor": "Intel Core Ultra 5 125H",
            "ram": "8 GB LPDDR5",
            "storage": "512 GB NVMe SSD",
            "display": "14 inch FHD IPS 60Hz",
            "battery": "9 hours video playback",
            "warranty": "1 year limited manufacturer warranty",
        },
        "claims": [],
    },
    {
        "platform": "Reliance Digital (DEMO DATA)",
        "seller": "Reliance Retail (Demo)",
        "title": "Zenith Pro 15 Workstation (Core Ultra 7, 32GB RAM, 1TB SSD)",
        "brand": "Zenith Computing",
        "model_number": "ZP15-2025",
        "sku": "ZP15-2025-IN",
        "ram": "32 GB",
        "storage": "1 TB",
        "colour": "Obsidian",
        "region_variant": "IN",
        "price_inr": 89990.0,
        "category": "laptop",
        "specs": {
            "processor": "Intel Core Ultra 7 155H",
            "ram": "32 GB DDR5",
            "storage": "1 TB NVMe SSD",
            "display": "15.6 inch OLED 2.8K 120Hz",
            "battery": "14 hours local video playback",
            "os": "Windows 11 Pro",
            "warranty": "2 years onsite warranty",
        },
        "claims": [
            "ENERGY STAR 8.0 certified power efficiency.",
            "Tested to MIL-STD-810H shock and vibration procedures.",
        ],
    },
    {
        "platform": "Amazon India (DEMO DATA)",
        "seller": "Cloudtail Demo Store",
        "title": "NovaPhone X5 5G (12GB RAM, 256GB Storage, Midnight Black)",
        "brand": "NovaMobile",
        "model_number": "NPX5-2026",
        "sku": "NPX5-2026-IN",
        "ram": "12 GB",
        "storage": "256 GB",
        "colour": "Midnight Black",
        "region_variant": "IN",
        "price_inr": 34999.0,
        "category": "smartphone",
        "specs": {
            "processor": "Snapdragon 7+ Gen 3",
            "ram": "12 GB LPDDR5X",
            "storage": "256 GB UFS 4.0",
            "display": "6.67 inch AMOLED 120Hz",
            "battery": "5000 mAh",
            "os": "Android 15",
            "warranty": "1 year manufacturer warranty",
        },
        "claims": [
            "BIS CRS Registration: R-41098234",
        ],
    },
]


def query_demo_catalog(
    query: str,
    category: Optional[str] = None,
    budget_inr: Optional[float] = None,
    brand: Optional[str] = None,
) -> tuple[List[RetrievedListing], AdapterCoverage]:
    q_low = query.lower()
    results: List[RetrievedListing] = []
    for item in DEMO_SHOPPING_CATALOG:
        if category and category != "all" and item["category"] != category.lower():
            continue
        if brand and brand.lower() not in item["brand"].lower():
            continue
        if budget_inr and item["price_inr"] > budget_inr:
            continue
        # Match query keywords if query is specific (ignore filler & currency/budget tokens)
        tokens = [
            t
            for t in q_low.split()
            if len(t) >= 3
            and t not in ("best", "under", "below", "above", "for", "and", "with", "good", "laptop", "phone", "smartphone", "coding", "college", "gaming", "office", "travel", "inr")
            and not any(ch.isdigit() for ch in t)
            and not t.startswith("₹")
        ]
        blob = f"{item['title']} {item['brand']} {item['model_number']} {' '.join(item['specs'].values())}".lower()
        if tokens and not any(t in blob for t in tokens):
            continue

        lines = [
            "DEMO DATA - Sample Indian shopping listing for VERIXA evaluation",
            f"Product Name: {item['title']}",
            f"Brand: {item['brand']}",
            f"Model Number: {item['model_number']}",
            f"SKU: {item['sku']}",
            f"Region: {item['region_variant']}",
            f"Colour: {item['colour']}",
            f"Price: INR {int(item['price_inr'])}",
        ]
        for k, v in item["specs"].items():
            lines.append(f"{k.title()}: {v}")
        lines.extend(item["claims"])

        results.append(
            RetrievedListing(
                platform=item["platform"],
                seller=item["seller"],
                title=item["title"],
                brand=item["brand"],
                model_number=item["model_number"],
                sku=item["sku"],
                ram=item["ram"],
                storage=item["storage"],
                colour=item["colour"],
                region_variant=item["region_variant"],
                price_inr=item["price_inr"],
                currency="INR",
                image_url=None,  # Never fabricate an image URL
                product_url=None,
                specs=item["specs"],
                raw_text="\n".join(lines),
                is_demo=True,
            )
        )

    return results, AdapterCoverage(
        platform="demo_catalog",
        display_name="Judge Demo Catalog (DEMO DATA)",
        available=True,
        status="searched",
        message=f"Explicitly opted-in DEMO DATA catalog returned {len(results)} sample INR listing(s).",
        results_count=len(results),
    )


def get_all_adapters() -> List[ShoppingSourceAdapter]:
    return [
        AmazonIndiaAdapter(),
        FlipkartAdapter(),
        CromaAdapter(),
        RelianceDigitalAdapter(),
    ]
