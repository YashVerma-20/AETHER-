"""AETHER Execution Feedback Integration Layer (Phase 7.4).

Connects multi-agent execution outcomes, Phase 5 evaluation results, and
Phase 7.2/7.3 collaboration telemetry to the empirical historical evidence
system (historical_performance_records), completing the closed AETHER loop:
    Evaluate -> Remember -> Adapt -> Collaborate -> Evaluate

Preserves all Seven Mandatory Eligibility Gates (Documents 13, 15, 21, 38, 44):
  Gate 1: Experimental Condition == 'GROUP_C'
  Gate 2: Dataset Split == 'CALIBRATION' (Tasks 1-40; held-out 41-60 strictly rejected)
  Gate 3: Evaluator Type == 'AUTOMATED'
  Gate 4: Execution Status == 'COMPLETED' and Evaluator Status == 'SUCCESS'
          (both task_success=True and task_success=False admitted; no survivorship bias)
  Gate 5: Complete Telemetry (wall_clock_ms > 0, total_tokens >= 0, quality in [0.0, 1.0];
          partial token measurements cannot be claimed as complete Metric M-06 observations)
  Gate 6: Authoritative Source References (valid Task and resolvable TeamSelectionDecision topology)
  Gate 7: Duplicate Prevention (run_id not in source_run_ids; idempotent reprocessing)

Preserves explicit distinctions between:
  1. Physical model attempts (AgentAttemptTrace)
  2. Logical agent invocations (AgentNodeTrace)
  3. Collaboration handoffs (CollaborationTrace)
  4. Overall pipeline execution (pipeline_result status)
  5. Final task evaluation (EvaluationResult status, quality, constraints)
"""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Tuple, Union
from uuid import UUID

from pydantic import BaseModel, Field, field_validator
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.evaluation.historical_worker import (
    TIMEOUT_CEILING_MS,
    EligibilityGate,
    HistoricalUpdateStatus,
    apply_historical_update,
    extract_run_latency,
    extract_run_tokens,
    resolve_topology_signature,
)
from backend.models import (
    AgentExecutionRecord,
    EvaluationResult,
    ExperimentalRun,
    HistoricalPerformanceRecord,
    Task,
    TeamSelectionDecision,
)

logger = logging.getLogger(__name__)


class FeedbackStatus(str, Enum):
    """Lifecycle and integration outcome status for execution feedback."""

    ACCEPTED = "ACCEPTED"
    REJECTED = "REJECTED"
    ALREADY_PROCESSED = "ALREADY_PROCESSED"
    PENDING_BARRIER = "PENDING_BARRIER"
    ERROR = "ERROR"


class ExecutionFeedback(BaseModel):
    """Structured, immutable record of completed multi-agent execution feedback."""

    # 1. Run & Task Identity
    run_id: UUID = Field(..., description="Unique experimental run identifier")
    task_id: UUID = Field(..., description="Foreign key to evaluated benchmark or custom task")
    task_key: Optional[str] = Field(default=None, description="Benchmark task key e.g. TASK-001")
    condition_id: str = Field(..., description="Experimental condition: GROUP_A, GROUP_B, GROUP_C, or CUSTOM")
    protocol_split: Optional[str] = Field(default="CUSTOM", description="CALIBRATION, HELD_OUT, or CUSTOM")
    run_number: int = Field(default=1, ge=1, description="Repetition index (e.g. 1, 2, 3)")

    # 2. Topology & Orchestration State
    selected_topology: List[str] = Field(default_factory=list, description="Planned agent sequence")
    completed_agents: List[str] = Field(default_factory=list, description="Agents that successfully finished")
    execution_status: str = Field(..., description="Pipeline status: COMPLETED, FAILED, or INCOMPLETE")

    # 3. Execution Latency & Token Measurements
    total_wall_clock_ms: int = Field(default=0, ge=0, description="Measured monotonic execution duration in ms")
    total_tokens: Optional[int] = Field(default=None, description="Total tokens (M-06), or None if unmeasured")
    prompt_tokens: Optional[int] = Field(default=None, description="Total prompt tokens")
    completion_tokens: Optional[int] = Field(default=None, description="Total completion tokens")
    token_measurement_status: str = Field(
        default="COMPLETE",
        description="COMPLETE, PARTIAL, or UNMEASURED",
    )
    prompt_tokens_status: str = Field(
        default="COMPLETE",
        description="COMPLETE, PARTIAL, or UNMEASURED",
    )
    completion_tokens_status: str = Field(
        default="COMPLETE",
        description="COMPLETE, PARTIAL, or UNMEASURED",
    )
    known_tokens_subtotal: Optional[int] = Field(default=None, description="Known subtotal of measured tokens")

    # 4. Agent Node Traces (Logical Invocations)
    agent_node_traces: List[Dict[str, Any]] = Field(default_factory=list, description="Traces per agent node")

    # 5. Collaboration Telemetry (Phase 7.2)
    collaboration_traces: List[Dict[str, Any]] = Field(default_factory=list, description="Handoff traces")
    total_handoffs: int = Field(default=0, ge=0)
    accepted_handoffs_count: int = Field(default=0, ge=0)
    rejected_handoffs_count: int = Field(default=0, ge=0)
    excluded_agents_count: int = Field(default=0, ge=0)
    validation_warnings: List[str] = Field(default_factory=list)

    # 6. Physical Model Attempts & Retry Telemetry (Phase 7.3)
    total_attempts: int = Field(default=0, ge=0)
    recovered_attempts: int = Field(default=0, ge=0)
    failed_attempts: int = Field(default=0, ge=0)
    has_exhausted_retries: bool = Field(default=False)

    # 7. Phase 5 Evaluation Outcomes
    evaluator_type: str = Field(default="AUTOMATED", description="AUTOMATED, HUMAN, or ADJUDICATED")
    evaluator_status: str = Field(default="SUCCESS", description="SUCCESS or FAILED")
    task_success: Optional[bool] = Field(default=None, description="Binary task success (M-03)")
    task_success_reason: Optional[str] = Field(default=None)
    rubric_quality_score: Optional[float] = Field(default=None, description="Composite quality [0.0, 1.0] (M-04)")
    constraint_success: Optional[bool] = Field(default=None, description="Deterministic rule satisfaction (M-02)")
    constraint_score: Optional[float] = Field(default=None, description="Normalized constraint score [0.0, 1.0]")
    pipeline_completion: bool = Field(default=True, description="Whether pipeline reached terminal node (M-01)")

    # 8. Provenance
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    @field_validator("condition_id")
    @classmethod
    def validate_condition(cls, v: str) -> str:
        clean = v.strip().upper()
        allowed = {"GROUP_A", "GROUP_B", "GROUP_C", "CUSTOM"}
        if clean not in allowed:
            raise ValueError(f"Invalid condition_id '{v}'. Must be one of {allowed}.")
        return clean


class FeedbackValidationResult(BaseModel):
    """Validation outcome for an execution feedback packet prior to historical integration."""

    is_valid_for_persistence: bool = Field(..., description="Whether feedback record is structurally valid")
    is_eligible_for_history: bool = Field(..., description="Whether feedback satisfies all Seven Gates")
    failed_gate: Optional[str] = Field(default=None, description="Identifier of failed gate if ineligible")
    rejection_reason: Optional[str] = Field(default=None, description="Explanation for ineligibility")
    topology_signature: Optional[str] = Field(default=None, description="Resolved canonical topology signature")
    validation_details: Dict[str, Any] = Field(default_factory=dict, description="Diagnostic telemetry")


class FeedbackIntegrationResult(BaseModel):
    """Result of historical memory update attempt using execution feedback."""

    run_id: UUID = Field(..., description="Evaluated run identifier")
    status: FeedbackStatus = Field(..., description="ACCEPTED, REJECTED, ALREADY_PROCESSED, or ERROR")
    is_eligible: bool = Field(..., description="Whether run passed all Seven Gates")
    record_id: Optional[UUID] = Field(default=None, description="Updated HistoricalPerformanceRecord ID")
    failed_gate: Optional[str] = Field(default=None, description="Failed gate identifier if rejected")
    reason: Optional[str] = Field(default=None, description="Rejection or processing diagnostic reason")
    sample_count: Optional[int] = Field(default=None, description="Updated cell sample count if accepted")
    topology_signature: Optional[str] = Field(default=None, description="Canonical topology signature")
    updated_at: Optional[datetime] = Field(default=None, description="Timestamp of update")


def collect_execution_feedback(
    task: Union[Task, Dict[str, Any]],
    run: Union[ExperimentalRun, Dict[str, Any]],
    pipeline_result: Dict[str, Any],
    eval_record: Optional[Union[EvaluationResult, Dict[str, Any]]] = None,
    total_wall_clock_ms: int = 1,
    total_tokens: Optional[int] = None,
    reported_prompt_tokens: Optional[int] = None,
    reported_completion_tokens: Optional[int] = None,
    workflow_token_status: str = "COMPLETE",
    workflow_p_status: str = "COMPLETE",
    workflow_c_status: str = "COMPLETE",
    known_tokens_subtotal: Optional[int] = None,
    evaluator_type: str = "AUTOMATED",
) -> ExecutionFeedback:
    """Collect relevant completed execution telemetry and evaluation results into ExecutionFeedback.

    Extracts:
      - Task and run identity.
      - Experimental condition and protocol split.
      - Selected and completed topology.
      - Physical attempt counts and retry recovery states.
      - Logical agent invocations and intermediate statuses.
      - Collaboration handoffs, warnings, and exclusions.
      - Timing and independent token measurement statuses.
      - Evaluation outcomes (evaluator status, task success, rubric, constraints).
    """
    # 1. Identity Resolution
    if isinstance(run, dict):
        run_id = run["id"] if isinstance(run["id"], UUID) else UUID(str(run["id"]))
        condition_id = str(run.get("condition_id", "GROUP_A")).upper()
        run_number = int(run.get("run_number", 1))
    else:
        run_id = run.id
        condition_id = str(run.condition_id).upper()
        run_number = int(run.run_number or 1)

    if isinstance(task, dict):
        task_id = task["id"] if isinstance(task["id"], UUID) else UUID(str(task["id"]))
        task_key = task.get("task_key")
        protocol_split = task.get("protocol_split", "CUSTOM")
    else:
        task_id = task.id
        task_key = getattr(task, "task_key", None)
        protocol_split = getattr(task, "protocol_split", "CUSTOM")

    # 2. Orchestration & Topology State
    selected_topo = pipeline_result.get("selected_topology") or []
    completed_agents = pipeline_result.get("completed_agents") or []
    exec_status = pipeline_result.get("execution_status") or pipeline_result.get("status", "COMPLETED")

    # 3. Agent Node Traces & Physical Attempts
    node_traces = pipeline_result.get("node_traces") or []
    total_attempts = 0
    recovered_attempts = 0
    failed_attempts = 0
    has_exhausted_retries = False

    for nt in node_traces:
        attempts = nt.get("attempts_count", 1)
        total_attempts += attempts
        if nt.get("recovered", False):
            recovered_attempts += 1
        if nt.get("status") == "FAILED":
            failed_attempts += 1
            if attempts >= nt.get("max_attempts", 3):
                has_exhausted_retries = True

    # 4. Collaboration Telemetry (Phase 7.2)
    collab_traces = pipeline_result.get("collaboration_traces") or []
    total_handoffs = len(collab_traces)
    accepted_handoffs = sum(1 for c in collab_traces if c.get("status") == "ACCEPTED")
    rejected_handoffs = sum(1 for c in collab_traces if c.get("status") == "REJECTED")
    excluded_agents = sum(1 for c in collab_traces if c.get("status") == "EXCLUDED")

    validation_warnings: List[str] = []
    for c in collab_traces:
        warnings = c.get("validation_warnings") or []
        for w in warnings:
            if w not in validation_warnings:
                validation_warnings.append(w)

    # 5. Evaluation Outcomes (Phase 5)
    e_type = evaluator_type
    e_status = "SUCCESS"
    t_success = None
    t_reason = None
    r_quality = None
    c_success = None
    c_score = None
    p_comp = (exec_status == "COMPLETED")

    if eval_record is not None:
        if isinstance(eval_record, dict):
            e_type = eval_record.get("evaluator_type", evaluator_type)
            e_status = eval_record.get("status", "SUCCESS")
            t_success = eval_record.get("task_success")
            t_reason = eval_record.get("task_success_reason")
            r_quality = eval_record.get("rubric_quality_score")
            c_success = eval_record.get("constraint_success")
            c_score = eval_record.get("constraint_score")
            p_comp = eval_record.get("pipeline_completion", p_comp)
        else:
            e_type = eval_record.evaluator_type
            e_status = eval_record.status
            t_success = eval_record.task_success
            t_reason = eval_record.task_success_reason
            r_quality = eval_record.rubric_quality_score
            c_success = eval_record.constraint_success
            c_score = eval_record.constraint_score
            p_comp = eval_record.pipeline_completion if eval_record.pipeline_completion is not None else p_comp

    return ExecutionFeedback(
        run_id=run_id,
        task_id=task_id,
        task_key=task_key,
        condition_id=condition_id,
        protocol_split=protocol_split,
        run_number=run_number,
        selected_topology=selected_topo,
        completed_agents=completed_agents,
        execution_status=exec_status,
        total_wall_clock_ms=total_wall_clock_ms,
        total_tokens=total_tokens,
        prompt_tokens=reported_prompt_tokens,
        completion_tokens=reported_completion_tokens,
        token_measurement_status=workflow_token_status,
        prompt_tokens_status=workflow_p_status,
        completion_tokens_status=workflow_c_status,
        known_tokens_subtotal=known_tokens_subtotal,
        agent_node_traces=node_traces,
        collaboration_traces=collab_traces,
        total_handoffs=total_handoffs,
        accepted_handoffs_count=accepted_handoffs,
        rejected_handoffs_count=rejected_handoffs,
        excluded_agents_count=excluded_agents,
        validation_warnings=validation_warnings,
        total_attempts=total_attempts,
        recovered_attempts=recovered_attempts,
        failed_attempts=failed_attempts,
        has_exhausted_retries=has_exhausted_retries,
        evaluator_type=e_type,
        evaluator_status=e_status,
        task_success=t_success,
        task_success_reason=t_reason,
        rubric_quality_score=r_quality,
        constraint_success=c_success,
        constraint_score=c_score,
        pipeline_completion=p_comp,
    )


def validate_execution_feedback(
    db: Session,
    feedback: ExecutionFeedback,
) -> FeedbackValidationResult:
    """Validate execution feedback against the Seven Mandatory Historical Eligibility Gates.

    Strict read-only verification without modifying database state.
    """
    details: Dict[str, Any] = {
        "run_id": str(feedback.run_id),
        "task_id": str(feedback.task_id),
        "condition_id": feedback.condition_id,
        "protocol_split": feedback.protocol_split,
        "evaluator_type": feedback.evaluator_type,
        "evaluator_status": feedback.evaluator_status,
        "task_success": feedback.task_success,
        "wall_clock_ms": feedback.total_wall_clock_ms,
        "total_tokens": feedback.total_tokens,
        "rubric_quality_score": feedback.rubric_quality_score,
        "token_measurement_status": feedback.token_measurement_status,
    }

    # --------------------------------------------------------------------------
    # Gate 1: Experimental Condition (Group C Only)
    # --------------------------------------------------------------------------
    if feedback.condition_id != "GROUP_C":
        return FeedbackValidationResult(
            is_valid_for_persistence=True,
            is_eligible_for_history=False,
            failed_gate=EligibilityGate.GATE_1_CONDITION.value,
            rejection_reason=(
                f"Condition '{feedback.condition_id}' is ineligible for historical memory updates. "
                "Only 'GROUP_C' updates empirical historical store."
            ),
            validation_details=details,
        )

    # --------------------------------------------------------------------------
    # Gate 6 (Part A): Valid Foreign Key Reference (Task existence)
    # --------------------------------------------------------------------------
    task = db.query(Task).filter(Task.id == feedback.task_id).one_or_none()
    if task is None:
        return FeedbackValidationResult(
            is_valid_for_persistence=False,
            is_eligible_for_history=False,
            failed_gate=EligibilityGate.GATE_6_SOURCE_REFERENCES.value,
            rejection_reason=f"Referenced task {feedback.task_id} does not exist in database.",
            validation_details=details,
        )

    # --------------------------------------------------------------------------
    # Gate 2: Dataset Split (Calibration Only; Tasks 1-40)
    # --------------------------------------------------------------------------
    effective_split = task.protocol_split or feedback.protocol_split
    details["effective_protocol_split"] = effective_split
    if effective_split != "CALIBRATION":
        return FeedbackValidationResult(
            is_valid_for_persistence=True,
            is_eligible_for_history=False,
            failed_gate=EligibilityGate.GATE_2_SPLIT.value,
            rejection_reason=(
                f"Dataset split '{effective_split}' is ineligible for historical memory. "
                "Held-out tasks (41-60) and custom tasks must never update calibration evidence."
            ),
            validation_details=details,
        )

    # --------------------------------------------------------------------------
    # Operational Status Check: Execution Completion
    # --------------------------------------------------------------------------
    if feedback.execution_status != "COMPLETED":
        return FeedbackValidationResult(
            is_valid_for_persistence=True,
            is_eligible_for_history=False,
            failed_gate=EligibilityGate.GATE_4_EXECUTION_SUCCESS.value,
            rejection_reason=(
                f"Pipeline execution status is '{feedback.execution_status}'; "
                "only 'COMPLETED' runs are eligible for historical memory."
            ),
            validation_details=details,
        )

    # --------------------------------------------------------------------------
    # Gate 3: Evaluator Provenance (Phase 5 AUTOMATED Only)
    # --------------------------------------------------------------------------
    if feedback.evaluator_type != "AUTOMATED":
        return FeedbackValidationResult(
            is_valid_for_persistence=True,
            is_eligible_for_history=False,
            failed_gate=EligibilityGate.GATE_3_EVALUATOR_TYPE.value,
            rejection_reason=(
                f"Evaluator type '{feedback.evaluator_type}' is ineligible; "
                "only 'AUTOMATED' evaluation evidence updates empirical historical memory."
            ),
            validation_details=details,
        )

    # --------------------------------------------------------------------------
    # Gate 4: Evaluator Completion Status (status == 'SUCCESS')
    # --------------------------------------------------------------------------
    if feedback.evaluator_status != "SUCCESS":
        return FeedbackValidationResult(
            is_valid_for_persistence=True,
            is_eligible_for_history=False,
            failed_gate=EligibilityGate.GATE_4_EXECUTION_SUCCESS.value,
            rejection_reason=(
                f"Evaluator execution failed or did not reach completion (status='{feedback.evaluator_status}')."
            ),
            validation_details=details,
        )

    if feedback.task_success is None:
        return FeedbackValidationResult(
            is_valid_for_persistence=True,
            is_eligible_for_history=False,
            failed_gate=EligibilityGate.GATE_4_EXECUTION_SUCCESS.value,
            rejection_reason="Evaluation outcome is indeterminate; task_success flag is null.",
            validation_details=details,
        )

    # --------------------------------------------------------------------------
    # Gate 5: Telemetry Validation (wall_clock > 0, non-negative tokens, quality in [0, 1])
    # Metric-Specific Separation: Missing or partial tokens do NOT disqualify valid
    # latency and success evidence; incomplete token measurements are excluded from M-06.
    # --------------------------------------------------------------------------
    wall_clock = feedback.total_wall_clock_ms
    total_tokens = feedback.total_tokens
    eval_quality = feedback.rubric_quality_score

    if wall_clock <= 0 or wall_clock > TIMEOUT_CEILING_MS:
        return FeedbackValidationResult(
            is_valid_for_persistence=True,
            is_eligible_for_history=False,
            failed_gate=EligibilityGate.GATE_5_COMPLETE_TELEMETRY.value,
            rejection_reason=(
                f"Invalid latency telemetry: wall_clock_ms ({wall_clock}) must be > 0 and <= {TIMEOUT_CEILING_MS}."
            ),
            validation_details=details,
        )

    if total_tokens is not None and total_tokens < 0:
        return FeedbackValidationResult(
            is_valid_for_persistence=True,
            is_eligible_for_history=False,
            failed_gate=EligibilityGate.GATE_5_COMPLETE_TELEMETRY.value,
            rejection_reason=(
                f"Invalid token telemetry: total_tokens ({total_tokens}) cannot be negative."
            ),
            validation_details=details,
        )

    # Flag token measurement eligibility for M-06:
    # Strictly COMPLETE tokens may contribute to M-06; PARTIAL and UNMEASURED are excluded.
    is_token_complete = (
        feedback.token_measurement_status == "COMPLETE"
        and total_tokens is not None
        and total_tokens >= 0
    )
    details["is_token_eligible_for_m06"] = is_token_complete

    if eval_quality is None or not (0.0 <= eval_quality <= 1.0):
        return FeedbackValidationResult(
            is_valid_for_persistence=True,
            is_eligible_for_history=False,
            failed_gate=EligibilityGate.GATE_5_COMPLETE_TELEMETRY.value,
            rejection_reason=(
                f"Invalid quality score: rubric_quality_score ({eval_quality}) must be within [0.0, 1.0]."
            ),
            validation_details=details,
        )

    # --------------------------------------------------------------------------
    # Gate 6 (Part B): Authoritative Team Selection Topology
    # --------------------------------------------------------------------------
    # Look up authoritative decision record in DB or resolve from feedback
    run = db.query(ExperimentalRun).filter(ExperimentalRun.id == feedback.run_id).one_or_none()
    if run is not None and run.task_id != feedback.task_id:
        return FeedbackValidationResult(
            is_valid_for_persistence=False,
            is_eligible_for_history=False,
            failed_gate=EligibilityGate.GATE_6_SOURCE_REFERENCES.value,
            rejection_reason=f"Mismatched task attribution: run {run.id} belongs to task {run.task_id}, not {feedback.task_id}.",
            validation_details=details,
        )
    topology_sig: Optional[str] = None
    if run is not None:
        topology_sig = resolve_topology_signature(run, db=db)

    if not topology_sig and feedback.selected_topology:
        roles = [str(r).strip() for r in feedback.selected_topology if str(r).strip()]
        if roles:
            topology_sig = "->".join(roles)

    details["topology_signature"] = topology_sig
    if not topology_sig:
        return FeedbackValidationResult(
            is_valid_for_persistence=True,
            is_eligible_for_history=False,
            failed_gate=EligibilityGate.GATE_6_SOURCE_REFERENCES.value,
            rejection_reason="Missing or unresolvable authoritative team selection topology.",
            validation_details=details,
        )

    # --------------------------------------------------------------------------
    # Gate 7: Duplicate Prevention (Check existing source_run_ids)
    # --------------------------------------------------------------------------
    run_id_str = str(feedback.run_id)
    existing_record = (
        db.query(HistoricalPerformanceRecord)
        .filter(
            HistoricalPerformanceRecord.task_category == task.category,
            HistoricalPerformanceRecord.complexity_level == task.complexity_level,
            HistoricalPerformanceRecord.topology_signature == topology_sig,
            HistoricalPerformanceRecord.protocol_origin == "CALIBRATION",
        )
        .one_or_none()
    )

    if existing_record and run_id_str in (existing_record.source_run_ids or []):
        return FeedbackValidationResult(
            is_valid_for_persistence=True,
            is_eligible_for_history=False,
            failed_gate=EligibilityGate.GATE_7_DUPLICATE_PREVENTION.value,
            rejection_reason=(
                f"Run {feedback.run_id} has already been incorporated into historical aggregate {existing_record.id}."
            ),
            topology_signature=topology_sig,
            validation_details=details,
        )

    return FeedbackValidationResult(
        is_valid_for_persistence=True,
        is_eligible_for_history=True,
        topology_signature=topology_sig,
        validation_details=details,
    )


def integrate_execution_feedback(
    db: Session,
    feedback: ExecutionFeedback,
    enforce_repetition_barrier: bool = False,
) -> FeedbackIntegrationResult:
    """Integrate execution feedback into the empirical historical performance experience store.

    Lifecycle:
      1. Validates feedback against all Seven Mandatory Eligibility Gates.
      2. If ineligible, returns structured REJECTED outcome with explicit gate reason.
      3. If duplicate, returns idempotent ALREADY_PROCESSED outcome without duplicate counting.
      4. If enforce_repetition_barrier=True:
         - Checks completed repetition count for (task_id, condition_id).
         - If < 3 repetitions completed, returns PENDING_BARRIER without touching historical store.
         - If >= 3 completed repetitions exist, verifies all 3 have successful evaluation evidence.
         - If any repetition lacks successful evaluation evidence, returns REJECTED.
         - If all 3 pass, batch-integrates all 3 repetitions into historical memory.
      5. If enforce_repetition_barrier=False, executes single-run row-locked update.
      6. Wraps in atomic savepoint; rolls back cleanly on database or concurrency error.
    """
    try:
        val = validate_execution_feedback(db=db, feedback=feedback)

        # Gate 7 Duplicate: Idempotent return without modification
        if val.failed_gate == EligibilityGate.GATE_7_DUPLICATE_PREVENTION.value:
            logger.info("Feedback for run %s already processed; preserving idempotency.", feedback.run_id)
            return FeedbackIntegrationResult(
                run_id=feedback.run_id,
                status=FeedbackStatus.ALREADY_PROCESSED,
                is_eligible=False,
                failed_gate=val.failed_gate,
                reason=val.rejection_reason,
                topology_signature=val.topology_signature,
            )

        # Other Ineligible Gates: Return structured REJECTED
        if not val.is_eligible_for_history:
            logger.info(
                "Feedback for run %s rejected from historical memory: %s (%s)",
                feedback.run_id,
                val.rejection_reason,
                val.failed_gate,
            )
            return FeedbackIntegrationResult(
                run_id=feedback.run_id,
                status=FeedbackStatus.REJECTED,
                is_eligible=False,
                failed_gate=val.failed_gate,
                reason=val.rejection_reason,
                topology_signature=val.topology_signature,
            )

        # Gate Passed: Verify Three-Repetition Completion Barrier if requested
        if enforce_repetition_barrier:
            task = db.query(Task).filter(Task.id == feedback.task_id).one_or_none()
            if task and feedback.condition_id == "GROUP_C" and task.protocol_split == "CALIBRATION":
                completed_runs = (
                    db.query(ExperimentalRun)
                    .filter(
                        ExperimentalRun.task_id == task.id,
                        ExperimentalRun.condition_id == "GROUP_C",
                        ExperimentalRun.status == "COMPLETED",
                    )
                    .order_by(ExperimentalRun.run_number.asc())
                    .all()
                )

                # 1. Fewer than 3 completed runs: Barrier active (Pending)
                if len(completed_runs) < 3:
                    logger.info(
                        "Repetition barrier active for task %s (%d/3 completed runs). Historical update deferred.",
                        task.task_key or task.id,
                        len(completed_runs),
                    )
                    return FeedbackIntegrationResult(
                        run_id=feedback.run_id,
                        status=FeedbackStatus.PENDING_BARRIER,
                        is_eligible=False,
                        reason=(
                            f"Repetition barrier active: {len(completed_runs)} of 3 completed repetitions "
                            f"recorded for task '{task.task_key or task.id}'. "
                            "Historical evidence will update only after all 3 repetitions and required evaluation evidence are complete."
                        ),
                        topology_signature=val.topology_signature,
                    )

                # 2. More than 3 completed runs: Overflow quarantine & rejection
                if len(completed_runs) > 3:
                    logger.warning(
                        "Repetition barrier overflow for task %s: %d completed runs exist (maximum authorized is 3). Quarantined and rejected.",
                        task.task_key or task.id,
                        len(completed_runs),
                    )
                    return FeedbackIntegrationResult(
                        run_id=feedback.run_id,
                        status=FeedbackStatus.REJECTED,
                        failed_gate="REPETITION_BARRIER_OVERFLOW",
                        is_eligible=False,
                        reason=(
                            f"Repetition barrier overflow: task '{task.task_key or task.id}' has {len(completed_runs)} "
                            "completed runs, exceeding the authorized 3-repetition limit. Extra runs are quarantined and rejected from historical memory."
                        ),
                        topology_signature=val.topology_signature,
                    )

                # Exactly 3 completed runs exist:
                distinct_run_ids = {r.id for r in completed_runs}
                if len(distinct_run_ids) != 3:
                    logger.warning(
                        "Repetition barrier failed for task %s: distinct run IDs count (%d) != 3.",
                        task.task_key or task.id,
                        len(distinct_run_ids),
                    )
                    return FeedbackIntegrationResult(
                        run_id=feedback.run_id,
                        status=FeedbackStatus.REJECTED,
                        failed_gate=EligibilityGate.GATE_7_DUPLICATE_PREVENTION.value,
                        is_eligible=False,
                        reason=f"Repetition barrier failed: runs do not have 3 distinct run IDs ({len(distinct_run_ids)} distinct).",
                        topology_signature=val.topology_signature,
                    )

                # Verify all 3 runs belong to the same task and condition
                for r in completed_runs:
                    if r.task_id != task.id or r.condition_id != "GROUP_C":
                        return FeedbackIntegrationResult(
                            run_id=feedback.run_id,
                            status=FeedbackStatus.REJECTED,
                            failed_gate=EligibilityGate.GATE_1_CONDITION.value,
                            is_eligible=False,
                            reason=f"Repetition barrier failed: run {r.id} has mixed task or condition attribution.",
                            topology_signature=val.topology_signature,
                        )

                # Verify all 3 runs have valid evaluator status == SUCCESS and valid latency
                for r in completed_runs:
                    eval_res = (
                        db.query(EvaluationResult)
                        .filter(
                            EvaluationResult.run_id == r.id,
                            EvaluationResult.evaluator_type == "AUTOMATED",
                        )
                        .order_by(EvaluationResult.evaluation_sequence.desc())
                        .first()
                    )
                    if eval_res is None or eval_res.status != "SUCCESS":
                        logger.warning(
                            "Repetition barrier failed for task %s: run %s lacks successful evaluation evidence.",
                            task.task_key or task.id,
                            r.id,
                        )
                        return FeedbackIntegrationResult(
                            run_id=feedback.run_id,
                            status=FeedbackStatus.REJECTED,
                            failed_gate=EligibilityGate.GATE_4_EXECUTION_SUCCESS.value,
                            is_eligible=False,
                            reason=(
                                f"Repetition barrier failed: run {r.id} in the 3-repetition batch lacks "
                                "successful evaluation evidence (evaluator_status == 'SUCCESS')."
                            ),
                            topology_signature=val.topology_signature,
                        )

                    w = extract_run_latency(r)
                    if w is None or w <= 0:
                        return FeedbackIntegrationResult(
                            run_id=feedback.run_id,
                            status=FeedbackStatus.REJECTED,
                            failed_gate=EligibilityGate.GATE_5_COMPLETE_TELEMETRY.value,
                            is_eligible=False,
                            reason=f"Repetition barrier failed: run {r.id} has invalid latency ({w}).",
                            topology_signature=val.topology_signature,
                        )

                # Barrier is fully satisfied! Batch-integrate exactly the 3 runs
                last_hist_record = None
                for r in completed_runs:
                    sig = resolve_topology_signature(r, db=db) or val.topology_signature or "Unknown"
                    last_hist_record = apply_historical_update(
                        db=db,
                        run=r,
                        topology_signature=sig,
                    )

                logger.info(
                    "Repetition barrier satisfied for task %s! Integrated exactly 3 repetitions into historical record %s (sample_count=%d).",
                    task.task_key or task.id,
                    last_hist_record.id if last_hist_record else "N/A",
                    last_hist_record.sample_count if last_hist_record else 0,
                )
                return FeedbackIntegrationResult(
                    run_id=feedback.run_id,
                    status=FeedbackStatus.ACCEPTED,
                    is_eligible=True,
                    record_id=last_hist_record.id if last_hist_record else None,
                    sample_count=last_hist_record.sample_count if last_hist_record else None,
                    topology_signature=val.topology_signature,
                    updated_at=last_hist_record.last_updated_at if last_hist_record else None,
                )

        # Single-Run Direct Admission (Barrier not enforced)
        run = db.query(ExperimentalRun).filter(ExperimentalRun.id == feedback.run_id).one_or_none()
        if run is None:
            return FeedbackIntegrationResult(
                run_id=feedback.run_id,
                status=FeedbackStatus.REJECTED,
                is_eligible=False,
                failed_gate=EligibilityGate.GATE_6_SOURCE_REFERENCES.value,
                reason=f"Run {feedback.run_id} not found in database for historical update.",
            )

        topology_signature = val.topology_signature or "Unknown"
        hist_record = apply_historical_update(
            db=db,
            run=run,
            topology_signature=topology_signature,
        )

        logger.info(
            "Successfully integrated feedback for run %s into historical record %s (sample_count=%d)",
            feedback.run_id,
            hist_record.id,
            hist_record.sample_count,
        )
        return FeedbackIntegrationResult(
            run_id=feedback.run_id,
            status=FeedbackStatus.ACCEPTED,
            is_eligible=True,
            record_id=hist_record.id,
            sample_count=hist_record.sample_count,
            topology_signature=topology_signature,
            updated_at=hist_record.last_updated_at,
        )

    except IntegrityError as integ_exc:
        db.rollback()
        logger.warning("Concurrency or integrity collision during feedback integration for %s: %s", feedback.run_id, integ_exc)
        return FeedbackIntegrationResult(
            run_id=feedback.run_id,
            status=FeedbackStatus.ERROR,
            is_eligible=False,
            reason=f"Integrity error during feedback update: {integ_exc}",
        )
    except Exception as exc:
        db.rollback()
        logger.error("Unexpected error during feedback integration for %s: %s", feedback.run_id, exc)
        return FeedbackIntegrationResult(
            run_id=feedback.run_id,
            status=FeedbackStatus.ERROR,
            is_eligible=False,
            reason=f"Unexpected feedback integration error: {exc}",
        )


class ExecutionFeedbackIntegrator:
    """Service wrapper for execution feedback extraction, validation, and historical integration."""

    def __init__(self, db: Session):
        self.db = db

    def process_feedback(
        self,
        feedback: ExecutionFeedback,
        enforce_repetition_barrier: bool = False,
    ) -> FeedbackIntegrationResult:
        """Process pre-collected execution feedback."""
        return integrate_execution_feedback(
            db=self.db,
            feedback=feedback,
            enforce_repetition_barrier=enforce_repetition_barrier,
        )

    def process_run_feedback(
        self,
        run_id: UUID,
        evaluator_type: str = "AUTOMATED",
        enforce_repetition_barrier: bool = False,
    ) -> FeedbackIntegrationResult:
        """Extract and process feedback directly from an existing persisted ExperimentalRun."""
        run = self.db.query(ExperimentalRun).filter(ExperimentalRun.id == run_id).one_or_none()
        if not run:
            return FeedbackIntegrationResult(
                run_id=run_id,
                status=FeedbackStatus.REJECTED,
                is_eligible=False,
                failed_gate=EligibilityGate.GATE_6_SOURCE_REFERENCES.value,
                reason=f"ExperimentalRun {run_id} not found.",
            )

        task = self.db.query(Task).filter(Task.id == run.task_id).one_or_none()
        if not task:
            return FeedbackIntegrationResult(
                run_id=run_id,
                status=FeedbackStatus.REJECTED,
                is_eligible=False,
                failed_gate=EligibilityGate.GATE_6_SOURCE_REFERENCES.value,
                reason=f"Task {run.task_id} not found for run {run_id}.",
            )

        eval_res = (
            self.db.query(EvaluationResult)
            .filter(
                EvaluationResult.run_id == run_id,
                EvaluationResult.evaluator_type == evaluator_type,
            )
            .order_by(EvaluationResult.evaluation_sequence.desc())
            .first()
        )

        wall_clock = extract_run_latency(run)
        if wall_clock is None:
            wall_clock = 0
        total_tokens = extract_run_tokens(run, db=self.db)

        # Derive pipeline result approximation from records
        pipeline_result = {
            "selected_topology": run.decision.selected_topology if run.decision else [],
            "completed_agents": [a.agent_name for a in run.agent_executions] if run.agent_executions else [],
            "execution_status": run.status,
            "status": run.status,
            "final_output": run.final_output,
            "node_traces": [
                {
                    "agent_name": a.agent_name,
                    "execution_order": a.execution_order,
                    "prompt_tokens": a.prompt_tokens,
                    "completion_tokens": a.completion_tokens,
                    "latency_ms": a.latency_ms,
                    "status": a.status,
                }
                for a in (run.agent_executions or [])
            ],
            "collaboration_traces": (eval_res.telemetry_snapshot or {}).get("collaboration_traces", []) if eval_res else [],
        }

        feedback = collect_execution_feedback(
            task=task,
            run=run,
            pipeline_result=pipeline_result,
            eval_record=eval_res,
            total_wall_clock_ms=wall_clock,
            total_tokens=total_tokens,
            evaluator_type=evaluator_type,
        )

        return integrate_execution_feedback(
            db=self.db,
            feedback=feedback,
            enforce_repetition_barrier=enforce_repetition_barrier,
        )

    def process_task_feedback_batch(
        self,
        task_id: UUID,
        condition_id: str = "GROUP_C",
        evaluator_type: str = "AUTOMATED",
    ) -> FeedbackIntegrationResult:
        """Batch-process feedback across all completed repetitions for a task."""
        completed_runs = (
            self.db.query(ExperimentalRun)
            .filter(
                ExperimentalRun.task_id == task_id,
                ExperimentalRun.condition_id == condition_id,
                ExperimentalRun.status == "COMPLETED",
            )
            .order_by(ExperimentalRun.run_number.asc())
            .all()
        )
        if not completed_runs:
            return FeedbackIntegrationResult(
                run_id=task_id,
                status=FeedbackStatus.REJECTED,
                is_eligible=False,
                reason=f"No completed runs found for task {task_id}.",
            )
        latest_run = completed_runs[-1]
        return self.process_run_feedback(
            run_id=latest_run.id,
            evaluator_type=evaluator_type,
            enforce_repetition_barrier=True,
        )
