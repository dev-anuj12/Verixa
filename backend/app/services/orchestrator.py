from __future__ import annotations

import logging
import time
from typing import Any, Callable, Dict, List, Optional

from sqlalchemy.orm import Session

from app import models

logger = logging.getLogger("verixa.orchestrator")


class AnalysisOrchestrator:
    """
    Deterministic task-graph orchestrator running verification stages across:
      - Product Identity
      - Evidence Verification
      - Purchase Risk
      - Complaint Analysis
      - Consumer Protection

    Logs each step's inputs, outputs, duration_ms, status, and provenance evidence IDs.
    Any single step failure degrades gracefully and is recorded in `failed_steps`
    (surfaced in the Limitations panel) so the remaining results still render.
    Rule-based steps are explicitly services/steps, NOT labeled 'agents'.
    """

    def __init__(self, db: Session, analysis_id: int):
        self.db = db
        self.analysis_id = analysis_id
        self.failed_steps: List[str] = []
        self.step_results: Dict[str, Any] = {}

    def clear_previous_logs(self) -> None:
        self.db.query(models.AnalysisStepLog).filter(
            models.AnalysisStepLog.analysis_id == self.analysis_id
        ).delete(synchronize_session=False)
        self.db.flush()

    def run_step(
        self,
        step_name: str,
        service_group: str,
        enabled: bool,
        fn: Callable[[], Dict[str, Any]],
        inputs_summary: Optional[Dict[str, Any]] = None,
    ) -> Optional[Dict[str, Any]]:
        if not enabled:
            self.db.add(
                models.AnalysisStepLog(
                    analysis_id=self.analysis_id,
                    step_name=step_name,
                    service_group=service_group,
                    status="skipped",
                    duration_ms=0,
                    inputs_summary=inputs_summary or {},
                    outputs_summary={"reason": "Feature flag disabled"},
                    provenance_evidence_ids=[],
                )
            )
            self.db.flush()
            return None

        start = time.perf_counter()
        try:
            out = fn() or {}
            elapsed_ms = int((time.perf_counter() - start) * 1000)
            prov_ids = [int(x) for x in (out.pop("_provenance_evidence_ids", None) or []) if x is not None]
            self.db.add(
                models.AnalysisStepLog(
                    analysis_id=self.analysis_id,
                    step_name=step_name,
                    service_group=service_group,
                    status="completed",
                    duration_ms=elapsed_ms,
                    inputs_summary=inputs_summary or {},
                    outputs_summary=out,
                    provenance_evidence_ids=sorted(set(prov_ids))[:200],
                )
            )
            self.db.flush()
            self.step_results[step_name] = out
            return out
        except Exception as exc:
            elapsed_ms = int((time.perf_counter() - start) * 1000)
            logger.exception("Orchestrator step '%s' failed for analysis %s: %s", step_name, self.analysis_id, exc)
            self.failed_steps.append(step_name)
            self.db.add(
                models.AnalysisStepLog(
                    analysis_id=self.analysis_id,
                    step_name=step_name,
                    service_group=service_group,
                    status="failed",
                    duration_ms=elapsed_ms,
                    inputs_summary=inputs_summary or {},
                    outputs_summary={},
                    provenance_evidence_ids=[],
                    error_message=str(exc),
                )
            )
            self.db.flush()
            return None
