from __future__ import annotations

import logging
from typing import Any, Dict, List

from app.config import settings

logger = logging.getLogger("verixa.explanation")


def generate_recommendations(
    conflicts: List[Dict[str, Any]],
    missing_fields: List[Dict[str, Any]],
    claims: List[Dict[str, Any]],
    sources: List[Dict[str, Any]],
) -> List[str]:
    recs: List[str] = []
    if conflicts:
        names = ", ".join(c["label"] for c in conflicts[:4])
        recs.append(f"Confirm conflicting specifications ({names}) directly with the seller or manufacturer invoice before purchasing.")
    contradicted = [c for c in claims if c["status"] == "Contradicted"]
    if contradicted:
        recs.append(
            f"{len(contradicted)} claim(s) directly contradict authoritative evidence. Rely on verified manufacturer figures rather than listing headlines."
        )
    unverified = [c for c in claims if c["status"] == "Unverified"]
    if unverified:
        recs.append(
            f"Request official test certificates or standard numbers for {len(unverified)} unverified claim(s) before paying a premium for them."
        )
    if missing_fields:
        names = ", ".join(m["label"] for m in missing_fields[:4])
        recs.append(f"Check missing required specification(s): {names}.")
    outdated = [s for s in sources if s.get("freshness_status") == "Outdated"]
    if outdated:
        recs.append(
            f"{len(outdated)} source(s) are outdated. Look for a more recent datasheet or listing update."
        )
    failed = [s for s in sources if s.get("fetch_status") == "failed"]
    if failed:
        recs.append(
            f"{len(failed)} URL source(s) failed to fetch and were excluded from verification. Re-try or upload a document copy."
        )
    if not recs:
        recs.append("All checked specifications are consistent and no claims were contradicted across the provided sources.")
    return recs


def build_rule_based_explanation(
    product_name: str,
    completeness_pct: float,
    conflicts: List[Dict[str, Any]],
    consistent: List[Dict[str, Any]],
    incomplete: List[Dict[str, Any]],
    missing_fields: List[Dict[str, Any]],
    claims: List[Dict[str, Any]],
    sources: List[Dict[str, Any]],
) -> str:
    supported = sum(1 for c in claims if c["status"] == "Supported")
    contradicted = sum(1 for c in claims if c["status"] == "Contradicted")
    unverified = sum(1 for c in claims if c["status"] == "Unverified")

    ok_sources = [s for s in sources if s.get("fetch_status") == "ok"]
    outdated = sum(1 for s in ok_sources if s.get("freshness_status") == "Outdated")
    unknown_date = sum(1 for s in ok_sources if s.get("freshness_status") == "Unknown date")

    parts: List[str] = [
        f"VERIXA analyzed {len(ok_sources)} verified source(s) for {product_name}. "
        f"Specification completeness is {completeness_pct:.0f}% based on required category fields."
    ]
    if conflicts:
        items = ", ".join(c["label"] for c in conflicts)
        parts.append(f"Conflicting values were detected for: {items}.")
    elif consistent:
        parts.append(f"{len(consistent)} specification(s) matched consistently across multiple sources.")

    if incomplete:
        items = ", ".join(i["label"] for i in incomplete)
        parts.append(f"Single-source coverage (incomplete cross-check) applies to: {items}.")

    if missing_fields:
        items = ", ".join(m["label"] for m in missing_fields)
        parts.append(f"Missing information (not treated as contradicted): {items}.")

    if claims:
        parts.append(
            f"Of {len(claims)} extracted claim(s): {supported} supported, {contradicted} contradicted, "
            f"and {unverified} unverified."
        )
    else:
        parts.append("No marketing, safety, or certification claims were extracted from the provided sources.")

    if outdated or unknown_date:
        date_bits = []
        if outdated:
            date_bits.append(f"{outdated} outdated")
        if unknown_date:
            date_bits.append(f"{unknown_date} with unknown date")
        parts.append(f"Source freshness note: {', '.join(date_bits)}.")

    return " ".join(parts)


def generate_consumer_explanation(
    findings_payload: Dict[str, Any],
    prefer_gemini: bool = True,
) -> tuple[str, str]:
    """
    Generate plain-language consumer summary strictly from computed findings.
    Returns (explanation_text, mode_used).
    """
    fallback_text = build_rule_based_explanation(
        product_name=findings_payload["product_name"],
        completeness_pct=findings_payload["completeness_pct"],
        conflicts=findings_payload["conflicts"],
        consistent=findings_payload["consistent"],
        incomplete=findings_payload["incomplete"],
        missing_fields=findings_payload["missing_fields"],
        claims=findings_payload["claims"],
        sources=findings_payload["sources"],
    )

    if not (prefer_gemini and settings.has_gemini_key):
        return fallback_text, "local_demo"

    try:
        import json
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=settings.gemini_api_key.strip())
        prompt = (
            "Write a concise, objective, plain-language consumer summary (3-5 sentences) strictly from the "
            "computed verification JSON below.\n"
            "STRICT RULES:\n"
            "- Do NOT invent any new facts, specs, prices, ratings, or sources.\n"
            "- Do NOT change any status labels.\n"
            "- Never describe missing information as contradicted.\n\n"
            f"COMPUTED FINDINGS:\n{json.dumps(findings_payload, indent=2)}"
        )
        response = client.models.generate_content(
            model=settings.gemini_model,
            contents=prompt,
            config=types.GenerateContentConfig(temperature=0.0),
        )
        text = (response.text or "").strip()
        if text:
            return text, "gemini"
    except Exception as exc:
        logger.warning("Gemini explanation generation failed; using rule-based explanation: %s", exc)

    return fallback_text, "local_demo"
