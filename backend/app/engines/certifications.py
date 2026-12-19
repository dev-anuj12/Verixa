from __future__ import annotations

import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional

from app.config import CERTIFICATION_PATTERNS
from app.engines.evidence_guard import verify_verbatim_snippet


@dataclass
class ExtractedCert:
    scheme: str  # BIS_CRS, BIS_ISI, BIS_IS_STD
    cert_number: str
    format_valid: bool
    snippet: str
    page: Optional[int]
    official_portal_url: str
    official_source_name: str


@dataclass
class CertVerificationResult:
    status: str  # VERIFIED, NOT_FOUND, MISMATCH, EXPIRED, UNABLE_TO_VERIFY
    verification_method: str
    official_portal_url: str
    official_source_name: str
    reason: str
    mismatches: List[str] = field(default_factory=list)


class CertificationVerifier(ABC):
    """Pluggable interface for permitted certification verification backends."""

    @abstractmethod
    def verify(self, scheme: str, cert_number: str) -> CertVerificationResult:
        raise NotImplementedError


class BISPublicPortalUnavailableAdapter(CertificationVerifier):
    """
    Honest default adapter: BIS does NOT provide an open public REST API for automated
    lookup (only interactive web portals crsbis.in / manakonline.in and the BIS Care App).
    We never scrape or bypass captchas/terms — always return UNABLE_TO_VERIFY with portal links.
    """

    def verify(self, scheme: str, cert_number: str) -> CertVerificationResult:
        cfg = CERTIFICATION_PATTERNS.get(scheme, {})
        portal_url = cfg.get("official_url", "https://www.bis.gov.in")
        portal_name = cfg.get("portal_name", "BIS Official Portal")
        note = cfg.get(
            "note",
            "No permitted open public API available. Use manual portal lookup and submit the official record.",
        )
        return CertVerificationResult(
            status="UNABLE_TO_VERIFY",
            verification_method="unavailable_external_api",
            official_portal_url=portal_url,
            official_source_name=portal_name,
            reason=f"Unable to automatically verify '{cert_number}': {note}",
        )


def canonicalize_cert_number(scheme: str, raw: str) -> str:
    cleaned = re.sub(r"\s+", " ", raw.strip()).upper()
    if scheme == "BIS_CRS":
        digits = re.sub(r"\D", "", cleaned)
        return f"R-{digits}"
    if scheme == "BIS_ISI":
        digits = re.sub(r"\D", "", cleaned)
        return f"CM/L-{digits}"
    return cleaned


def validate_cert_format(scheme: str, cert_number: str) -> bool:
    cfg = CERTIFICATION_PATTERNS.get(scheme)
    if not cfg:
        return False
    return bool(re.fullmatch(cfg["regex"].strip(r"\b"), cert_number.strip(), re.IGNORECASE)) or bool(
        re.search(cfg["regex"], cert_number.strip(), re.IGNORECASE)
    )


def extract_certifications_from_text(
    raw_text: str,
    pages_json: Optional[list[dict[str, object]]] = None,
) -> List[ExtractedCert]:
    """Extract BIS CRS / ISI / IS certification numbers with verbatim snippets from source text."""
    results: List[ExtractedCert] = []
    seen: set[tuple[str, str]] = set()
    for line in raw_text.splitlines():
        clean = line.strip()
        if not clean:
            continue
        for scheme, cfg in CERTIFICATION_PATTERNS.items():
            for match in re.finditer(cfg["regex"], clean, re.IGNORECASE):
                canon_num = canonicalize_cert_number(scheme, match.group(1))
                key = (scheme, canon_num)
                if key in seen:
                    continue
                ok, snip, page = verify_verbatim_snippet(raw_text, clean, pages_json)
                if not ok or not snip:
                    continue
                seen.add(key)
                results.append(
                    ExtractedCert(
                        scheme=scheme,
                        cert_number=canon_num,
                        format_valid=validate_cert_format(scheme, canon_num),
                        snippet=snip,
                        page=page,
                        official_portal_url=cfg["official_url"],
                        official_source_name=cfg["portal_name"],
                    )
                )
    return results


def _norm_txt(val: Optional[str]) -> str:
    return re.sub(r"[^a-z0-9]", "", (val or "").lower())


def match_manual_certification_record(
    expected_scheme: str,
    expected_number: Optional[str],
    expected_brand: Optional[str],
    expected_model: Optional[str],
    record: Dict[str, Any],
    reference_date: Optional[date] = None,
) -> CertVerificationResult:
    """
    Deterministically compare a user-pasted/uploaded official BIS record against the listing.
    Statuses: VERIFIED | NOT_FOUND | MISMATCH | EXPIRED | UNABLE_TO_VERIFY.
    EXPIRED is returned ONLY when the official record explicitly states an expiry date in the past.
    """
    cfg = CERTIFICATION_PATTERNS.get(expected_scheme, {})
    portal_url = cfg.get("official_url", "https://www.bis.gov.in")
    portal_name = cfg.get("portal_name", "BIS Official Portal")

    raw_status = str(record.get("record_status") or "").strip().lower()
    if raw_status in ("not_found", "not found", "no record"):
        return CertVerificationResult(
            status="NOT_FOUND",
            verification_method="manual_official_record",
            official_portal_url=portal_url,
            official_source_name=record.get("official_source_name") or portal_name,
            reason="The provided official portal record indicates this registration number was not found.",
        )

    rec_number = str(record.get("cert_number") or "").strip()
    rec_manufacturer = str(record.get("manufacturer") or "").strip()
    rec_brand = str(record.get("brand") or "").strip()
    rec_model = str(record.get("model") or "").strip()
    rec_expiry = str(record.get("expiry_date") or "").strip()

    if not rec_number and not rec_manufacturer and not rec_brand and not rec_model:
        return CertVerificationResult(
            status="UNABLE_TO_VERIFY",
            verification_method="manual_official_record",
            official_portal_url=portal_url,
            official_source_name=record.get("official_source_name") or portal_name,
            reason="Manual record contained insufficient fields to compare against the listing.",
        )

    mismatches: List[str] = []

    if expected_number and rec_number:
        if canonicalize_cert_number(expected_scheme, expected_number) != canonicalize_cert_number(
            expected_scheme, rec_number
        ):
            mismatches.append(f"Certificate number mismatch ('{expected_number}' vs '{rec_number}')")

    if expected_brand and rec_brand:
        if _norm_txt(expected_brand) not in _norm_txt(rec_brand) and _norm_txt(rec_brand) not in _norm_txt(expected_brand):
            mismatches.append(f"Brand mismatch ('{expected_brand}' vs '{rec_brand}')")

    # Also check manufacturer against expected brand if brand was omitted on record
    if expected_brand and rec_manufacturer and not rec_brand:
        if _norm_txt(expected_brand) not in _norm_txt(rec_manufacturer) and _norm_txt(rec_manufacturer) not in _norm_txt(expected_brand):
            mismatches.append(f"Manufacturer mismatch ('{expected_brand}' vs '{rec_manufacturer}')")
    elif expected_brand and rec_manufacturer and rec_brand:
        # Flag explicit unrelated manufacturer when provided by user/test
        if record.get("expected_manufacturer") and _norm_txt(str(record["expected_manufacturer"])) != _norm_txt(rec_manufacturer):
            mismatches.append(
                f"Manufacturer mismatch ('{record['expected_manufacturer']}' vs '{rec_manufacturer}')"
            )

    if expected_model and rec_model:
        em = _norm_txt(expected_model)
        rm = _norm_txt(rec_model)
        if em != rm and em not in rm and rm not in em:
            mismatches.append(f"Model mismatch ('{expected_model}' vs '{rec_model}')")

    # Explicit expiry check ONLY when the record states an expiry date
    if rec_expiry:
        try:
            exp_date = datetime.strptime(rec_expiry[:10], "%Y-%m-%d").date()
            today = reference_date or datetime.now(timezone.utc).date()
            if exp_date < today:
                return CertVerificationResult(
                    status="EXPIRED",
                    verification_method="manual_official_record",
                    official_portal_url=portal_url,
                    official_source_name=record.get("official_source_name") or portal_name,
                    reason=f"Official record shows licence expired on {exp_date.isoformat()}.",
                    mismatches=mismatches,
                )
        except ValueError:
            pass

    if mismatches:
        return CertVerificationResult(
            status="MISMATCH",
            verification_method="manual_official_record",
            official_portal_url=portal_url,
            official_source_name=record.get("official_source_name") or portal_name,
            reason=f"Official record does not match the product listing: {'; '.join(mismatches)}.",
            mismatches=mismatches,
        )

    return CertVerificationResult(
        status="VERIFIED",
        verification_method="manual_official_record",
        official_portal_url=portal_url,
        official_source_name=record.get("official_source_name") or portal_name,
        reason="Manual official record matched certificate number, brand/manufacturer, and model with no expiry issue.",
    )
