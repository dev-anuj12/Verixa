from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent
UPLOAD_DIR = BACKEND_DIR / "uploads"
SAMPLE_DATA_DIR = BACKEND_DIR / "sample_data"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(PROJECT_ROOT / ".env"), str(BACKEND_DIR / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = Field(default=f"sqlite:///{(BACKEND_DIR / 'verixa.db').as_posix()}")
    env: str = Field(default="development")
    secret_key: str = Field(default="")
    demo_auth_enabled: Optional[bool] = Field(default=None)
    gemini_api_key: str = Field(default="")
    gemini_model: str = Field(default="gemini-3.5-flash-lite")
    frontend_origins: str = Field(default="http://localhost:3000,http://127.0.0.1:3000")
    max_upload_size_mb: int = Field(default=10, ge=1, le=100)
    max_url_fetch_mb: int = Field(default=2, ge=1, le=20)
    url_fetch_timeout_seconds: int = Field(default=10, ge=1, le=60)
    default_freshness_days: int = Field(default=365, ge=1, le=3650)
    default_min_review_count: int = Field(default=5, ge=1, le=500)

    # Optional authorized Indian shopping API credentials
    amazon_paapi_access_key: str = Field(default="")
    amazon_paapi_secret_key: str = Field(default="")
    amazon_partner_tag: str = Field(default="")
    amazon_paapi_host: str = Field(default="webservices.amazon.in")
    amazon_paapi_region: str = Field(default="eu-west-1")
    flipkart_affiliate_id: str = Field(default="")
    flipkart_affiliate_token: str = Field(default="")

    @property
    def cors_origins(self) -> List[str]:
        return [o.strip().rstrip("/") for o in self.frontend_origins.split(",") if o.strip()]

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024

    @property
    def max_url_fetch_bytes(self) -> int:
        return self.max_url_fetch_mb * 1024 * 1024

    @property
    def has_gemini_key(self) -> bool:
        return bool(self.gemini_api_key and self.gemini_api_key.strip())

    @property
    def is_production(self) -> bool:
        return self.env.strip().lower() in ("production", "prod")

    @property
    def is_demo_auth_enabled(self) -> bool:
        if self.demo_auth_enabled is not None:
            return self.demo_auth_enabled
        return not self.is_production


settings = Settings()

# Config-driven required specification fields per product category.
REQUIRED_FIELDS_BY_CATEGORY: Dict[str, List[str]] = {
    "laptop": [
        "processor",
        "ram",
        "storage",
        "battery",
        "display",
        "os",
        "warranty",
        "price",
    ],
    "smartphone": [
        "processor",
        "ram",
        "storage",
        "battery",
        "display",
        "os",
        "warranty",
        "price",
    ],
    "other": [
        "brand",
        "model",
        "price",
        "warranty",
    ],
}

FIELD_DISPLAY_LABELS: Dict[str, str] = {
    "name": "Product Name",
    "brand": "Brand",
    "model": "Model Number",
    "price": "Price",
    "processor": "Processor",
    "ram": "RAM",
    "storage": "Storage",
    "battery": "Battery",
    "display": "Display",
    "os": "Operating System",
    "warranty": "Warranty",
    "features": "Key Features",
}

ALLOWED_UPLOAD_EXTENSIONS = {".pdf", ".docx", ".txt"}
ALLOWED_INVOICE_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg"}
ALLOWED_VAULT_EXTENSIONS = {".pdf", ".docx", ".txt", ".csv", ".json", ".png", ".jpg", ".jpeg"}
ALLOWED_REVIEW_EXTENSIONS = {".csv", ".txt", ".json"}
ALLOWED_UPLOAD_MIME_PREFIXES = (
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "text/plain",
    "text/csv",
    "application/json",
    "image/png",
    "image/jpeg",
    "application/octet-stream",  # Some browsers/clients send this; we also verify magic bytes
)

# Config-driven certification number patterns & official public lookup URLs.
# Note: BIS provides NO open public REST API for automated lookup (only Manakonline / CRS portals & BIS Care App).
CERTIFICATION_PATTERNS: Dict[str, Dict[str, str]] = {
    "BIS_CRS": {
        "label": "BIS CRS Registration",
        "regex": r"\b(R[\-\s]?\d{8})\b",
        "canonical_prefix": "R-",
        "official_url": "https://www.crsbis.in/BIS/app_srv/tdc/gl/jsp/SearchByRNumber.jsp",
        "portal_name": "BIS CRS Portal (crsbis.in)",
        "note": "BIS does not provide an open public REST API for CRS lookups. Verify manually via crsbis.in or the BIS Care App.",
    },
    "BIS_ISI": {
        "label": "BIS ISI / CM/L Licence",
        "regex": r"\b(CM/L[\-\s]?\d{7,10})\b",
        "canonical_prefix": "CM/L-",
        "official_url": "https://www.manakonline.in/MANAK/ApplicationLicenceList",
        "portal_name": "BIS Manakonline Portal (manakonline.in)",
        "note": "BIS does not provide an open public REST API for ISI licence lookups. Verify manually via manakonline.in or the BIS Care App.",
    },
    "BIS_IS_STD": {
        "label": "Indian Standard (IS) Reference",
        "regex": r"\b(IS\s*\d{3,5}(?:\s*\(Part\s*\d+\))?(?::\d{4})?)\b",
        "canonical_prefix": "IS ",
        "official_url": "https://www.bis.gov.in/standards/standard-search/",
        "portal_name": "BIS Standards Portal (bis.gov.in)",
        "note": "Standard reference extracted from listing text; verify product coverage on bis.gov.in.",
    },
}

DEFAULT_FEATURE_FLAGS: Dict[str, bool] = {
    "FEATURE_IDENTITY": True,
    "FEATURE_LEDGER": True,
    "FEATURE_CONDITIONS": True,
    "FEATURE_NETWORK": True,
    "FEATURE_LIMITATIONS": True,
    "FEATURE_CERTS": True,
    "FEATURE_COMPLAINTS": True,
    "FEATURE_VAULT": True,
    "FEATURE_ORCHESTRATOR": True,
    "FEATURE_SHOPPING": True,
    "FEATURE_INVOICE": True,
    "FEATURE_EXPLORE": True,
}


def validate_startup_config(cfg: Optional[Settings] = None) -> List[str]:
    """
    Validate environment configuration at startup and return human-readable warnings.
    Never logs or returns secret values. Raises RuntimeError if production security
    requirements (e.g. SECRET_KEY) are violated.
    """
    c = cfg or settings
    warnings: List[str] = []

    if c.is_production and len(c.secret_key.strip()) < 32:
        raise RuntimeError(
            "SECRET_KEY must be set to at least 32 characters when ENV=production."
        )
    if not c.has_gemini_key:
        warnings.append(
            "GEMINI_API_KEY is not configured. VERIXA will use deterministic local_demo fallback."
        )
    elif not c.gemini_model.strip():
        warnings.append("GEMINI_MODEL is empty; set a valid Gemini model such as gemini-2.5-flash.")

    amz_vars = {
        "AMAZON_PAAPI_ACCESS_KEY": bool(c.amazon_paapi_access_key.strip()),
        "AMAZON_PAAPI_SECRET_KEY": bool(c.amazon_paapi_secret_key.strip()),
        "AMAZON_PARTNER_TAG": bool(c.amazon_partner_tag.strip()),
    }
    if any(amz_vars.values()) and not all(amz_vars.values()):
        missing = [k for k, ok in amz_vars.items() if not ok]
        warnings.append(
            f"Amazon PA-API 5.0 is partially configured; missing: {', '.join(missing)}."
        )

    fk_vars = {
        "FLIPKART_AFFILIATE_ID": bool(c.flipkart_affiliate_id.strip()),
        "FLIPKART_AFFILIATE_TOKEN": bool(c.flipkart_affiliate_token.strip()),
    }
    if any(fk_vars.values()) and not all(fk_vars.values()):
        missing = [k for k, ok in fk_vars.items() if not ok]
        warnings.append(
            f"Flipkart Affiliate API is partially configured; missing: {', '.join(missing)}."
        )

    return warnings
