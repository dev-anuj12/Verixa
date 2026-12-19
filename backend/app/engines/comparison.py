from __future__ import annotations

import json
import logging
from typing import Any, Dict, List

from app.config import FIELD_DISPLAY_LABELS, settings

logger = logging.getLogger("verixa.comparison")

COMPARISON_PARAMETERS = [
    "brand",
    "model",
    "price",
    "processor",
    "ram",
    "storage",
    "battery",
    "display",
    "os",
    "warranty",
]


def build_comparison_rows(products_payload: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Build identical parameter rows across 2-3 products, showing 'Not available' for missing values."""
    rows: List[Dict[str, Any]] = []

    # Spec rows
    for key in COMPARISON_PARAMETERS:
        values: List[Dict[str, Any]] = []
        for p in products_payload:
            spec_map: Dict[str, Dict[str, Any]] = p["spec_summary"]
            if key in spec_map:
                entry = spec_map[key]
                values.append({
                    "analysis_id": p["analysis_id"],
                    "value": entry["value"] or "Not available",
                    "status": entry["status"],
                })
            else:
                values.append({
                    "analysis_id": p["analysis_id"],
                    "value": "Not available",
                    "status": "MISSING",
                })
        rows.append({
            "parameter": key,
            "label": FIELD_DISPLAY_LABELS.get(key, key.title()),
            "group": "specification",
            "values": values,
        })

    # Verification trust/quality rows (strictly computed metrics)
    meta_rows = [
        ("completeness_pct", "Spec Completeness"),
        ("conflicts_count", "Conflicts Found"),
        ("supported_claims_count", "Supported Claims"),
        ("contradicted_claims_count", "Contradicted Claims"),
        ("unverified_claims_count", "Unverified Claims"),
        ("missing_fields_count", "Missing Required Fields"),
    ]
    for key, label in meta_rows:
        values = []
        for p in products_payload:
            val = p.get(key)
            if val is None:
                disp = "Not available"
            elif key == "completeness_pct":
                disp = f"{val:.0f}%"
            else:
                disp = str(val)
            values.append({"analysis_id": p["analysis_id"], "value": disp, "status": "METRIC"})
        rows.append({
            "parameter": key,
            "label": label,
            "group": "verification",
            "values": values,
        })

    return rows


def generate_comparison_explanation(
    products_payload: List[Dict[str, Any]],
    rows: List[Dict[str, Any]],
    prefer_gemini: bool = True,
) -> tuple[str, str]:
    """Explain verified differences strictly from computed rows; never invent specs or declare an unsupported winner."""
    lines: List[str] = []
    names = ", ".join(p["product_name"] for p in products_payload)
    lines.append(f"Side-by-side verification comparison covers: {names}.")

    # Highlight notable verification integrity differences
    for p in products_payload:
        bits = [
            f"{p.get('completeness_pct', 0):.0f}% complete",
            f"{p['conflicts_count']} conflict(s)",
            f"{p['supported_claims_count']} supported / {p['contradicted_claims_count']} contradicted / {p['unverified_claims_count']} unverified claim(s)",
        ]
        lines.append(f"{p['product_name']}: " + ", ".join(bits) + ".")

    diffs: List[str] = []
    for row in rows:
        if row["group"] != "specification":
            continue
        vals = [v["value"] for v in row["values"]]
        if len(set(vals)) > 1:
            detail = " vs. ".join(f"{p['product_name']}: {v['value']}" for p, v in zip(products_payload, row["values"]))
            diffs.append(f"{row['label']} ({detail})")

    if diffs:
        lines.append("Observed specification differences: " + "; ".join(diffs[:5]) + ".")
    else:
        lines.append("No specification differences were found among the available verified fields.")

    lines.append(
        "VERIXA does not pick an overall winner without complete, conflict-free evidence across all parameters. "
        "Items listed as 'Not available' were absent from verified sources and should be checked before buying."
    )
    fallback = " ".join(lines)

    if not (prefer_gemini and settings.has_gemini_key):
        return fallback, "local_demo"

    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=settings.gemini_api_key.strip())
        compact = {
            "products": [
                {k: p[k] for k in ("product_name", "completeness_pct", "conflicts_count", "supported_claims_count", "contradicted_claims_count", "unverified_claims_count", "missing_fields_count")}
                for p in products_payload
            ],
            "rows": rows,
        }
        prompt = (
            "Write a concise, neutral comparison explanation (3-5 sentences) strictly using the verified data below.\n"
            "STRICT RULES:\n"
            "- Do NOT invent specs, prices, benchmarks, or ratings.\n"
            "- Do NOT name a winner when evidence has conflicts, contradicted claims, or 'Not available' values.\n"
            "- Clearly note any 'Not available' values or conflicts.\n\n"
            f"DATA:\n{json.dumps(compact, indent=2)}"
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
        logger.warning("Gemini comparison explanation failed; using rule-based summary: %s", exc)

    return fallback, "local_demo"
