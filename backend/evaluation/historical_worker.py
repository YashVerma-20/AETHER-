"""AETHER Historical Performance Store Worker & Update Service.

Processes experimental evaluation evidence to update the empirical experience store
(historical_performance_records) for Group C adaptive team selection under strict
Protocol 1 calibration controls.

Enforces the Seven Mandatory Eligibility Gates (Documents 13, 15, 21, and Task 5.4.4 Audit):
  Gate 1: Experimental Condition == 'GROUP_C'
  Gate 2: Dataset Split == 'CALIBRATION'
  Gate 3: Evaluator Type == 'AUTOMATED' (from immutable evaluation_results; no legacy fallback)
  Gate 4: Evaluator Completion Status (status='SUCCESS', task_success in {True, False}; no survivorship bias)
  Gate 5: Complete Telemetry (wall_clock_ms > 0, total_tokens >= 0, quality in [0.0, 1.0])
  Gate 6: Authoritative Source References (valid Task and authoritative TeamSelectionDecision topology)
  Gate 7: Duplicate Prevention (run_id not in source_run_ids)
"""

import argparse
import logging
import math
import sys
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple, Union
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.config import get_settings
from backend.evaluation.metrics import calculate_token_consumption
from backend.evaluation.persistence import get_latest_evaluation_result
from backend.models import (
    AgentExecutionRecord,
    EvaluationResult,
    ExperimentalRun,
    HistoricalPerformanceRecord,
    Task,
    TeamSelectionDecision,
)

logger = logging.getLogger(__name__)

TIMEOUT_CEILING_MS = 180_000


class HistoricalUpdateStatus(str, Enum):
    """Outcome status for historical experience update attempts."""

    ACCEPTED = "ACCEPTED"
    REJECTED = "REJECTED"
    ALREADY_PROCESSED = "ALREADY_PROCESSED"
    ERROR = "ERROR"


class EligibilityGate(str, Enum):
    """Identifiers for the Seven Mandatory Eligibility Gates."""

    GATE_1_CONDITION = "GATE_1_CONDITION"
    GATE_2_SPLIT = "GATE_2_SPLIT"
    GATE_3_EVALUATOR_TYPE = "GATE_3_EVALUATOR_TYPE"
    GATE_4_EXECUTION_SUCCESS = "GATE_4_EXECUTION_SUCCESS"
    GATE_5_COMPLETE_TELEMETRY = "GATE_5_COMPLETE_TELEMETRY"
    GATE_6_SOURCE_REFERENCES = "GATE_6_SOURCE_REFERENCES"
    GATE_7_DUPLICATE_PREVENTION = "GATE_7_DUPLICATE_PREVENTION"


@dataclass
class EligibilityEvaluation:
    """Detailed evaluation outcome across all seven gates."""

    is_eligible: bool
    failed_gate: Optional[EligibilityGate] = None
    reason: Optional[str] = None
    topology_signature: Optional[str] = None
    gate_details: Dict[str, Any] = field(default_factory=dict)


@dataclass
class HistoricalUpdateResult:
    """Outcome record for an individual source run update attempt."""

    run_id: UUID
    status: HistoricalUpdateStatus
    record_id: Optional[UUID] = None
    failed_gate: Optional[EligibilityGate] = None
    reason: Optional[str] = None
    sample_count: Optional[int] = None
    updated_at: Optional[datetime] = None


@dataclass
class HistoricalBatchSummary:
    """Aggregated outcome summary for a batch of historical updates."""

    total_evaluated: int = 0
    accepted_count: int = 0
    rejected_count: int = 0
    already_processed_count: int = 0
    error_count: int = 0
    rejection_breakdown: Dict[str, int] = field(default_factory=dict)
    results: List[HistoricalUpdateResult] = field(default_factory=list)


def resolve_topology_signature(
    run: ExperimentalRun,
    db: Optional[Session] = None,
) -> Optional[str]:
    """Derive canonical topology signature strictly from authoritative TeamSelectionDecision.

    Per Decision 2, heuristic reconstruction from agent_executions is prohibited.
    """
    decision = run.decision
    if decision is None and db is not None:
        decision = (
            db.query(TeamSelectionDecision)
            .filter(TeamSelectionDecision.run_id == run.id)
            .one_or_none()
        )

    if decision and decision.selected_topology:
        topology = decision.selected_topology
        if isinstance(topology, list):
            roles = [str(r).strip() for r in topology if str(r).strip()]
            if roles:
                return "->".join(roles)
        elif isinstance(topology, str) and topology.strip():
            return topology.strip()

    return None


def extract_run_latency(run: ExperimentalRun) -> Optional[int]:
    """Extract wall-clock latency strictly from ExperimentalRun timestamps per Document 13/15.

    Formula:
        wall_clock_ms = int(round((completed_at - started_at).total_seconds() * 1000))

    Requirements:
        - Validates that both started_at and completed_at exist.
        - Rejects non-positive or invalid durations (must be > 0).
        - Capped at TIMEOUT_CEILING_MS (180,000 ms).
        - Zero dependency on Phase 3 performance_measurements.
        - Harmonized with aggregator.extract_run_latency_agg.
    """
    if run.started_at is None or run.completed_at is None:
        return None

    diff_seconds = (run.completed_at - run.started_at).total_seconds()
    if diff_seconds <= 0:
        return None

    duration_ms = int(round(diff_seconds * 1000))
    if duration_ms <= 0:
        return None

    return min(duration_ms, TIMEOUT_CEILING_MS)


def extract_run_tokens(
    run: ExperimentalRun,
    db: Optional[Session] = None,
) -> Optional[int]:
    """Extract cumulative token consumption strictly from AgentExecutionRecord per Document 13/15.

    Formula:
        total_tokens = sum_{j=1}^K (prompt_tokens_j + completion_tokens_j)

    Uses pure calculate_token_consumption() from backend.evaluation.metrics.
    Includes all agent invocations, retries, and loops.
    Rejects incomplete or partial telemetry per Document 15 §5.1.
    Zero dependency on Phase 3 performance_measurements.
    """
    executions = run.agent_executions
    if (executions is None or len(executions) == 0) and db is not None:
        executions = (
            db.query(AgentExecutionRecord)
            .filter(AgentExecutionRecord.run_id == run.id)
            .order_by(AgentExecutionRecord.execution_order.asc())
            .all()
        )

    if not executions:
        return None

    try:
        total_tokens, _, _, incomplete = calculate_token_consumption(executions)
    except ValueError:
        # Negative token count rejected
        return None

    if incomplete or total_tokens is None or total_tokens < 0:
        return None

    return int(total_tokens)


def evaluate_run_eligibility(
    db: Session,
    run: ExperimentalRun,
    evaluator_type: str = "AUTOMATED",
) -> EligibilityEvaluation:
    """Evaluate an experimental run against the Seven Mandatory Eligibility Gates.

    Strict read-only validation without altering database state.
    """
    details: Dict[str, Any] = {}

    # --------------------------------------------------------------------------
    # Gate 1: Experimental Condition (Group C Only)
    # --------------------------------------------------------------------------
    details["condition_id"] = run.condition_id
    if run.condition_id != "GROUP_C":
        return EligibilityEvaluation(
            is_eligible=False,
            failed_gate=EligibilityGate.GATE_1_CONDITION,
            reason=f"Condition '{run.condition_id}' is ineligible; only 'GROUP_C' updates historical memory.",
            gate_details=details,
        )

    # --------------------------------------------------------------------------
    # Gate 6 (Part A): Valid Foreign Key References (Task existence)
    # --------------------------------------------------------------------------
    task = run.task
    if task is None:
        task = db.query(Task).filter(Task.id == run.task_id).one_or_none()
    if task is None:
        return EligibilityEvaluation(
            is_eligible=False,
            failed_gate=EligibilityGate.GATE_6_SOURCE_REFERENCES,
            reason=f"Referenced task {run.task_id} does not exist.",
            gate_details=details,
        )

    # --------------------------------------------------------------------------
    # Gate 2: Dataset Split (Calibration Only)
    # --------------------------------------------------------------------------
    details["protocol_split"] = task.protocol_split
    if task.protocol_split != "CALIBRATION":
        return EligibilityEvaluation(
            is_eligible=False,
            failed_gate=EligibilityGate.GATE_2_SPLIT,
            reason=f"Dataset split '{task.protocol_split}' is ineligible; held-out data must never leak into historical memory.",
            gate_details=details,
        )

    # --------------------------------------------------------------------------
    # Operational Status Check
    # --------------------------------------------------------------------------
    details["run_status"] = run.status
    if run.status != "COMPLETED":
        return EligibilityEvaluation(
            is_eligible=False,
            failed_gate=EligibilityGate.GATE_4_EXECUTION_SUCCESS,
            reason=f"Run status is '{run.status}'; only 'COMPLETED' runs are eligible.",
            gate_details=details,
        )

    # --------------------------------------------------------------------------
    # Gate 3: Evaluator Provenance (Phase 5 evaluation_results Only; No Legacy Fallback)
    # --------------------------------------------------------------------------
    details["evaluator_type"] = evaluator_type
    if evaluator_type != "AUTOMATED":
        return EligibilityEvaluation(
            is_eligible=False,
            failed_gate=EligibilityGate.GATE_3_EVALUATOR_TYPE,
            reason=f"Evaluator type '{evaluator_type}' is ineligible; only 'AUTOMATED' records update empirical memory.",
            gate_details=details,
        )

    eval_result = (
        db.query(EvaluationResult)
        .filter(
            EvaluationResult.run_id == run.id,
            EvaluationResult.evaluator_type == evaluator_type,
        )
        .order_by(EvaluationResult.evaluation_sequence.desc())
        .first()
    )
    if eval_result is None:
        # Decision 3: Strictly reject if missing authoritative evaluation_results record
        return EligibilityEvaluation(
            is_eligible=False,
            failed_gate=EligibilityGate.GATE_3_EVALUATOR_TYPE,
            reason="Missing authoritative Phase 5 AUTOMATED evaluation result.",
            gate_details=details,
        )

    # --------------------------------------------------------------------------
    # Gate 4: Evaluator Completion Status (Option A: Evaluator Status Only)
    # --------------------------------------------------------------------------
    details["eval_status"] = eval_result.status
    details["task_success"] = eval_result.task_success

    if eval_result.status != "SUCCESS":
        return EligibilityEvaluation(
            is_eligible=False,
            failed_gate=EligibilityGate.GATE_4_EXECUTION_SUCCESS,
            reason=f"Evaluator execution failed or did not reach completion (status='{eval_result.status}').",
            gate_details=details,
        )

    if eval_result.task_success is None:
        return EligibilityEvaluation(
            is_eligible=False,
            failed_gate=EligibilityGate.GATE_4_EXECUTION_SUCCESS,
            reason="Evaluation outcome is indeterminate; task_success flag is null.",
            gate_details=details,
        )

    # --------------------------------------------------------------------------
    # Gate 5: Complete Telemetry
    # --------------------------------------------------------------------------
    wall_clock = extract_run_latency(run)
    total_tokens = extract_run_tokens(run, db=db)
    eval_quality = eval_result.rubric_quality_score

    details["wall_clock_ms"] = wall_clock
    details["total_tokens"] = total_tokens
    details["rubric_quality_score"] = eval_quality

    if wall_clock is None or wall_clock <= 0:
        return EligibilityEvaluation(
            is_eligible=False,
            failed_gate=EligibilityGate.GATE_5_COMPLETE_TELEMETRY,
            reason=f"Incomplete telemetry: wall_clock_ms ({wall_clock}) is missing or non-positive.",
            gate_details=details,
        )

    if total_tokens is not None and total_tokens < 0:
        return EligibilityEvaluation(
            is_eligible=False,
            failed_gate=EligibilityGate.GATE_5_COMPLETE_TELEMETRY,
            reason=f"Invalid telemetry: total_tokens ({total_tokens}) cannot be negative.",
            gate_details=details,
        )

    if eval_quality is None or not (0.0 <= eval_quality <= 1.0):
        return EligibilityEvaluation(
            is_eligible=False,
            failed_gate=EligibilityGate.GATE_5_COMPLETE_TELEMETRY,
            reason=f"Incomplete telemetry: rubric_quality_score ({eval_quality}) is missing or out of [0.0, 1.0] range.",
            gate_details=details,
        )

    # --------------------------------------------------------------------------
    # Gate 6 (Part B): Authoritative Team Selection Topology (Decision 2)
    # --------------------------------------------------------------------------
    topology_sig = resolve_topology_signature(run, db=db)
    details["topology_signature"] = topology_sig
    if not topology_sig:
        return EligibilityEvaluation(
            is_eligible=False,
            failed_gate=EligibilityGate.GATE_6_SOURCE_REFERENCES,
            reason="Missing or invalid authoritative TeamSelectionDecision record for Group C run.",
            gate_details=details,
        )

    # --------------------------------------------------------------------------
    # Gate 7: Duplicate Prevention (Check existing source_run_ids)
    # --------------------------------------------------------------------------
    run_id_str = str(run.id)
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
        return EligibilityEvaluation(
            is_eligible=False,
            failed_gate=EligibilityGate.GATE_7_DUPLICATE_PREVENTION,
            reason=f"Run {run.id} has already been incorporated into historical aggregate {existing_record.id}.",
            topology_signature=topology_sig,
            gate_details=details,
        )

    return EligibilityEvaluation(
        is_eligible=True,
        topology_signature=topology_sig,
        gate_details=details,
    )


def calculate_sample_std(values: List[float], mean: float) -> Optional[float]:
    """Calculate sample standard deviation with Bessel's correction (n - 1)."""
    if len(values) < 2:
        return 0.0 if len(values) == 1 else None
    variance = sum((x - mean) ** 2 for x in values) / (len(values) - 1)
    return round(math.sqrt(variance), 4)


def apply_historical_update(
    db: Session,
    run: ExperimentalRun,
    topology_signature: str,
    max_retries: int = 5,
) -> HistoricalPerformanceRecord:
    """Apply historical performance update under row lock with atomic upsert retry handling.

    Handles concurrent first-record creation using savepoint-isolated retry loop.
    Re-queries all contributing runs to maintain exact unweighted sample means,
    Bessel-corrected sample standard deviations, and authentic success rates.
    """
    task = run.task or db.query(Task).filter(Task.id == run.task_id).one()
    run_id_str = str(run.id)

    for attempt in range(max_retries):
        try:
            with db.begin_nested():
                # 1. Query for existing record with row lock
                record = (
                    db.query(HistoricalPerformanceRecord)
                    .filter(
                        HistoricalPerformanceRecord.task_category == task.category,
                        HistoricalPerformanceRecord.complexity_level == task.complexity_level,
                        HistoricalPerformanceRecord.topology_signature == topology_signature,
                        HistoricalPerformanceRecord.protocol_origin == "CALIBRATION",
                    )
                    .with_for_update()
                    .one_or_none()
                )

                now = datetime.now(timezone.utc)
                if record is None:
                    # Attempt to create the initial record
                    record = HistoricalPerformanceRecord(
                        id=uuid.uuid4(),
                        task_category=task.category,
                        complexity_level=task.complexity_level,
                        topology_signature=topology_signature,
                        protocol_origin="CALIBRATION",
                        source_run_ids=[],
                        sample_count=0,
                        created_at=now,
                        last_updated_at=now,
                    )
                    db.add(record)
                    db.flush()

                # Double-check Gate 7 under row lock
                current_source_ids = list(record.source_run_ids or [])
                if run_id_str in current_source_ids:
                    return record

                current_source_ids.append(run_id_str)
                record.source_run_ids = current_source_ids

                # 2. Gather measurements across all contributing runs
                source_uuids = [UUID(s) for s in current_source_ids]
                contributing_runs = (
                    db.query(ExperimentalRun)
                    .filter(ExperimentalRun.id.in_(source_uuids))
                    .all()
                )

                qualities: List[float] = []
                latencies: List[float] = []
                tokens: List[float] = []
                success_flags: List[float] = []

                for r in contributing_runs:
                    eval_res = get_latest_evaluation_result(db, r.id, evaluator_type="AUTOMATED")
                    if eval_res:
                        if eval_res.rubric_quality_score is not None:
                            qualities.append(float(eval_res.rubric_quality_score))
                        if eval_res.task_success is not None:
                            success_flags.append(100.0 if eval_res.task_success else 0.0)

                    w = extract_run_latency(r)
                    if w is not None:
                        latencies.append(float(w))

                    tok = extract_run_tokens(r, db=db)
                    if tok is not None:
                        tokens.append(float(tok))

                # 3. Compute arithmetic statistics
                record.sample_count = len(current_source_ids)

                if qualities:
                    mean_q = sum(qualities) / len(qualities)
                    record.mean_quality_score = round(mean_q, 4)
                    record.std_quality_score = calculate_sample_std(qualities, mean_q)
                else:
                    record.mean_quality_score = None
                    record.std_quality_score = None

                if latencies:
                    mean_t = sum(latencies) / len(latencies)
                    record.mean_wall_clock_ms = round(mean_t, 4)
                    record.std_wall_clock_ms = calculate_sample_std(latencies, mean_t)
                else:
                    record.mean_wall_clock_ms = None
                    record.std_wall_clock_ms = None

                if tokens:
                    mean_c = sum(tokens) / len(tokens)
                    record.mean_tokens = round(mean_c, 4)
                else:
                    record.mean_tokens = None

                # Observed success rate: (successful runs / all admitted runs) * 100%
                if success_flags:
                    record.success_rate = round(sum(success_flags) / len(success_flags), 4)
                else:
                    record.success_rate = None

                record.last_updated_at = now
                db.flush()
                return record

        except IntegrityError:
            # Concurrent worker created the initial partition record simultaneously
            logger.info(
                "Concurrent partition insertion conflict on %s/%s/%s (attempt %d/%d). Retrying under lock...",
                task.category,
                task.complexity_level,
                topology_signature,
                attempt + 1,
                max_retries,
            )
            if attempt == max_retries - 1:
                raise
            continue

    raise RuntimeError(f"Exceeded max retries ({max_retries}) updating historical partition {topology_signature}")


def process_run_for_historical_store(
    db: Session,
    run_id: Union[UUID, str],
    evaluator_type: str = "AUTOMATED",
) -> HistoricalUpdateResult:
    """Evaluate and transaction-safely apply historical experience update for a single run.

    Uses external try/except wrapping db.begin_nested() to guarantee clean savepoint rollback
    and prevent transaction corruption upon database exceptions.
    """
    run_uuid = UUID(str(run_id)) if not isinstance(run_id, UUID) else run_id

    try:
        with db.begin_nested():
            run = (
                db.query(ExperimentalRun)
                .filter(ExperimentalRun.id == run_uuid)
                .with_for_update()
                .one_or_none()
            )
            if run is None:
                return HistoricalUpdateResult(
                    run_id=run_uuid,
                    status=HistoricalUpdateStatus.REJECTED,
                    failed_gate=EligibilityGate.GATE_6_SOURCE_REFERENCES,
                    reason=f"ExperimentalRun {run_uuid} does not exist.",
                )

            # Evaluate the Seven Mandatory Eligibility Gates
            eval_outcome = evaluate_run_eligibility(db, run, evaluator_type=evaluator_type)

            if not eval_outcome.is_eligible:
                if eval_outcome.failed_gate == EligibilityGate.GATE_7_DUPLICATE_PREVENTION:
                    return HistoricalUpdateResult(
                        run_id=run_uuid,
                        status=HistoricalUpdateStatus.ALREADY_PROCESSED,
                        failed_gate=eval_outcome.failed_gate,
                        reason=eval_outcome.reason,
                    )

                logger.info("Run %s rejected from historical store: %s", run_uuid, eval_outcome.reason)
                return HistoricalUpdateResult(
                    run_id=run_uuid,
                    status=HistoricalUpdateStatus.REJECTED,
                    failed_gate=eval_outcome.failed_gate,
                    reason=eval_outcome.reason,
                )

            record = apply_historical_update(
                db=db,
                run=run,
                topology_signature=eval_outcome.topology_signature,  # type: ignore[arg-type]
            )
            return HistoricalUpdateResult(
                run_id=run_uuid,
                status=HistoricalUpdateStatus.ACCEPTED,
                record_id=record.id,
                sample_count=record.sample_count,
                updated_at=record.last_updated_at,
            )
    except Exception as exc:
        logger.error("Failed to apply historical update for run %s: %s", run_uuid, exc)
        return HistoricalUpdateResult(
            run_id=run_uuid,
            status=HistoricalUpdateStatus.ERROR,
            reason=str(exc),
        )


def process_historical_updates(
    db: Session,
    batch_id: Optional[Union[UUID, str]] = None,
    run_ids: Optional[List[Union[UUID, str]]] = None,
    evaluator_type: str = "AUTOMATED",
) -> HistoricalBatchSummary:
    """Batch execution entry point for the historical performance update service."""
    summary = HistoricalBatchSummary()

    # Determine candidate runs
    if run_ids is not None:
        target_ids = [UUID(str(r)) if not isinstance(r, UUID) else r for r in run_ids]
    elif batch_id is not None:
        batch_uuid = UUID(str(batch_id)) if not isinstance(batch_id, UUID) else batch_id
        target_ids = [
            row[0]
            for row in db.query(ExperimentalRun.id)
            .filter(
                ExperimentalRun.batch_id == batch_uuid,
                ExperimentalRun.condition_id == "GROUP_C",
            )
            .all()
        ]
    else:
        # Default: all Group C runs
        target_ids = [
            row[0]
            for row in db.query(ExperimentalRun.id)
            .filter(ExperimentalRun.condition_id == "GROUP_C")
            .all()
        ]

    summary.total_evaluated = len(target_ids)

    for run_uuid in target_ids:
        result = process_run_for_historical_store(db, run_uuid, evaluator_type=evaluator_type)
        summary.results.append(result)

        if result.status == HistoricalUpdateStatus.ACCEPTED:
            summary.accepted_count += 1
        elif result.status == HistoricalUpdateStatus.ALREADY_PROCESSED:
            summary.already_processed_count += 1
        elif result.status == HistoricalUpdateStatus.REJECTED:
            summary.rejected_count += 1
            gate_name = result.failed_gate.value if result.failed_gate else "UNKNOWN"
            summary.rejection_breakdown[gate_name] = summary.rejection_breakdown.get(gate_name, 0) + 1
        elif result.status == HistoricalUpdateStatus.ERROR:
            summary.error_count += 1

    return summary


def main() -> int:
    """CLI Entry point for the historical performance worker."""
    parser = argparse.ArgumentParser(
        description="AETHER Historical Performance Store Worker (Group C Calibration Only)"
    )
    parser.add_argument("--batch-id", type=str, help="UUID of experiment batch to process")
    parser.add_argument("--run-id", type=str, action="append", help="Specific run UUID(s) to process")
    parser.add_argument(
        "--evaluator-type",
        type=str,
        default="AUTOMATED",
        help="Evaluator type partition (default: AUTOMATED)",
    )

    args = parser.parse_args()

    settings = get_settings()
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    engine = create_engine(settings.DATABASE_URL)
    session_factory = sessionmaker(bind=engine)
    session = session_factory()

    try:
        print("=" * 60)
        print("AETHER Historical Performance Worker")
        print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}")
        print("=" * 60)

        run_ids = [UUID(r) for r in args.run_id] if args.run_id else None
        batch_id = UUID(args.batch_id) if args.batch_id else None

        summary = process_historical_updates(
            db=session,
            batch_id=batch_id,
            run_ids=run_ids,
            evaluator_type=args.evaluator_type,
        )

        session.commit()

        print(f"Total Evaluated:        {summary.total_evaluated}")
        print(f"Accepted:               {summary.accepted_count}")
        print(f"Already Processed:      {summary.already_processed_count}")
        print(f"Rejected:               {summary.rejected_count}")
        print(f"Errors:                 {summary.error_count}")
        if summary.rejection_breakdown:
            print("Rejection Breakdown:")
            for gate, count in sorted(summary.rejection_breakdown.items()):
                print(f"  - {gate}: {count}")

        print("=" * 60)
        return 0
    except Exception as exc:
        session.rollback()
        print(f"[FATAL ERROR] Historical worker execution failed: {exc}", file=sys.stderr)
        return 1
    finally:
        session.close()
        engine.dispose()


if __name__ == "__main__":
    sys.exit(main())
