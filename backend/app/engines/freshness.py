from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timezone
from typing import Optional


@dataclass
class FreshnessResult:
    status: str  # Recent, Outdated, Unknown date
    age_days: Optional[int]
    reason: str


def evaluate_freshness(
    published_date_iso: Optional[str],
    threshold_days: int = 365,
    reference_date: Optional[date] = None,
) -> FreshnessResult:
    """
    Classify source freshness strictly by date comparison.
    Undated sources MUST return 'Unknown date' — never 'Outdated'.
    """
    if not published_date_iso or not published_date_iso.strip():
        return FreshnessResult(
            status="Unknown date",
            age_days=None,
            reason="No publication or update date was found in this source. Undated sources are never marked Outdated.",
        )

    try:
        parsed = datetime.strptime(published_date_iso.strip()[:10], "%Y-%m-%d").date()
    except ValueError:
        return FreshnessResult(
            status="Unknown date",
            age_days=None,
            reason=f"Source date '{published_date_iso}' could not be parsed as YYYY-MM-DD.",
        )

    today = reference_date or datetime.now(timezone.utc).date()
    age_days = (today - parsed).days

    if age_days < 0:
        return FreshnessResult(
            status="Recent",
            age_days=age_days,
            reason=f"Source date ({parsed.isoformat()}) is within the {threshold_days}-day freshness window.",
        )

    if age_days <= threshold_days:
        return FreshnessResult(
            status="Recent",
            age_days=age_days,
            reason=f"Published {age_days} days ago ({parsed.isoformat()}), within the {threshold_days}-day threshold.",
        )

    return FreshnessResult(
        status="Outdated",
        age_days=age_days,
        reason=f"Published {age_days} days ago ({parsed.isoformat()}), exceeding the {threshold_days}-day freshness threshold.",
    )
