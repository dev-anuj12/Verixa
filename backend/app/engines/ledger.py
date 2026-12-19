from __future__ import annotations

import hashlib
import json
import re
from typing import Any, Dict, List, Optional


def _norm_compare(val: Any) -> str:
    return re.sub(r"\s+", " ", str(val or "").strip()).lower()


def compute_listing_text_hash(source_texts: List[str]) -> str:
    """Stable SHA-256 hash over sorted source texts (immutable snapshot fingerprint)."""
    normalized = sorted(t.strip() for t in source_texts if t and t.strip())
    payload = "\n---\n".join(normalized).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def build_identity_fingerprint(brand: Optional[str], model: Optional[str], region: Optional[str] = None) -> str:
    parts = [p.strip().upper() for p in (brand, model, region) if p and p.strip()]
    return "|".join(parts) if parts else "UNKNOWN"


def diff_snapshots(
    from_snapshot: Dict[str, Any],
    to_snapshot: Dict[str, Any],
) -> List[Dict[str, Any]]:
    """
    Compare two immutable Promise Ledger snapshots deterministically.
    Returns structured changes with change_type: added | removed | changed | VARIANT_DIFFERENCE.
    If identity differs between snapshots, labels VARIANT_DIFFERENCE instead of a listing change.
    """
    changes: List[Dict[str, Any]] = []

    fp_from = (from_snapshot.get("identity_fingerprint") or "").strip().upper()
    fp_to = (to_snapshot.get("identity_fingerprint") or "").strip().upper()

    if fp_from and fp_to and fp_from != "UNKNOWN" and fp_to != "UNKNOWN" and fp_from != fp_to:
        return [
            {
                "section": "identity",
                "key": "identity_fingerprint",
                "label": "Product Identity",
                "change_type": "VARIANT_DIFFERENCE",
                "old_value": fp_from,
                "new_value": fp_to,
                "old_evidence": None,
                "new_evidence": None,
                "note": "Snapshots reference different product identities/variants; differences are labeled VARIANT_DIFFERENCE, not listing changes.",
            }
        ]

    # 1. Compare specifications dict: {field_key: {"value": ..., "status": ..., "evidence": [...]}}
    old_specs: Dict[str, Dict[str, Any]] = from_snapshot.get("specs_json") or {}
    new_specs: Dict[str, Dict[str, Any]] = to_snapshot.get("specs_json") or {}
    all_keys = sorted(set(old_specs.keys()) | set(new_specs.keys()))

    for key in all_keys:
        old_item = old_specs.get(key)
        new_item = new_specs.get(key)
        label = (new_item or old_item or {}).get("label") or key.replace("_", " ").title()

        if old_item is None and new_item is not None:
            changes.append({
                "section": "specification",
                "key": key,
                "label": label,
                "change_type": "added",
                "old_value": None,
                "new_value": new_item.get("raw_value") or new_item.get("value"),
                "old_evidence": None,
                "new_evidence": new_item.get("snippet"),
            })
        elif old_item is not None and new_item is None:
            changes.append({
                "section": "specification",
                "key": key,
                "label": label,
                "change_type": "removed",
                "old_value": old_item.get("raw_value") or old_item.get("value"),
                "new_value": None,
                "old_evidence": old_item.get("snippet"),
                "new_evidence": None,
            })
        elif old_item is not None and new_item is not None:
            old_cmp = _norm_compare(old_item.get("value") or old_item.get("raw_value"))
            new_cmp = _norm_compare(new_item.get("value") or new_item.get("raw_value"))
            if old_cmp != new_cmp:
                changes.append({
                    "section": "specification",
                    "key": key,
                    "label": label,
                    "change_type": "changed",
                    "old_value": old_item.get("raw_value") or old_item.get("value"),
                    "new_value": new_item.get("raw_value") or new_item.get("value"),
                    "old_evidence": old_item.get("snippet"),
                    "new_evidence": new_item.get("snippet"),
                })

    # 2. Compare claims list by normalized claim_text
    old_claims: Dict[str, Dict[str, Any]] = {
        (c.get("claim_text") or "").strip().lower(): c
        for c in (from_snapshot.get("claims_json") or [])
        if c.get("claim_text")
    }
    new_claims: Dict[str, Dict[str, Any]] = {
        (c.get("claim_text") or "").strip().lower(): c
        for c in (to_snapshot.get("claims_json") or [])
        if c.get("claim_text")
    }

    for ck in sorted(set(old_claims.keys()) | set(new_claims.keys())):
        oc = old_claims.get(ck)
        nc = new_claims.get(ck)
        if oc is None and nc is not None:
            changes.append({
                "section": "claim",
                "key": ck[:60],
                "label": f"Claim ({nc.get('claim_type', 'claim')})",
                "change_type": "added",
                "old_value": None,
                "new_value": nc.get("claim_text"),
                "old_evidence": None,
                "new_evidence": nc.get("snippet"),
            })
        elif oc is not None and nc is None:
            changes.append({
                "section": "claim",
                "key": ck[:60],
                "label": f"Claim ({oc.get('claim_type', 'claim')})",
                "change_type": "removed",
                "old_value": oc.get("claim_text"),
                "new_value": None,
                "old_evidence": oc.get("snippet"),
                "new_evidence": None,
            })
        elif oc is not None and nc is not None and oc.get("status") != nc.get("status"):
            changes.append({
                "section": "claim",
                "key": ck[:60],
                "label": f"Claim Status: {nc.get('claim_text', '')[:50]}",
                "change_type": "changed",
                "old_value": oc.get("status"),
                "new_value": nc.get("status"),
                "old_evidence": oc.get("snippet"),
                "new_evidence": nc.get("snippet"),
            })

    return changes


def canonical_json_hash(obj: Any) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, default=str).encode("utf-8")).hexdigest()
