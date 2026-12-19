from __future__ import annotations

from typing import Any, Dict, List


def build_contradiction_network(
    claims: List[Dict[str, Any]],
    sources: List[Dict[str, Any]],
    evidence_map: Dict[int, Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Build deterministic Claim Contradiction Network graph (React Flow compatible)
    directly from stored Claims, Sources, and Evidence DB rows.
    Nodes:
      - claim nodes (status: Supported | Contradicted | Unverified)
      - source nodes (reliability_category, freshness_status)
      - missing-evidence nodes (when a claim has neither supporting nor contradicting authoritative evidence)
    Edges:
      - asserted_by (source -> claim)
      - supports (evidence source -> claim)
      - contradicts (evidence source -> claim)
      - missing_evidence (claim -> missing node)
    """
    nodes: List[Dict[str, Any]] = []
    edges: List[Dict[str, Any]] = []
    source_by_id = {s["id"]: s for s in sources}
    used_source_ids: set[int] = set()

    # Column layout for clean readability without overlapping
    claim_y = 60
    source_positions: Dict[int, int] = {}

    for idx, cl in enumerate(claims):
        cid = f"claim-{cl['id']}"
        status = cl["status"]
        nodes.append({
            "id": cid,
            "type": "claim",
            "position": {"x": 380, "y": claim_y + idx * 130},
            "data": {
                "label": cl["claim_text"],
                "status": status,
                "claim_type": cl["claim_type"],
                "reason": cl["reason"],
                "db_id": cl["id"],
                "source_title": cl["source_title"],
                "snippet": cl.get("evidence_snippet"),
            },
        })

        # Origin source edge
        orig_sid = cl["source_id"]
        if orig_sid in source_by_id:
            used_source_ids.add(orig_sid)
            edges.append({
                "id": f"e-orig-{orig_sid}-{cl['id']}",
                "source": f"source-{orig_sid}",
                "target": cid,
                "label": "states",
                "relation": "states",
                "evidence_id": cl.get("evidence_id"),
                "snippet": cl.get("evidence_snippet"),
            })

        # Supporting evidence edges
        supp_ids = cl.get("supporting_evidence_ids") or []
        for eid in supp_ids:
            ev = evidence_map.get(eid)
            if not ev:
                continue
            sid = ev["source_id"]
            used_source_ids.add(sid)
            edges.append({
                "id": f"e-sup-{eid}-{cl['id']}",
                "source": f"source-{sid}",
                "target": cid,
                "label": "supports",
                "relation": "supports",
                "evidence_id": eid,
                "snippet": ev["snippet"],
                "page": ev.get("page"),
            })

        # Contradicting evidence edges
        contra_ids = cl.get("contradicting_evidence_ids") or []
        for eid in contra_ids:
            ev = evidence_map.get(eid)
            if not ev:
                continue
            sid = ev["source_id"]
            used_source_ids.add(sid)
            edges.append({
                "id": f"e-con-{eid}-{cl['id']}",
                "source": f"source-{sid}",
                "target": cid,
                "label": "contradicts",
                "relation": "contradicts",
                "evidence_id": eid,
                "snippet": ev["snippet"],
                "page": ev.get("page"),
            })

        # Missing evidence node for unverified claims without corroborating/contradicting links
        if status == "Unverified" and not supp_ids and not contra_ids:
            mid = f"missing-{cl['id']}"
            nodes.append({
                "id": mid,
                "type": "missing",
                "position": {"x": 760, "y": claim_y + idx * 130},
                "data": {
                    "label": "No authoritative evidence found",
                    "status": "MISSING",
                    "reason": cl["reason"],
                    "claim_id": cl["id"],
                },
            })
            edges.append({
                "id": f"e-miss-{cl['id']}",
                "source": cid,
                "target": mid,
                "label": "lacks proof",
                "relation": "missing",
            })

    # Add source nodes on the left column
    for s_idx, sid in enumerate(sorted(used_source_ids)):
        s = source_by_id[sid]
        source_positions[sid] = 60 + s_idx * 150
        # Attach all snippets from this source for quick click-through inspection
        src_snippets = [
            {
                "evidence_id": ev["id"],
                "snippet": ev["snippet"],
                "page": ev.get("page"),
                "url": ev.get("url"),
            }
            for ev in evidence_map.values()
            if ev["source_id"] == sid
        ]
        nodes.append({
            "id": f"source-{sid}",
            "type": "source",
            "position": {"x": 20, "y": source_positions[sid]},
            "data": {
                "label": s["title"],
                "db_id": sid,
                "reliability_category": s["reliability_category"],
                "freshness_status": s["freshness_status"],
                "published_date": s.get("published_date"),
                "url": s.get("url"),
                "source_type": s["source_type"],
                "snippets": src_snippets,
            },
        })

    return {
        "nodes": nodes,
        "edges": edges,
        "counts": {
            "claims": len(claims),
            "sources": len(used_source_ids),
            "missing_evidence_nodes": sum(1 for n in nodes if n["type"] == "missing"),
            "edges": len(edges),
        },
    }
