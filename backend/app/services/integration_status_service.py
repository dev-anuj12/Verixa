from __future__ import annotations

import logging
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.config import settings

logger = logging.getLogger("verixa.integrations")


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _redact_secrets(msg: str) -> str:
    """Ensure no configured secret ever leaks into status messages or logs."""
    out = msg or ""
    for secret in (
        settings.gemini_api_key,
        settings.amazon_paapi_secret_key,
        settings.amazon_paapi_access_key,
        settings.flipkart_affiliate_token,
        settings.secret_key,
    ):
        s = (secret or "").strip()
        if s and len(s) >= 6 and s in out:
            out = out.replace(s, "[REDACTED]")
    return out


@dataclass
class ProviderRuntimeState:
    status: str = "not_configured"
    last_successful_connection: Optional[str] = None
    last_checked_at: Optional[str] = None
    last_error: Optional[str] = None


_RUNTIME_STATE: Dict[str, ProviderRuntimeState] = {}


def record_provider_success(provider_id: str) -> None:
    now = _utcnow_iso()
    st = _RUNTIME_STATE.setdefault(provider_id, ProviderRuntimeState())
    st.status = "connected"
    st.last_successful_connection = now
    st.last_checked_at = now
    st.last_error = None


def record_provider_failure(provider_id: str, status: str, error_msg: str) -> None:
    now = _utcnow_iso()
    st = _RUNTIME_STATE.setdefault(provider_id, ProviderRuntimeState())
    st.status = status
    st.last_checked_at = now
    st.last_error = _redact_secrets(error_msg)[:300]


def reset_provider_runtime_state() -> None:
    """Helper for unit tests."""
    _RUNTIME_STATE.clear()


@dataclass
class IntegrationProviderInfo:
    provider_id: str
    provider_name: str
    category: str
    configured: bool
    connection_status: str  # connected | configured_untested | not_configured | auth_failed | rate_limited | timeout | error | unavailable
    last_successful_connection: Optional[str] = None
    last_checked_at: Optional[str] = None
    missing_credentials: List[str] = field(default_factory=list)
    required_env_vars: List[str] = field(default_factory=list)
    docs_url: Optional[str] = None
    notes: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def _missing_env(pairs: List[tuple[str, str]]) -> List[str]:
    return [name for name, val in pairs if not (val or "").strip()]


def get_all_integrations_status() -> List[Dict[str, Any]]:
    providers: List[IntegrationProviderInfo] = []

    # 1. Google Gemini
    gem_missing = _missing_env([("GEMINI_API_KEY", settings.gemini_api_key)])
    gem_cfg = len(gem_missing) == 0
    gem_rt = _RUNTIME_STATE.get("gemini")
    gem_status = (
        gem_rt.status
        if (gem_cfg and gem_rt)
        else ("configured_untested" if gem_cfg else "not_configured")
    )
    providers.append(
        IntegrationProviderInfo(
            provider_id="gemini",
            provider_name="Google Gemini API (google-genai)",
            category="AI Extraction & Explanation",
            configured=gem_cfg,
            connection_status=gem_status,
            last_successful_connection=gem_rt.last_successful_connection if gem_rt else None,
            last_checked_at=gem_rt.last_checked_at if gem_rt else None,
            missing_credentials=gem_missing,
            required_env_vars=["GEMINI_API_KEY", "GEMINI_MODEL"],
            docs_url="https://aistudio.google.com/apikey",
            notes=(
                gem_rt.last_error
                if (gem_rt and gem_rt.last_error and gem_status != "connected")
                else f"Model: {settings.gemini_model}. Deterministic local_demo fallback activates automatically on API failure."
            ),
        )
    )

    # 2. Amazon India PA-API 5.0
    amz_missing = _missing_env(
        [
            ("AMAZON_PAAPI_ACCESS_KEY", settings.amazon_paapi_access_key),
            ("AMAZON_PAAPI_SECRET_KEY", settings.amazon_paapi_secret_key),
            ("AMAZON_PARTNER_TAG", settings.amazon_partner_tag),
        ]
    )
    amz_cfg = len(amz_missing) == 0
    amz_rt = _RUNTIME_STATE.get("amazon_in")
    amz_status = (
        amz_rt.status
        if (amz_cfg and amz_rt)
        else ("configured_untested" if amz_cfg else "not_configured")
    )
    providers.append(
        IntegrationProviderInfo(
            provider_id="amazon_in",
            provider_name="Amazon India (PA-API 5.0)",
            category="Authorized Shopping Data",
            configured=amz_cfg,
            connection_status=amz_status,
            last_successful_connection=amz_rt.last_successful_connection if amz_rt else None,
            last_checked_at=amz_rt.last_checked_at if amz_rt else None,
            missing_credentials=amz_missing,
            required_env_vars=[
                "AMAZON_PAAPI_ACCESS_KEY",
                "AMAZON_PAAPI_SECRET_KEY",
                "AMAZON_PARTNER_TAG",
            ],
            docs_url="https://webservices.amazon.in/paapi5/documentation/",
            notes=(
                amz_rt.last_error
                if (amz_rt and amz_rt.last_error and amz_status != "connected")
                else "Uses AWS SigV4 signed SearchItems requests against webservices.amazon.in."
            ),
        )
    )

    # 3. Flipkart Affiliate API
    fk_missing = _missing_env(
        [
            ("FLIPKART_AFFILIATE_ID", settings.flipkart_affiliate_id),
            ("FLIPKART_AFFILIATE_TOKEN", settings.flipkart_affiliate_token),
        ]
    )
    fk_cfg = len(fk_missing) == 0
    fk_rt = _RUNTIME_STATE.get("flipkart")
    fk_status = (
        fk_rt.status
        if (fk_cfg and fk_rt)
        else ("configured_untested" if fk_cfg else "not_configured")
    )
    providers.append(
        IntegrationProviderInfo(
            provider_id="flipkart",
            provider_name="Flipkart Affiliate Product Feed API",
            category="Authorized Shopping Data",
            configured=fk_cfg,
            connection_status=fk_status,
            last_successful_connection=fk_rt.last_successful_connection if fk_rt else None,
            last_checked_at=fk_rt.last_checked_at if fk_rt else None,
            missing_credentials=fk_missing,
            required_env_vars=["FLIPKART_AFFILIATE_ID", "FLIPKART_AFFILIATE_TOKEN"],
            docs_url="https://affiliate.flipkart.com/api-docs",
            notes=(
                fk_rt.last_error
                if (fk_rt and fk_rt.last_error and fk_status != "connected")
                else "Uses Fk-Affiliate-Id and Fk-Affiliate-Token headers against affiliate-api.flipkart.net."
            ),
        )
    )

    # 4. Croma & Reliance Digital (no open public API)
    providers.append(
        IntegrationProviderInfo(
            provider_id="croma",
            provider_name="Croma / Reliance Digital",
            category="Permitted Public Product URLs",
            configured=False,
            connection_status="unavailable",
            missing_credentials=[],
            required_env_vars=[],
            notes="No open public search API without anti-bot bypass. Submit public product page URLs directly via Direct URL Fetcher.",
        )
    )

    # 5. Direct Product URL Fetcher (built-in)
    providers.append(
        IntegrationProviderInfo(
            provider_id="direct_url",
            provider_name="Direct Product URL Fetcher (SSRF-Protected)",
            category="Compliant Page Extraction",
            configured=True,
            connection_status="connected",
            missing_credentials=[],
            required_env_vars=[],
            notes="Built-in HTTP/HTTPS fetcher with private-IP blocking, redirect validation, 10s timeout, and 2 MB size cap.",
        )
    )

    # 6. Sample Catalog (DEMO DATA)
    providers.append(
        IntegrationProviderInfo(
            provider_id="sample_catalog",
            provider_name="Sample Catalog (DEMO DATA)",
            category="Hackathon Demonstration Dataset",
            configured=True,
            connection_status="connected",
            missing_credentials=[],
            required_env_vars=[],
            notes="Opt-in seeded demo catalog (AeroTech Aero 14 8GB/16GB, Zenith Pro 15). Never mixed into live results.",
        )
    )

    return [p.to_dict() for p in providers]


def test_gemini_connection() -> Dict[str, Any]:
    if not settings.has_gemini_key:
        record_provider_failure("gemini", "not_configured", "GEMINI_API_KEY is not set.")
        return {"provider_id": "gemini", "ok": False, "status": "not_configured", "message": "GEMINI_API_KEY is missing in backend .env."}

    try:
        from google import genai

        client = genai.Client(api_key=settings.gemini_api_key.strip())
        resp = client.models.generate_content(
            model=settings.gemini_model,
            contents="Reply with OK",
        )
        txt = (getattr(resp, "text", None) or "").strip()
        if not txt:
            record_provider_failure("gemini", "error", "Empty response from Gemini API.")
            return {"provider_id": "gemini", "ok": False, "status": "error", "message": "Gemini returned an empty response."}
        record_provider_success("gemini")
        return {
            "provider_id": "gemini",
            "ok": True,
            "status": "connected",
            "message": f"Authenticated with Gemini model '{settings.gemini_model}'.",
        }
    except TimeoutError as exc:
        record_provider_failure("gemini", "timeout", str(exc))
        return {"provider_id": "gemini", "ok": False, "status": "timeout", "message": "Gemini API request timed out."}
    except Exception as exc:
        msg = _redact_secrets(str(exc))
        low = msg.lower()
        if "429" in low or "quota" in low or "rate" in low or "resource_exhausted" in low:
            st = "rate_limited"
        elif "401" in low or "403" in low or "api_key_invalid" in low or "permission" in low or "unauthenticated" in low:
            st = "auth_failed"
        elif "timeout" in low or "timed out" in low:
            st = "timeout"
        else:
            st = "error"
        record_provider_failure("gemini", st, msg)
        return {"provider_id": "gemini", "ok": False, "status": st, "message": f"Gemini check failed ({st}): {msg[:200]}"}
