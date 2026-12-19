from __future__ import annotations

from typing import Any, Dict, List


def compute_limitations(
    sources: List[Dict[str, Any]],
    verification_results: List[Dict[str, Any]],
    identity_checks: List[Dict[str, Any]],
    failed_steps: List[str],
    required_fields_count: int,
    present_fields_count: int,
    certifications: List[Dict[str, Any]] | None = None,
) -> Dict[str, Any]:
    """
    Transparent counts & plain-English limitations panel.
    Explicitly separates EVIDENCE COVERAGE from CLAIM TRUTH — NO arbitrary confidence scores.
    """
    total_submitted = len(sources)
    fetched_ok = sum(1 for s in sources if s.get("fetch_status") == "ok")
    failed_or_blocked = sum(1 for s in sources if s.get("fetch_status") == "failed")
    undated = sum(1 for s in sources if s.get("fetch_status") == "ok" and s.get("freshness_status") == "Unknown date")
    outdated = sum(1 for s in sources if s.get("fetch_status") == "ok" and s.get("freshness_status") == "Outdated")

    spec_checks = [vr for vr in verification_results if vr.get("result_type") == "spec_check"]
    single_source_fields = [
        vr["label"] for vr in spec_checks if vr.get("status") in ("SINGLE_SOURCE", "INCOMPLETE")
    ]
    missing_fields = [
        vr["label"] for vr in verification_results if vr.get("result_type") == "missing_field"
    ]
    excluded_variants = [
        ic for ic in identity_checks if ic.get("excluded_from_conflicts")
    ]
    unverified_certs = [
        c for c in (certifications or []) if c.get("status") == "UNABLE_TO_VERIFY"
    ]

    limitations: List[str] = []
    if failed_or_blocked > 0:
        limitations.append(
            f"{failed_or_blocked} submitted source(s) could not be fetched or were blocked for safety; they were excluded from verification."
        )
    if undated > 0:
        limitations.append(
            f"{undated} source(s) had no detectable publication date (marked 'Unknown date', never 'Outdated')."
        )
    if outdated > 0:
        limitations.append(
            f"{outdated} source(s) exceeded the freshness threshold and may reflect older product revisions."
        )
    if single_source_fields:
        limitations.append(
            f"{len(single_source_fields)} specification(s) were reported by only one source ({', '.join(single_source_fields[:5])}) and could not be cross-checked."
        )
    if missing_fields:
        limitations.append(
            f"{len(missing_fields)} required category field(s) were absent from all verified sources ({', '.join(missing_fields[:5])}). Missing evidence is not proof of deception."
        )
    if excluded_variants:
        limitations.append(
            f"{len(excluded_variants)} source(s) were excluded from spec-conflict detection because product identity did not match the target variant."
        )
    if unverified_certs:
        limitations.append(
            f"{len(unverified_certs)} certification number(s) could not be verified automatically (external official API unavailable); manual portal check recommended."
        )
    if failed_steps:
        limitations.append(
            f"Pipeline step(s) degraded or failed gracefully: {', '.join(failed_steps)}."
        )
    if fetched_ok < 2:
        limitations.append(
            "Fewer than 2 readable sources were available, so cross-source conflict detection was limited."
        )

    return {
        "counts": {
            "sources_submitted": total_submitted,
            "sources_fetched_ok": fetched_ok,
            "sources_failed_or_blocked": failed_or_blocked,
            "sources_undated": undated,
            "sources_outdated": outdated,
            "fields_covered": present_fields_count,
            "fields_applicable": required_fields_count,
            "single_source_fields_count": len(single_source_fields),
            "missing_fields_count": len(missing_fields),
            "excluded_variant_sources_count": len(excluded_variants),
        },
        "single_source_fields": single_source_fields,
        "missing_fields": missing_fields,
        "limitations": limitations,
        "separation_note": (
            "Evidence coverage measures how many sources and fields were available to inspect. "
            "It is kept separate from whether any individual claim is Supported, Contradicted, or Unverified."
        ),
    }
