from __future__ import annotations

from dataclasses import dataclass
from typing import List, Set

from app.config import FIELD_DISPLAY_LABELS, REQUIRED_FIELDS_BY_CATEGORY


@dataclass
class MissingFieldFinding:
    field_key: str
    label: str
    status: str  # Always "MISSING"
    reason: str


@dataclass
class CompletenessReport:
    category: str
    required_fields: List[str]
    present_fields: List[str]
    missing_findings: List[MissingFieldFinding]
    completeness_pct: float


def evaluate_missing_info(category: str, present_field_keys: Set[str]) -> CompletenessReport:
    cat = (category or "other").lower()
    required = REQUIRED_FIELDS_BY_CATEGORY.get(cat, REQUIRED_FIELDS_BY_CATEGORY["other"])
    present = [f for f in required if f in present_field_keys]
    missing: List[MissingFieldFinding] = []
    for f in required:
        if f not in present_field_keys:
            label = FIELD_DISPLAY_LABELS.get(f, f.title())
            missing.append(
                MissingFieldFinding(
                    field_key=f,
                    label=label,
                    status="MISSING",
                    reason=f"Required {cat} field '{label}' was not found in any verified source. Missing info is never treated as contradicted.",
                )
            )
    pct = round((len(present) / len(required)) * 100.0, 1) if required else 100.0
    return CompletenessReport(
        category=cat,
        required_fields=required,
        present_fields=present,
        missing_findings=missing,
        completeness_pct=pct,
    )
