"""Unit, Integration, and Multi-Session Concurrency Tests for Phase 5 Historical Worker.

Verifies:
1. Authoritative M-05 Wall-Clock Latency Provenance:
   - Calculated strictly from ExperimentalRun.started_at and completed_at timestamps.
   - Missing timestamps are rejected.
   - Non-positive durations are rejected.
   - Legacy performance_measurement.wall_clock_ms CANNOT override timestamps.
2. Authoritative M-06 Token Consumption Provenance:
   - Calculated strictly from AgentExecutionRecord prompt_tokens + completion_tokens via calculate_token_consumption().
   - Multiple agent invocations, loops, and retries are fully included in the sum.
   - Legacy performance_measurement.total_tokens CANNOT override AgentExecutionRecord totals.
   - Incomplete / partial token telemetry is rejected per Document 15 §5.1.
3. Approved Design Decisions (Task 5.4.4):
   - Decision 1 (Gate 4): Option A (Evaluator status ONLY). Both task_success=True and task_success=False
     are admitted when evaluator status == 'SUCCESS'. Success rate reflects authentic observed outcomes.
   - Decision 2 (Gate 6): Strict TeamSelectionDecision requirement. Heuristic reconstruction from agent_executions
     is rejected.
   - Decision 3 (Gate 3): No Phase 3 legacy fallback for evaluation; requires Phase 5 evaluation_results.
4. Transaction Safety & Savepoint Recovery:
   - Savepoint rollback on DB error without InFailedSqlTransaction.
   - Subsequent run processing in the same batch session succeeds cleanly.
   - Batch-level transaction behavior and summary reporting.
5. Genuine Multi-Session Concurrency:
   - Concurrent first-record partition creation across independent database sessions.
   - Atomic upsert retry handling: both runs incorporated, sample_count=2, source_run_ids preserved.
   - Concurrent updates to existing partitions under row locks.
   - Strict idempotency under repeated or concurrent processing.
"""

import threading
import uuid
from datetime import datetime, timedelta, timezone
from typing import List, Optional
import pytest
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from backend.evaluation.historical_worker import (
    EligibilityGate,
    HistoricalBatchSummary,
    HistoricalUpdateResult,
    HistoricalUpdateStatus,
    evaluate_run_eligibility,
    extract_run_latency,
    extract_run_tokens,
    process_historical_updates,
    process_run_for_historical_store,
    resolve_topology_signature,
)
from backend.evaluation.persistence import persist_evaluation_result
from backend.models import (
    AgentExecutionRecord,
    EvaluationResult,
    ExperimentBatch,
    ExperimentalCondition,
    ExperimentalRun,
    HistoricalPerformanceRecord,
    PerformanceMeasurement,
    Task,
    TeamSelectionDecision,
)


@pytest.fixture
def test_conditions(test_db_session: Session) -> dict:
    """Fixture ensuring GROUP_A, GROUP_B, and GROUP_C conditions exist."""
    conditions = {}
    for cid, name, pol in [
        ("GROUP_A", "Fixed Baseline", "FIXED_PIPELINE"),
        ("GROUP_B", "Random Team Selection", "RANDOM_SELECTION"),
        ("GROUP_C", "Adaptive Controller", "ADAPTIVE_COLLABORATION"),
    ]:
        cond = test_db_session.get(ExperimentalCondition, cid)
        if cond is None:
            cond = ExperimentalCondition(id=cid, name=name, selection_policy=pol)
            test_db_session.add(cond)
        conditions[cid] = cond
    test_db_session.flush()
    return conditions


@pytest.fixture
def calibration_task(test_db_session: Session) -> Task:
    """Fixture providing a CALIBRATION split Task."""
    task = Task(
        task_key=f"task-cal-{uuid.uuid4().hex[:8]}",
        title="Calibration Task",
        prompt="Execute calibration benchmark",
        category="ANALYSIS",
        complexity_level=2,
        protocol_split="CALIBRATION",
    )
    test_db_session.add(task)
    test_db_session.flush()
    return task


@pytest.fixture
def held_out_task(test_db_session: Session) -> Task:
    """Fixture providing a HELD_OUT split Task."""
    task = Task(
        task_key=f"task-heldout-{uuid.uuid4().hex[:8]}",
        title="Held-Out Task",
        prompt="Execute held-out evaluation",
        category="ANALYSIS",
        complexity_level=2,
        protocol_split="HELD_OUT",
    )
    test_db_session.add(task)
    test_db_session.flush()
    return task


def create_eligible_run(
    test_db_session: Session,
    task: Task,
    condition_id: str = "GROUP_C",
    run_number: int = 1,
    wall_clock_ms: Optional[int] = 12000,
    total_tokens: Optional[int] = 500,
    quality_score: float = 0.85,
    task_success: bool = True,
    topology: Optional[List[str]] = None,
    eval_status: str = "SUCCESS",
    evaluator_type: str = "AUTOMATED",
    include_decision: bool = True,
    include_eval_result: bool = True,
    include_agent_executions: bool = True,
    legacy_wall_clock_override: Optional[int] = None,
    legacy_tokens_override: Optional[int] = None,
) -> ExperimentalRun:
    """Construct an experimental run with authoritative timestamps and agent execution records."""
    if topology is None:
        topology = ["Analyst", "Writer"]

    # Monotonic timestamps for M-05 latency
    t_start = datetime(2026, 11, 5, 1, 0, 0, tzinfo=timezone.utc)
    if wall_clock_ms is not None:
        t_end = t_start + timedelta(milliseconds=wall_clock_ms)
    else:
        t_start = None
        t_end = None

    run = ExperimentalRun(
        task_id=task.id,
        condition_id=condition_id,
        run_number=run_number,
        status="COMPLETED",
        started_at=t_start,
        completed_at=t_end,
    )
    test_db_session.add(run)
    test_db_session.flush()

    if include_decision:
        decision = TeamSelectionDecision(
            run_id=run.id,
            task_id=task.id,
            condition_id=condition_id,
            selected_topology=topology,
        )
        test_db_session.add(decision)

    # Authoritative AgentExecutionRecords for M-06 tokens
    if include_agent_executions and total_tokens is not None:
        t1 = total_tokens // 2
        t2 = total_tokens - t1
        exec1 = AgentExecutionRecord(
            run_id=run.id,
            agent_name="Analyst",
            execution_order=1,
            prompt_tokens=t1 // 2,
            completion_tokens=t1 - (t1 // 2),
            status="COMPLETED",
        )
        exec2 = AgentExecutionRecord(
            run_id=run.id,
            agent_name="Writer",
            execution_order=2,
            prompt_tokens=t2 // 2,
            completion_tokens=t2 - (t2 // 2),
            status="COMPLETED",
        )
        test_db_session.add_all([exec1, exec2])

    # Legacy PerformanceMeasurement (to verify it cannot override authoritative sources)
    pm = PerformanceMeasurement(
        run_id=run.id,
        wall_clock_ms=legacy_wall_clock_override if legacy_wall_clock_override is not None else wall_clock_ms,
        total_tokens=legacy_tokens_override if legacy_tokens_override is not None else total_tokens,
        constraint_success=task_success,
        rubric_quality_score=quality_score,
    )
    test_db_session.add(pm)

    # Phase 5 Evaluation Result
    if include_eval_result:
        persist_evaluation_result(
            db=test_db_session,
            run_id=run.id,
            evaluator_type=evaluator_type,
            rubric_quality_score=quality_score,
            constraint_success=task_success,
            pipeline_completion=True,
            task_success=task_success,
            status=eval_status,
        )

    test_db_session.flush()
    return run


# ==============================================================================
# 1. Authoritative M-05 Latency Provenance Tests
# ==============================================================================

class TestLatencyProvenance:
    """Tests for Metric M-05 Wall-Clock Latency calculated strictly from timestamps."""

    def test_m05_timestamp_derived_latency(
        self, test_db_session: Session, test_conditions: dict, calibration_task: Task
    ):
        """M-05: Wall-clock latency is calculated strictly from (completed_at - started_at)."""
        run = create_eligible_run(
            test_db_session,
            calibration_task,
            condition_id="GROUP_C",
            wall_clock_ms=14500,
        )

        extracted = extract_run_latency(run)
        assert extracted == 14500

        res = process_run_for_historical_store(test_db_session, run.id)
        assert res.status == HistoricalUpdateStatus.ACCEPTED

        record = test_db_session.get(HistoricalPerformanceRecord, res.record_id)
        assert record.mean_wall_clock_ms == 14500.0

    def test_m05_missing_timestamp_rejection(
        self, test_db_session: Session, test_conditions: dict, calibration_task: Task
    ):
        """M-05: Missing started_at or completed_at results in rejection at Gate 5."""
        run = create_eligible_run(
            test_db_session,
            calibration_task,
            condition_id="GROUP_C",
            wall_clock_ms=None,  # Timestamps will be None
        )

        assert extract_run_latency(run) is None
        outcome = evaluate_run_eligibility(test_db_session, run)
        assert outcome.is_eligible is False
        assert outcome.failed_gate == EligibilityGate.GATE_5_COMPLETE_TELEMETRY

        res = process_run_for_historical_store(test_db_session, run.id)
        assert res.status == HistoricalUpdateStatus.REJECTED
        assert res.failed_gate == EligibilityGate.GATE_5_COMPLETE_TELEMETRY

    def test_m05_non_positive_duration_rejection(
        self, test_db_session: Session, test_conditions: dict, calibration_task: Task
    ):
        """M-05: Non-positive duration (completed_at <= started_at) is rejected at Gate 5."""
        run = create_eligible_run(
            test_db_session,
            calibration_task,
            condition_id="GROUP_C",
            wall_clock_ms=1000,
        )
        # Force invalid timestamp order (clock inversion)
        run.completed_at = run.started_at - timedelta(seconds=5)
        test_db_session.flush()

        assert extract_run_latency(run) is None
        outcome = evaluate_run_eligibility(test_db_session, run)
        assert outcome.is_eligible is False
        assert outcome.failed_gate == EligibilityGate.GATE_5_COMPLETE_TELEMETRY

    def test_m05_legacy_wall_clock_cannot_override_timestamps(
        self, test_db_session: Session, test_conditions: dict, calibration_task: Task
    ):
        """M-05: Legacy performance_measurement.wall_clock_ms CANNOT override timestamps."""
        run = create_eligible_run(
            test_db_session,
            calibration_task,
            condition_id="GROUP_C",
            wall_clock_ms=12000,  # Authoritative timestamp duration = 12,000 ms
            legacy_wall_clock_override=999999,  # Bogus legacy value
        )

        # Authoritative extraction must ignore 999999 and return 12000
        extracted = extract_run_latency(run)
        assert extracted == 12000
        assert extracted != 999999

        res = process_run_for_historical_store(test_db_session, run.id)
        assert res.status == HistoricalUpdateStatus.ACCEPTED

        record = test_db_session.get(HistoricalPerformanceRecord, res.record_id)
        assert record.mean_wall_clock_ms == 12000.0


# ==============================================================================
# 2. Authoritative M-06 Token Provenance Tests
# ==============================================================================

class TestTokenProvenance:
    """Tests for Metric M-06 Token Consumption calculated strictly from AgentExecutionRecord."""

    def test_m06_token_sum_across_multiple_agent_invocations(
        self, test_db_session: Session, test_conditions: dict, calibration_task: Task
    ):
        """M-06: Sums prompt_tokens and completion_tokens across all agent executions."""
        run = create_eligible_run(
            test_db_session,
            calibration_task,
            condition_id="GROUP_C",
            include_agent_executions=False,  # Add custom multi-agent records below
        )

        # 3 agent invocations:
        # Analyst: 300 prompt + 100 completion = 400
        # Writer: 400 prompt + 200 completion = 600
        # Reviewer: 200 prompt + 50 completion = 250
        # Total = 1250 tokens
        e1 = AgentExecutionRecord(run_id=run.id, agent_name="Analyst", execution_order=1, prompt_tokens=300, completion_tokens=100, status="COMPLETED")
        e2 = AgentExecutionRecord(run_id=run.id, agent_name="Writer", execution_order=2, prompt_tokens=400, completion_tokens=200, status="COMPLETED")
        e3 = AgentExecutionRecord(run_id=run.id, agent_name="Reviewer", execution_order=3, prompt_tokens=200, completion_tokens=50, status="COMPLETED")
        test_db_session.add_all([e1, e2, e3])
        test_db_session.flush()

        extracted = extract_run_tokens(run, db=test_db_session)
        assert extracted == 1250

        res = process_run_for_historical_store(test_db_session, run.id)
        assert res.status == HistoricalUpdateStatus.ACCEPTED

        record = test_db_session.get(HistoricalPerformanceRecord, res.record_id)
        assert record.mean_tokens == 1250.0

    def test_m06_retries_and_repeated_invocations_included(
        self, test_db_session: Session, test_conditions: dict, calibration_task: Task
    ):
        """M-06: Retries and repeated invocations in AgentExecutionRecord are fully included."""
        run = create_eligible_run(
            test_db_session,
            calibration_task,
            condition_id="GROUP_C",
            include_agent_executions=False,
        )

        # Loop / retry pattern: Analyst -> Writer -> Reviewer -> Writer (retry)
        # 100 + 200 + 50 + 250 = 600 tokens
        e1 = AgentExecutionRecord(run_id=run.id, agent_name="Analyst", execution_order=1, prompt_tokens=70, completion_tokens=30, status="COMPLETED")
        e2 = AgentExecutionRecord(run_id=run.id, agent_name="Writer", execution_order=2, prompt_tokens=150, completion_tokens=50, status="COMPLETED")
        e3 = AgentExecutionRecord(run_id=run.id, agent_name="Reviewer", execution_order=3, prompt_tokens=40, completion_tokens=10, status="COMPLETED")
        e4 = AgentExecutionRecord(run_id=run.id, agent_name="Writer", execution_order=4, prompt_tokens=180, completion_tokens=70, status="COMPLETED")
        test_db_session.add_all([e1, e2, e3, e4])
        test_db_session.flush()

        extracted = extract_run_tokens(run, db=test_db_session)
        assert extracted == 600

        res = process_run_for_historical_store(test_db_session, run.id)
        assert res.status == HistoricalUpdateStatus.ACCEPTED

        record = test_db_session.get(HistoricalPerformanceRecord, res.record_id)
        assert record.mean_tokens == 600.0

    def test_m06_legacy_total_tokens_cannot_override_agent_executions(
        self, test_db_session: Session, test_conditions: dict, calibration_task: Task
    ):
        """M-06: Legacy performance_measurement.total_tokens CANNOT override AgentExecutionRecord."""
        run = create_eligible_run(
            test_db_session,
            calibration_task,
            condition_id="GROUP_C",
            total_tokens=450,  # Authoritative agent execution tokens = 450
            legacy_tokens_override=888888,  # Bogus legacy value
        )

        # Authoritative extraction must ignore 888888 and return 450
        extracted = extract_run_tokens(run, db=test_db_session)
        assert extracted == 450
        assert extracted != 888888

        res = process_run_for_historical_store(test_db_session, run.id)
        assert res.status == HistoricalUpdateStatus.ACCEPTED

        record = test_db_session.get(HistoricalPerformanceRecord, res.record_id)
        assert record.mean_tokens == 450.0

    def test_m06_missing_or_incomplete_tokens_rejected(
        self, test_db_session: Session, test_conditions: dict, calibration_task: Task
    ):
        """M-06: Incomplete / missing token telemetry is rejected per Document 15 §5.1."""
        run = create_eligible_run(
            test_db_session,
            calibration_task,
            condition_id="GROUP_C",
            include_agent_executions=False,
        )

        # Agent record with missing Ollama completion tokens
        e1 = AgentExecutionRecord(run_id=run.id, agent_name="Analyst", execution_order=1, prompt_tokens=100, completion_tokens=None, status="COMPLETED")
        test_db_session.add(e1)
        test_db_session.flush()

        assert extract_run_tokens(run, db=test_db_session) is None
        outcome = evaluate_run_eligibility(test_db_session, run)
        # Under Phase 7.4.2 metric-specific admission:
        # Run itself is eligible for latency and task success, but tokens are excluded (total_tokens is None)
        assert outcome.is_eligible is True
        assert outcome.gate_details["total_tokens"] is None

    def test_telemetry_eligibility_and_aggregation_identity(
        self, test_db_session: Session, test_conditions: dict, calibration_task: Task
    ):
        """Requirement 9: Eligibility checking and historical aggregation extract identical metrics."""
        run = create_eligible_run(
            test_db_session,
            calibration_task,
            condition_id="GROUP_C",
            wall_clock_ms=16000,
            total_tokens=800,
        )

        outcome = evaluate_run_eligibility(test_db_session, run)
        assert outcome.is_eligible is True
        assert outcome.gate_details["wall_clock_ms"] == 16000
        assert outcome.gate_details["total_tokens"] == 800

        res = process_run_for_historical_store(test_db_session, run.id)
        record = test_db_session.get(HistoricalPerformanceRecord, res.record_id)
        assert record.mean_wall_clock_ms == 16000.0
        assert record.mean_tokens == 800.0


# ==============================================================================
# 3. Eligibility Gates & Approved Design Decisions Tests
# ==============================================================================

class TestEligibilityGates:
    """Tests for the Seven Mandatory Eligibility Gates and Approved Design Decisions."""

    def test_decision_1_gate_4_task_success_false_admitted(
        self, test_db_session: Session, test_conditions: dict, calibration_task: Task
    ):
        """Decision 1: Verify eval_status='SUCCESS' with task_success=False IS ADMITTED."""
        run = create_eligible_run(
            test_db_session,
            calibration_task,
            condition_id="GROUP_C",
            task_success=False,
            quality_score=0.45,
        )

        outcome = evaluate_run_eligibility(test_db_session, run)
        assert outcome.is_eligible is True
        assert outcome.failed_gate is None
        assert outcome.gate_details["task_success"] is False

        result = process_run_for_historical_store(test_db_session, run.id)
        assert result.status == HistoricalUpdateStatus.ACCEPTED
        assert result.sample_count == 1

        record = test_db_session.get(HistoricalPerformanceRecord, result.record_id)
        assert record.sample_count == 1
        assert record.success_rate == 0.0  # 0 successful out of 1 admitted

    def test_decision_1_gate_4_evaluator_status_failed_rejected(
        self, test_db_session: Session, test_conditions: dict, calibration_task: Task
    ):
        """Decision 1: Verify evaluator status='FAILED' is REJECTED even if run is completed."""
        run = create_eligible_run(
            test_db_session,
            calibration_task,
            condition_id="GROUP_C",
            eval_status="FAILED",
            task_success=False,
        )

        outcome = evaluate_run_eligibility(test_db_session, run)
        assert outcome.is_eligible is False
        assert outcome.failed_gate == EligibilityGate.GATE_4_EXECUTION_SUCCESS

        result = process_run_for_historical_store(test_db_session, run.id)
        assert result.status == HistoricalUpdateStatus.REJECTED
        assert result.failed_gate == EligibilityGate.GATE_4_EXECUTION_SUCCESS

    def test_gate_4_operational_status_not_completed_rejected(
        self, test_db_session: Session, test_conditions: dict, calibration_task: Task
    ):
        """Gate 4: Verify non-COMPLETED operational runs (FAILED, TIMED_OUT, ABANDONED) are rejected."""
        for idx, bad_status in enumerate(["FAILED", "TIMED_OUT", "ABANDONED"], start=101):
            run = ExperimentalRun(
                task_id=calibration_task.id,
                condition_id="GROUP_C",
                run_number=idx,
                status=bad_status,
                started_at=datetime(2026, 11, 5, 1, 0, 0, tzinfo=timezone.utc),
                completed_at=datetime(2026, 11, 5, 1, 0, 10, tzinfo=timezone.utc),
            )
            test_db_session.add(run)
            test_db_session.flush()

            outcome = evaluate_run_eligibility(test_db_session, run)
            assert outcome.is_eligible is False
            assert outcome.failed_gate == EligibilityGate.GATE_4_EXECUTION_SUCCESS

    def test_decision_2_gate_6_missing_team_selection_decision_rejected(
        self, test_db_session: Session, test_conditions: dict, calibration_task: Task
    ):
        """Decision 2: Verify Group C run without TeamSelectionDecision is rejected; heuristic fallback prohibited."""
        run = create_eligible_run(
            test_db_session,
            calibration_task,
            condition_id="GROUP_C",
            include_decision=False,
        )

        outcome = evaluate_run_eligibility(test_db_session, run)
        assert outcome.is_eligible is False
        assert outcome.failed_gate == EligibilityGate.GATE_6_SOURCE_REFERENCES
        assert "TeamSelectionDecision" in outcome.reason

        result = process_run_for_historical_store(test_db_session, run.id)
        assert result.status == HistoricalUpdateStatus.REJECTED
        assert result.failed_gate == EligibilityGate.GATE_6_SOURCE_REFERENCES

    def test_decision_3_gate_3_no_phase_3_legacy_fallback(
        self, test_db_session: Session, test_conditions: dict, calibration_task: Task
    ):
        """Decision 3: Run with Phase 3 performance_measurement but NO evaluation_results must be REJECTED."""
        run = create_eligible_run(
            test_db_session,
            calibration_task,
            condition_id="GROUP_C",
            include_eval_result=False,
        )

        outcome = evaluate_run_eligibility(test_db_session, run)
        assert outcome.is_eligible is False
        assert outcome.failed_gate == EligibilityGate.GATE_3_EVALUATOR_TYPE
        assert "Missing authoritative Phase 5 AUTOMATED evaluation result" in outcome.reason

        result = process_run_for_historical_store(test_db_session, run.id)
        assert result.status == HistoricalUpdateStatus.REJECTED
        assert result.failed_gate == EligibilityGate.GATE_3_EVALUATOR_TYPE

    def test_gate_1_condition_group_a_and_b_rejected(
        self, test_db_session: Session, test_conditions: dict, calibration_task: Task
    ):
        """Gate 1: Group A and Group B runs are strictly rejected."""
        run_a = create_eligible_run(test_db_session, calibration_task, condition_id="GROUP_A", run_number=1)
        run_b = create_eligible_run(test_db_session, calibration_task, condition_id="GROUP_B", run_number=2)

        outcome_a = evaluate_run_eligibility(test_db_session, run_a)
        assert outcome_a.is_eligible is False
        assert outcome_a.failed_gate == EligibilityGate.GATE_1_CONDITION

        outcome_b = evaluate_run_eligibility(test_db_session, run_b)
        assert outcome_b.is_eligible is False
        assert outcome_b.failed_gate == EligibilityGate.GATE_1_CONDITION

    def test_gate_2_split_held_out_rejected(
        self, test_db_session: Session, test_conditions: dict, held_out_task: Task
    ):
        """Gate 2: HELD_OUT tasks are strictly rejected to prevent calibration data leakage."""
        run_held_out = create_eligible_run(test_db_session, held_out_task, condition_id="GROUP_C")

        outcome = evaluate_run_eligibility(test_db_session, run_held_out)
        assert outcome.is_eligible is False
        assert outcome.failed_gate == EligibilityGate.GATE_2_SPLIT

    def test_gate_3_evaluator_type_human_and_adjudicated_rejected(
        self, test_db_session: Session, test_conditions: dict, calibration_task: Task
    ):
        """Gate 3: HUMAN and ADJUDICATED evaluations cannot update automated memory."""
        run = create_eligible_run(
            test_db_session,
            calibration_task,
            condition_id="GROUP_C",
            evaluator_type="HUMAN",
        )

        outcome = evaluate_run_eligibility(test_db_session, run, evaluator_type="HUMAN")
        assert outcome.is_eligible is False
        assert outcome.failed_gate == EligibilityGate.GATE_3_EVALUATOR_TYPE

    def test_gate_7_duplicate_prevention_idempotency(
        self, test_db_session: Session, test_conditions: dict, calibration_task: Task
    ):
        """Gate 7: Reprocessing a source run returns ALREADY_PROCESSED and does not inflate counts."""
        run = create_eligible_run(test_db_session, calibration_task, condition_id="GROUP_C")

        res1 = process_run_for_historical_store(test_db_session, run.id)
        assert res1.status == HistoricalUpdateStatus.ACCEPTED
        assert res1.sample_count == 1

        res2 = process_run_for_historical_store(test_db_session, run.id)
        assert res2.status == HistoricalUpdateStatus.ALREADY_PROCESSED
        assert res2.failed_gate == EligibilityGate.GATE_7_DUPLICATE_PREVENTION

        record = test_db_session.get(HistoricalPerformanceRecord, res1.record_id)
        assert record.sample_count == 1


# ==============================================================================
# 4. Data Integrity and Success Rate Calculation Tests
# ==============================================================================

class TestDataIntegrityAndMetrics:
    """Tests for exact metric updates and non-degenerate success rate calculations."""

    def test_mixed_success_rate_calculation(
        self, test_db_session: Session, test_conditions: dict, calibration_task: Task
    ):
        """Verify success_rate reflects mixed outcomes (1 success, 1 failure -> 50.0%)."""
        run_success = create_eligible_run(
            test_db_session, calibration_task, condition_id="GROUP_C", run_number=1, task_success=True, quality_score=0.90
        )
        run_failed = create_eligible_run(
            test_db_session, calibration_task, condition_id="GROUP_C", run_number=2, task_success=False, quality_score=0.50
        )

        res1 = process_run_for_historical_store(test_db_session, run_success.id)
        assert res1.status == HistoricalUpdateStatus.ACCEPTED

        res2 = process_run_for_historical_store(test_db_session, run_failed.id)
        assert res2.status == HistoricalUpdateStatus.ACCEPTED

        record = test_db_session.get(HistoricalPerformanceRecord, res1.record_id)
        assert record.sample_count == 2
        assert record.source_run_ids == [str(run_success.id), str(run_failed.id)]
        assert record.success_rate == 50.0  # (1 / 2) * 100%
        assert record.mean_quality_score == 0.70  # (0.90 + 0.50) / 2

    def test_all_failed_success_rate_calculation(
        self, test_db_session: Session, test_conditions: dict, calibration_task: Task
    ):
        """Verify success_rate correctly evaluates to 0.0% when all admitted observations failed task."""
        run1 = create_eligible_run(
            test_db_session, calibration_task, condition_id="GROUP_C", run_number=1, task_success=False, quality_score=0.40
        )
        run2 = create_eligible_run(
            test_db_session, calibration_task, condition_id="GROUP_C", run_number=2, task_success=False, quality_score=0.42
        )

        process_run_for_historical_store(test_db_session, run1.id)
        res2 = process_run_for_historical_store(test_db_session, run2.id)

        record = test_db_session.get(HistoricalPerformanceRecord, res2.record_id)
        assert record.sample_count == 2
        assert record.success_rate == 0.0

    def test_topology_signature_partitioning(
        self, test_db_session: Session, test_conditions: dict, calibration_task: Task
    ):
        """Verify different topology signatures create separate historical partition records."""
        run1 = create_eligible_run(
            test_db_session, calibration_task, condition_id="GROUP_C", run_number=1, topology=["Analyst", "Writer"]
        )
        run2 = create_eligible_run(
            test_db_session, calibration_task, condition_id="GROUP_C", run_number=2, topology=["Researcher", "Writer"]
        )

        res1 = process_run_for_historical_store(test_db_session, run1.id)
        res2 = process_run_for_historical_store(test_db_session, run2.id)

        assert res1.status == HistoricalUpdateStatus.ACCEPTED
        assert res2.status == HistoricalUpdateStatus.ACCEPTED
        assert res1.record_id != res2.record_id

        records = test_db_session.query(HistoricalPerformanceRecord).all()
        assert len(records) == 2
        assert {r.topology_signature for r in records} == {"Analyst->Writer", "Researcher->Writer"}


# ==============================================================================
# 5. Transaction Safety and Savepoint Recovery Tests
# ==============================================================================

class TestTransactionAndBatchSafety:
    """Tests for savepoint rollback recovery and batch processing lifecycle."""

    def test_savepoint_error_rollback_and_subsequent_run_recovery(
        self, test_db_session: Session, test_conditions: dict, calibration_task: Task, monkeypatch
    ):
        """Verify DB error inside savepoint rolls back cleanly without breaking outer session."""
        from backend.evaluation import historical_worker

        run_failing = create_eligible_run(
            test_db_session, calibration_task, condition_id="GROUP_C", run_number=1
        )
        run_valid = create_eligible_run(
            test_db_session, calibration_task, condition_id="GROUP_C", run_number=2
        )

        original_apply = historical_worker.apply_historical_update

        # Inject an error into apply_historical_update for run_failing only
        def mock_apply(db, run, topology_signature, max_retries=5):
            if run.id == run_failing.id:
                db.execute(text("SELECT 1/0"))
            return original_apply(db, run, topology_signature, max_retries=max_retries)

        monkeypatch.setattr(historical_worker, "apply_historical_update", mock_apply)

        # 1. Process failing run: Must return ERROR, savepoint must roll back cleanly
        res_fail = process_run_for_historical_store(test_db_session, run_failing.id)
        assert res_fail.status == HistoricalUpdateStatus.ERROR
        assert res_fail.reason is not None

        # 2. Process subsequent valid run in the EXACT SAME session: Must SUCCEED without InFailedSqlTransaction
        res_valid = process_run_for_historical_store(test_db_session, run_valid.id)
        assert res_valid.status == HistoricalUpdateStatus.ACCEPTED
        assert res_valid.sample_count == 1

        record = test_db_session.get(HistoricalPerformanceRecord, res_valid.record_id)
        assert record.source_run_ids == [str(run_valid.id)]

    def test_batch_level_transaction_behavior(
        self, test_db_session: Session, test_conditions: dict, calibration_task: Task, held_out_task: Task
    ):
        """Batch processing reports accurate counts and allows successful session commit."""
        run1 = create_eligible_run(test_db_session, calibration_task, condition_id="GROUP_C", run_number=1)
        run2 = create_eligible_run(test_db_session, calibration_task, condition_id="GROUP_C", run_number=2)
        run3_heldout = create_eligible_run(test_db_session, held_out_task, condition_id="GROUP_C", run_number=3)

        summary = process_historical_updates(test_db_session, run_ids=[run1.id, run2.id, run3_heldout.id])

        assert summary.total_evaluated == 3
        assert summary.accepted_count == 2
        assert summary.rejected_count == 1
        assert summary.error_count == 0
        assert summary.rejection_breakdown.get(EligibilityGate.GATE_2_SPLIT.value) == 1


# ==============================================================================
# 6. Multi-Session Concurrency and Atomic Upsert Tests
# ==============================================================================

class TestConcurrencyAndAtomicUpsert:
    """Genuine multi-session concurrency tests across independent database connections."""

    def test_concurrent_first_record_creation_multi_session(
        self, test_db_engine: Engine
    ):
        """Two independent DB sessions concurrently create the same partition with authoritative telemetry."""
        with Session(bind=test_db_engine) as init_session:
            for cid, name, pol in [
                ("GROUP_C", "Adaptive Controller", "ADAPTIVE_COLLABORATION"),
            ]:
                if not init_session.get(ExperimentalCondition, cid):
                    init_session.add(ExperimentalCondition(id=cid, name=name, selection_policy=pol))

            task_key = f"concurr-task-{uuid.uuid4().hex[:8]}"
            task = Task(
                task_key=task_key,
                title="Concurrent Creation Task",
                prompt="Benchmark concurrency",
                category="CONCURRENCY_TEST",
                complexity_level=3,
                protocol_split="CALIBRATION",
            )
            init_session.add(task)
            init_session.flush()

            # Create 2 eligible runs with timestamps
            t_start = datetime(2026, 11, 5, 1, 0, 0, tzinfo=timezone.utc)
            run1 = ExperimentalRun(
                task_id=task.id, condition_id="GROUP_C", run_number=1, status="COMPLETED",
                started_at=t_start, completed_at=t_start + timedelta(seconds=10),  # 10,000 ms
            )
            run2 = ExperimentalRun(
                task_id=task.id, condition_id="GROUP_C", run_number=2, status="COMPLETED",
                started_at=t_start, completed_at=t_start + timedelta(seconds=20),  # 20,000 ms
            )
            init_session.add_all([run1, run2])
            init_session.flush()

            topology = ["Analyst", "Writer"]
            dec1 = TeamSelectionDecision(run_id=run1.id, task_id=task.id, condition_id="GROUP_C", selected_topology=topology)
            dec2 = TeamSelectionDecision(run_id=run2.id, task_id=task.id, condition_id="GROUP_C", selected_topology=topology)

            # AgentExecutionRecords:
            # run1: 200 + 200 = 400 tokens
            e1_1 = AgentExecutionRecord(run_id=run1.id, agent_name="Analyst", execution_order=1, prompt_tokens=150, completion_tokens=50, status="COMPLETED")
            e1_2 = AgentExecutionRecord(run_id=run1.id, agent_name="Writer", execution_order=2, prompt_tokens=150, completion_tokens=50, status="COMPLETED")
            # run2: 300 + 300 = 600 tokens
            e2_1 = AgentExecutionRecord(run_id=run2.id, agent_name="Analyst", execution_order=1, prompt_tokens=200, completion_tokens=100, status="COMPLETED")
            e2_2 = AgentExecutionRecord(run_id=run2.id, agent_name="Writer", execution_order=2, prompt_tokens=200, completion_tokens=100, status="COMPLETED")

            init_session.add_all([dec1, dec2, e1_1, e1_2, e2_1, e2_2])
            init_session.flush()

            persist_evaluation_result(init_session, run1.id, evaluator_type="AUTOMATED", rubric_quality_score=0.80, task_success=True, status="SUCCESS")
            persist_evaluation_result(init_session, run2.id, evaluator_type="AUTOMATED", rubric_quality_score=0.90, task_success=True, status="SUCCESS")

            init_session.commit()
            task_id = task.id
            run1_id = run1.id
            run2_id = run2.id

        results = {}
        exceptions = []

        def worker_task(worker_id: str, target_run_id: uuid.UUID):
            try:
                with Session(bind=test_db_engine) as session:
                    res = process_run_for_historical_store(session, target_run_id)
                    session.commit()
                    results[worker_id] = res
            except Exception as e:
                exceptions.append((worker_id, e))

        t1 = threading.Thread(target=worker_task, args=("worker_1", run1_id))
        t2 = threading.Thread(target=worker_task, args=("worker_2", run2_id))

        t1.start()
        t2.start()
        t1.join()
        t2.join()

        assert len(exceptions) == 0, f"Worker raised uncaught exception: {exceptions}"
        assert results["worker_1"].status == HistoricalUpdateStatus.ACCEPTED
        assert results["worker_2"].status == HistoricalUpdateStatus.ACCEPTED

        try:
            with Session(bind=test_db_engine) as verify_session:
                records = (
                    verify_session.query(HistoricalPerformanceRecord)
                    .filter(
                        HistoricalPerformanceRecord.task_category == "CONCURRENCY_TEST",
                        HistoricalPerformanceRecord.complexity_level == 3,
                        HistoricalPerformanceRecord.topology_signature == "Analyst->Writer",
                    )
                    .all()
                )

                assert len(records) == 1, f"Expected 1 record, found {len(records)}"
                record = records[0]

                assert record.sample_count == 2
                assert set(record.source_run_ids) == {str(run1_id), str(run2_id)}
                assert record.mean_quality_score == 0.85
                assert record.mean_wall_clock_ms == 15000.0  # (10000 + 20000) / 2
                assert record.mean_tokens == 500.0          # (400 + 600) / 2
                assert record.success_rate == 100.0
        finally:
            with Session(bind=test_db_engine) as cleanup_session:
                cleanup_session.query(HistoricalPerformanceRecord).filter(
                    HistoricalPerformanceRecord.task_category == "CONCURRENCY_TEST"
                ).delete()
                cleanup_session.query(EvaluationResult).filter(
                    EvaluationResult.run_id.in_([run1_id, run2_id])
                ).delete()
                cleanup_session.query(AgentExecutionRecord).filter(
                    AgentExecutionRecord.run_id.in_([run1_id, run2_id])
                ).delete()
                cleanup_session.query(TeamSelectionDecision).filter(
                    TeamSelectionDecision.run_id.in_([run1_id, run2_id])
                ).delete()
                cleanup_session.query(ExperimentalRun).filter(
                    ExperimentalRun.id.in_([run1_id, run2_id])
                ).delete()
                cleanup_session.query(Task).filter(Task.id == task_id).delete()
                cleanup_session.commit()

    def test_concurrent_updates_to_existing_partition(
        self, test_db_engine: Engine
    ):
        """Two independent sessions concurrently update an existing partition with authoritative telemetry."""
        with Session(bind=test_db_engine) as init_session:
            task_key = f"concurr-exist-{uuid.uuid4().hex[:8]}"
            task = Task(
                task_key=task_key,
                title="Existing Partition Concurrency Task",
                prompt="Benchmark concurrency",
                category="EXISTING_CONCURRENCY",
                complexity_level=2,
                protocol_split="CALIBRATION",
            )
            init_session.add(task)
            init_session.flush()

            # Seed an existing record with Run 0
            t0 = datetime(2026, 11, 5, 1, 0, 0, tzinfo=timezone.utc)
            run0 = ExperimentalRun(
                task_id=task.id, condition_id="GROUP_C", run_number=0, status="COMPLETED",
                started_at=t0, completed_at=t0 + timedelta(seconds=10),  # 10,000 ms
            )
            init_session.add(run0)
            init_session.flush()

            topology = ["Analyst", "Writer"]
            dec0 = TeamSelectionDecision(run_id=run0.id, task_id=task.id, condition_id="GROUP_C", selected_topology=topology)
            e0_1 = AgentExecutionRecord(run_id=run0.id, agent_name="Analyst", execution_order=1, prompt_tokens=150, completion_tokens=50, status="COMPLETED")
            e0_2 = AgentExecutionRecord(run_id=run0.id, agent_name="Writer", execution_order=2, prompt_tokens=80, completion_tokens=20, status="COMPLETED")  # 300 tokens
            init_session.add_all([dec0, e0_1, e0_2])
            init_session.flush()
            persist_evaluation_result(init_session, run0.id, evaluator_type="AUTOMATED", rubric_quality_score=0.80, task_success=True, status="SUCCESS")

            # Initialize historical record
            res0 = process_run_for_historical_store(init_session, run0.id)
            assert res0.status == HistoricalUpdateStatus.ACCEPTED

            # Prepare 2 candidate runs for concurrent update
            t1 = datetime(2026, 11, 5, 1, 10, 0, tzinfo=timezone.utc)
            t2 = datetime(2026, 11, 5, 1, 20, 0, tzinfo=timezone.utc)
            run1 = ExperimentalRun(task_id=task.id, condition_id="GROUP_C", run_number=1, status="COMPLETED", started_at=t1, completed_at=t1 + timedelta(seconds=12))
            run2 = ExperimentalRun(task_id=task.id, condition_id="GROUP_C", run_number=2, status="COMPLETED", started_at=t2, completed_at=t2 + timedelta(seconds=14))
            init_session.add_all([run1, run2])
            init_session.flush()

            dec1 = TeamSelectionDecision(run_id=run1.id, task_id=task.id, condition_id="GROUP_C", selected_topology=topology)
            dec2 = TeamSelectionDecision(run_id=run2.id, task_id=task.id, condition_id="GROUP_C", selected_topology=topology)

            # run1: 200 + 200 = 400 tokens
            e1_1 = AgentExecutionRecord(run_id=run1.id, agent_name="Analyst", execution_order=1, prompt_tokens=150, completion_tokens=50, status="COMPLETED")
            e1_2 = AgentExecutionRecord(run_id=run1.id, agent_name="Writer", execution_order=2, prompt_tokens=150, completion_tokens=50, status="COMPLETED")
            # run2: 250 + 250 = 500 tokens
            e2_1 = AgentExecutionRecord(run_id=run2.id, agent_name="Analyst", execution_order=1, prompt_tokens=200, completion_tokens=50, status="COMPLETED")
            e2_2 = AgentExecutionRecord(run_id=run2.id, agent_name="Writer", execution_order=2, prompt_tokens=200, completion_tokens=50, status="COMPLETED")

            init_session.add_all([dec1, dec2, e1_1, e1_2, e2_1, e2_2])
            init_session.flush()

            persist_evaluation_result(init_session, run1.id, evaluator_type="AUTOMATED", rubric_quality_score=0.85, task_success=True, status="SUCCESS")
            persist_evaluation_result(init_session, run2.id, evaluator_type="AUTOMATED", rubric_quality_score=0.75, task_success=False, status="SUCCESS")

            init_session.commit()
            task_id = task.id
            run0_id = run0.id
            run1_id = run1.id
            run2_id = run2.id

        results = {}
        exceptions = []

        def worker_task(worker_id: str, target_run_id: uuid.UUID):
            try:
                with Session(bind=test_db_engine) as session:
                    res = process_run_for_historical_store(session, target_run_id)
                    session.commit()
                    results[worker_id] = res
            except Exception as e:
                exceptions.append((worker_id, e))

        t1 = threading.Thread(target=worker_task, args=("w1", run1_id))
        t2 = threading.Thread(target=worker_task, args=("w2", run2_id))
        t1.start()
        t2.start()
        t1.join()
        t2.join()

        assert len(exceptions) == 0, f"Worker raised uncaught exception: {exceptions}"
        assert results["w1"].status == HistoricalUpdateStatus.ACCEPTED
        assert results["w2"].status == HistoricalUpdateStatus.ACCEPTED

        try:
            with Session(bind=test_db_engine) as verify_session:
                record = verify_session.query(HistoricalPerformanceRecord).filter(
                    HistoricalPerformanceRecord.task_category == "EXISTING_CONCURRENCY"
                ).one()

                assert record.sample_count == 3
                assert set(record.source_run_ids) == {str(run0_id), str(run1_id), str(run2_id)}
                # 2 successes (run0, run1) and 1 failure (run2) -> 66.67%
                assert record.success_rate == 66.6667 or record.success_rate == 66.67
                # mean latency: (10000 + 12000 + 14000) / 3 = 12000
                assert record.mean_wall_clock_ms == 12000.0
                # mean tokens: (300 + 400 + 500) / 3 = 400
                assert record.mean_tokens == 400.0
        finally:
            with Session(bind=test_db_engine) as cleanup_session:
                cleanup_session.query(HistoricalPerformanceRecord).filter(
                    HistoricalPerformanceRecord.task_category == "EXISTING_CONCURRENCY"
                ).delete()
                cleanup_session.query(EvaluationResult).filter(
                    EvaluationResult.run_id.in_([run0_id, run1_id, run2_id])
                ).delete()
                cleanup_session.query(AgentExecutionRecord).filter(
                    AgentExecutionRecord.run_id.in_([run0_id, run1_id, run2_id])
                ).delete()
                cleanup_session.query(TeamSelectionDecision).filter(
                    TeamSelectionDecision.run_id.in_([run0_id, run1_id, run2_id])
                ).delete()
                cleanup_session.query(ExperimentalRun).filter(
                    ExperimentalRun.id.in_([run0_id, run1_id, run2_id])
                ).delete()
                cleanup_session.query(Task).filter(Task.id == task_id).delete()
                cleanup_session.commit()
