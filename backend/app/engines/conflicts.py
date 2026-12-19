from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from app.config import FIELD_DISPLAY_LABELS
from app.engines.normalization import NormalizedValue, normalize_field_value, normalize_model_number, values_match


@dataclass
class SpecObservation:
    source_id: int
    source_title: str
    reliability_category: str
    field_key: str
    raw_value: str
    normalized: NormalizedValue
    model_variant: Optional[str]
    evidence_id: Optional[int] = None


@dataclass
class ConflictFinding:
    field_key: str
    label: str
    status: str  # CONSISTENT, CONFLICTING, SINGLE_SOURCE, INCOMPLETE, DIFFERENT_VARIANT
    consensus_value: Optional[str]
    reason: str
    evidence_ids: List[int] = field(default_factory=list)
    details: Dict[str, Any] = field(default_factory=dict)


def _pick_preferred_value(observations: List[SpecObservation]) -> str:
    """Prefer Manufacturer > Certification body > Seller > User text > Unknown."""
    priority = {
        "Manufacturer": 0,
        "Certification body": 1,
        "Seller": 2,
        "User text": 3,
        "Unknown": 4,
    }
    ordered = sorted(observations, key=lambda o: priority.get(o.reliability_category, 9))
    return ordered[0].normalized.normalized


def _observation_to_dict(obs: SpecObservation) -> Dict[str, Any]:
    return {
        "source_id": obs.source_id,
        "source_title": obs.source_title,
        "reliability_category": obs.reliability_category,
        "raw_value": obs.raw_value,
        "normalized_value": obs.normalized.normalized,
        "model_variant": obs.model_variant,
        "evidence_id": obs.evidence_id,
    }


def detect_conflicts(
    observations: List[SpecObservation],
    total_successful_sources: int,
    primary_model: Optional[str] = None,
) -> List[ConflictFinding]:
    """
    Deterministically evaluate cross-source agreement per specification field.
    - Groups by normalized model/variant; distinct model numbers produce DIFFERENT_VARIANT, never CONFLICTING.
    - Outcomes: CONSISTENT, CONFLICTING, SINGLE_SOURCE, INCOMPLETE, DIFFERENT_VARIANT.
    """
    by_field: Dict[str, List[SpecObservation]] = defaultdict(list)
    for obs in observations:
        by_field[obs.field_key].append(obs)

    norm_primary = normalize_model_number(primary_model)
    findings: List[ConflictFinding] = []

    for field_key in sorted(by_field.keys()):
        field_obs = by_field[field_key]
        label = FIELD_DISPLAY_LABELS.get(field_key, field_key.replace("_", " ").title())

        # Deduplicate multiple identical mentions within the same source
        per_source: Dict[int, SpecObservation] = {}
        for o in field_obs:
            if o.source_id not in per_source:
                per_source[o.source_id] = o
        unique_obs = list(per_source.values())
        ev_ids = [o.evidence_id for o in unique_obs if o.evidence_id is not None]

        # Collect distinct explicit model variants
        distinct_variants = {
            normalize_model_number(o.model_variant)
            for o in unique_obs
            if o.model_variant
        }
        distinct_variants.discard(None)

        # If field itself is "model" and multiple distinct model numbers exist, flag as variant difference
        if field_key == "model" and len(distinct_variants | {normalize_model_number(o.raw_value) for o in unique_obs}) > 1:
            models_list = sorted({normalize_model_number(o.raw_value) or o.raw_value for o in unique_obs})
            findings.append(
                ConflictFinding(
                    field_key=field_key,
                    label=label,
                    status="DIFFERENT_VARIANT",
                    consensus_value=None,
                    reason=(
                        f"Multiple model numbers detected ({', '.join(models_list)}). "
                        "Differences between them are treated as separate variants, not conflicts."
                    ),
                    evidence_ids=ev_ids,
                    details={"observations": [_observation_to_dict(o) for o in unique_obs], "variants": models_list},
                )
            )
            continue

        # Cluster observations by model variant (unlabeled sources group with primary model if present)
        by_variant: Dict[str, List[SpecObservation]] = defaultdict(list)
        for o in unique_obs:
            var = normalize_model_number(o.model_variant) or norm_primary or "__default__"
            by_variant[var].append(o)

        # Check within-variant consistency first
        any_conflict = False
        conflict_pairs: List[str] = []
        for var, var_obs in by_variant.items():
            if len(var_obs) < 2:
                continue
            ref = var_obs[0]
            for other in var_obs[1:]:
                if not values_match(field_key, ref.normalized, other.normalized):
                    # Special case: battery reported in Wh vs hours is not directly contradictory units
                    if (
                        field_key == "battery"
                        and ref.normalized.unit
                        and other.normalized.unit
                        and ref.normalized.unit != other.normalized.unit
                    ):
                        continue
                    any_conflict = True
                    conflict_pairs.append(
                        f"{ref.source_title}: '{ref.normalized.normalized}' vs {other.source_title}: '{other.normalized.normalized}'"
                    )

        if any_conflict:
            preferred = _pick_preferred_value(unique_obs)
            findings.append(
                ConflictFinding(
                    field_key=field_key,
                    label=label,
                    status="CONFLICTING",
                    consensus_value=preferred,
                    reason=f"Conflicting {label} values found for the same variant: {'; '.join(conflict_pairs)}.",
                    evidence_ids=ev_ids,
                    details={"observations": [_observation_to_dict(o) for o in unique_obs]},
                )
            )
            continue

        # No within-variant conflict. Check if different variants disagree with each other.
        if len(by_variant) > 1:
            all_vals = [o.normalized for o in unique_obs]
            ref = all_vals[0]
            cross_variant_diff = any(not values_match(field_key, ref, v) for v in all_vals[1:])
            if cross_variant_diff:
                var_summary = ", ".join(
                    f"{v}: {obs_list[0].normalized.normalized}" for v, obs_list in sorted(by_variant.items())
                )
                findings.append(
                    ConflictFinding(
                        field_key=field_key,
                        label=label,
                        status="DIFFERENT_VARIANT",
                        consensus_value=None,
                        reason=f"Values differ across distinct model variants ({var_summary}). Treated as different variant, not a conflict.",
                        evidence_ids=ev_ids,
                        details={"observations": [_observation_to_dict(o) for o in unique_obs]},
                    )
                )
                continue

        # Determine CONSISTENT vs INCOMPLETE vs SINGLE_SOURCE
        if len(unique_obs) >= 2:
            # Handle incompatible battery units gracefully (e.g. 56 Wh vs 9 hours)
            units = {o.normalized.unit for o in unique_obs if o.normalized.unit}
            if field_key == "battery" and len(units) > 1:
                findings.append(
                    ConflictFinding(
                        field_key=field_key,
                        label=label,
                        status="INCOMPLETE",
                        consensus_value=_pick_preferred_value(unique_obs),
                        reason=(
                            f"Battery is reported in different non-comparable units ({', '.join(sorted(units))}) "
                            "across sources; cannot confirm equivalence."
                        ),
                        evidence_ids=ev_ids,
                        details={"observations": [_observation_to_dict(o) for o in unique_obs]},
                    )
                )
                continue
            preferred = _pick_preferred_value(unique_obs)
            findings.append(
                ConflictFinding(
                    field_key=field_key,
                    label=label,
                    status="CONSISTENT",
                    consensus_value=preferred,
                    reason=f"{label} matches across {len(unique_obs)} sources ({preferred}).",
                    evidence_ids=ev_ids,
                    details={"observations": [_observation_to_dict(o) for o in unique_obs]},
                )
            )
        elif total_successful_sources >= 2:
            only = unique_obs[0]
            findings.append(
                ConflictFinding(
                    field_key=field_key,
                    label=label,
                    status="INCOMPLETE",
                    consensus_value=only.normalized.normalized,
                    reason=(
                        f"{label} ({only.normalized.normalized}) is only reported in '{only.source_title}' "
                        f"and not mentioned in the other {total_successful_sources - 1} source(s)."
                    ),
                    evidence_ids=ev_ids,
                    details={
                        "observations": [_observation_to_dict(only)],
                        "missing_in_count": total_successful_sources - 1,
                    },
                )
            )
        else:
            only = unique_obs[0]
            findings.append(
                ConflictFinding(
                    field_key=field_key,
                    label=label,
                    status="SINGLE_SOURCE",
                    consensus_value=only.normalized.normalized,
                    reason=f"{label} ({only.normalized.normalized}) comes from a single source and has not been cross-checked.",
                    evidence_ids=ev_ids,
                    details={"observations": [_observation_to_dict(only)]},
                )
            )

    return findings


def build_spec_observation(
    source_id: int,
    source_title: str,
    reliability_category: str,
    field_key: str,
    raw_value: str,
    model_variant: Optional[str] = None,
    evidence_id: Optional[int] = None,
) -> SpecObservation:
    norm = normalize_field_value(field_key, raw_value)
    return SpecObservation(
        source_id=source_id,
        source_title=source_title,
        reliability_category=reliability_category,
        field_key=field_key,
        raw_value=raw_value,
        normalized=norm,
        model_variant=normalize_model_number(model_variant),
        evidence_id=evidence_id,
    )
