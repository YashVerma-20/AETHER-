"""Unit and Integration Tests for Phase 5 Persistence and Aggregation Services.

Verifies:
1. Evaluation Result Persistence:
   - Successful evaluation insertion across dimensions.
   - Monotonic sequence allocation per (run_id, evaluator_type).
   - Cross-type partition isolation (AUTOMATED vs HUMAN vs ADJUDICATED).
   - Rejection of invalid evaluator types, statuses, and run IDs.
   - Batch-closed rejection on finalized/finalizing batches.
   - Latest successful result selection with zero cross-type substitution.
   - Transaction rollback safety.
2. Experiment Batch Lifecycle:
   - Batch creation and OPEN status.
   - can_accept_records and assert_batch_open guards.
   - State machine transitions: OPEN -> FINALIZING -> FINALIZED.
   - Rejection of invalid transitions and re-finalization.
   - Active run resolution to ABANDONED at finalization.
   - Rollback of failed finalization preserving OPEN status.
3. Task-Level Aggregation & 5-State Accounting:
   - 5-state accounting identity validation and mismatch rejection.
   - Zero-denominator handling for TSR and Coverage.
   - Unobserved and abandoned runs never treated as agent failures.
   - TSR, Coverage, Mean, and Sample Std calculation.
   - Missing metric preservation (distinguishing None from 0).
   - Baseline-normalized Efficiency Index (J_eff) and 10.0 cap.
   - Aggregation status ('COMPLETE', 'PARTIAL', 'UNAVAILABLE').
   - Pareto eligibility and tri-objective Pareto dominance frontier.
   - Aggregate row upsert idempotence on UNIQUE (task_id, condition_id).
"""

import uuid
from datetime import datetime, timedelta, timezone
from typing import Tuple
import pytest
from sqlalchemy.orm import Session

from backend.evaluation.aggregator import (
    FiveStateAccounting,
    aggregate_task_condition,
    calculate_sample_mean_std,
    evaluate_cell_pareto_dominance,
    find_pareto_frontier,
)
from backend.evaluation.exceptions import (
    AccountingMismatchError,
    BatchClosedError,
    BatchLifecycleError,
    InvalidEvaluatorTypeError,
    ParentRunNotFoundError,
)
from backend.evaluation.finalizer import (
    assert_batch_open,
    can_accept_records,
    create_experiment_batch,
    finalize_experiment_batch,
    get_experiment_batch,
    initiate_batch_finalization,
    rollback_finalization_to_open,
)
from backend.evaluation.persistence import (
    get_all_evaluations_for_run,
    get_latest_evaluation_result,
    persist_evaluation_result,
)
from backend.models import (
    EvaluationResult,
    ExperimentBatch,
    ExperimentalCondition,
    ExperimentalRun,
    PerformanceMeasurement,
    Task,
    TaskEvaluationAggregate,
)


@pytest.fixture
def task_and_condition(test_db_session: Session) -> Tuple[Task, ExperimentalCondition]:
    """Fixture providing a test Task and ExperimentalCondition in test_db_session."""
    task = Task(
        task_key=f"task-svc-test-{uuid.uuid4().hex[:8]}",
        title="Service Test Task",
        prompt="Execute benchmark analysis",
        category="ANALYSIS",
        complexity_level=2,
    )
    test_db_session.add(task)

    condition = test_db_session.get(ExperimentalCondition, "GROUP_A")
    if condition is None:
        condition = ExperimentalCondition(
            id="GROUP_A",
            name="Fixed Baseline",
            selection_policy="FIXED_PIPELINE",
        )
        test_db_session.add(condition)

    test_db_session.flush()
    return task, condition


@pytest.fixture
def test_run(test_db_session: Session, task_and_condition: Tuple[Task, ExperimentalCondition]) -> ExperimentalRun:
    """Fixture providing a single ExperimentalRun."""
    task, condition = task_and_condition
    run = ExperimentalRun(
        task_id=task.id,
        condition_id=condition.id,
        run_number=1,
        status="COMPLETED",
    )
    test_db_session.add(run)
    test_db_session.flush()
    return run


# ==============================================================================
# 1. Evaluation Result Persistence Service Tests
# ==============================================================================

class TestPersistenceService:
    """Tests for backend.evaluation.persistence."""

    def test_successful_evaluation_insertion(self, test_db_session: Session, test_run: ExperimentalRun):
        """Verify successful persistence of evaluation result with full dimensions."""
        record = persist_evaluation_result(
            db=test_db_session,
            run_id=test_run.id,
            evaluator_type="AUTOMATED",
            rubric_version="v1.0",
            model_name="qwen2.5:7b",
            evaluator_id="judge-v1",
            rubric_correctness=0.90,
            rubric_completeness=0.85,
            rubric_coherence=0.80,
            rubric_relevance=0.95,
            rubric_quality_score=0.875,
            constraint_success=True,
            constraint_score=1.0,
            pipeline_completion=True,
            task_success=True,
            task_success_reason="ALL_GATES_PASSED",
            status="SUCCESS",
        )
        assert record.id is not None
        assert record.run_id == test_run.id
        assert record.evaluator_type == "AUTOMATED"
        assert record.evaluation_sequence == 1
        assert record.rubric_quality_score == 0.875
        assert record.task_success is True
        assert record.status == "SUCCESS"

    def test_monotonic_sequence_allocation(self, test_db_session: Session, test_run: ExperimentalRun):
        """Verify monotonic sequence allocation for sequential records on the same run."""
        rec1 = persist_evaluation_result(
            db=test_db_session,
            run_id=test_run.id,
            evaluator_type="AUTOMATED",
            rubric_quality_score=0.70,
            task_success=True,
        )
        rec2 = persist_evaluation_result(
            db=test_db_session,
            run_id=test_run.id,
            evaluator_type="AUTOMATED",
            rubric_quality_score=0.85,
            task_success=True,
        )
        assert rec1.evaluation_sequence == 1
        assert rec2.evaluation_sequence == 2

    def test_evaluator_type_partition_isolation(self, test_db_session: Session, test_run: ExperimentalRun):
        """Verify sequence allocation partitions by evaluator_type without cross-type interference."""
        auto_rec = persist_evaluation_result(
            db=test_db_session,
            run_id=test_run.id,
            evaluator_type="AUTOMATED",
            rubric_quality_score=0.80,
        )
        human_rec = persist_evaluation_result(
            db=test_db_session,
            run_id=test_run.id,
            evaluator_type="HUMAN",
            evaluator_id="auditor-01",
            rubric_quality_score=0.75,
        )
        adj_rec = persist_evaluation_result(
            db=test_db_session,
            run_id=test_run.id,
            evaluator_type="ADJUDICATED",
            evaluator_id="panel-01",
            rubric_quality_score=0.78,
        )
        # Each partition starts at sequence 1
        assert auto_rec.evaluation_sequence == 1
        assert human_rec.evaluation_sequence == 1
        assert adj_rec.evaluation_sequence == 1

    def test_invalid_evaluator_type_rejected(self, test_db_session: Session, test_run: ExperimentalRun):
        """Verify that unsupported evaluator types raise InvalidEvaluatorTypeError."""
        with pytest.raises(InvalidEvaluatorTypeError) as exc_info:
            persist_evaluation_result(
                db=test_db_session,
                run_id=test_run.id,
                evaluator_type="ROBOT_JUDGE",
            )
        assert "Invalid evaluator_type 'ROBOT_JUDGE'" in str(exc_info.value)

    def test_invalid_run_reference_rejected(self, test_db_session: Session):
        """Verify that persisting against a non-existent run raises ParentRunNotFoundError."""
        missing_run_id = uuid.uuid4()
        with pytest.raises(ParentRunNotFoundError) as exc_info:
            persist_evaluation_result(
                db=test_db_session,
                run_id=missing_run_id,
                evaluator_type="AUTOMATED",
            )
        assert str(missing_run_id) in str(exc_info.value)

    def test_invalid_status_rejected(self, test_db_session: Session, test_run: ExperimentalRun):
        """Verify that invalid evaluation status strings raise ValueError."""
        with pytest.raises(ValueError) as exc_info:
            persist_evaluation_result(
                db=test_db_session,
                run_id=test_run.id,
                evaluator_type="AUTOMATED",
                status="UNKNOWN_STATUS",
            )
        assert "Invalid evaluation status 'UNKNOWN_STATUS'" in str(exc_info.value)

    def test_batch_closed_rejection(self, test_db_session: Session, test_run: ExperimentalRun):
        """Verify that persisting on a run whose batch is FINALIZED raises BatchClosedError."""
        batch = create_experiment_batch(test_db_session, name="Finalized Batch")
        batch.status = "FINALIZED"
        test_run.batch_id = batch.id
        test_db_session.flush()

        with pytest.raises(BatchClosedError) as exc_info:
            persist_evaluation_result(
                db=test_db_session,
                run_id=test_run.id,
                evaluator_type="AUTOMATED",
            )
        assert "FINALIZED" in str(exc_info.value)

    def test_latest_evaluation_result_selection(self, test_db_session: Session, test_run: ExperimentalRun):
        """Verify get_latest_evaluation_result retrieves strictly latest SUCCESS per type."""
        persist_evaluation_result(
            db=test_db_session,
            run_id=test_run.id,
            evaluator_type="AUTOMATED",
            rubric_quality_score=0.70,
            status="SUCCESS",
        )
        persist_evaluation_result(
            db=test_db_session,
            run_id=test_run.id,
            evaluator_type="AUTOMATED",
            rubric_quality_score=0.50,
            status="FAILED",
            error_message="Judge model timed out",
        )
        latest_success = persist_evaluation_result(
            db=test_db_session,
            run_id=test_run.id,
            evaluator_type="AUTOMATED",
            rubric_quality_score=0.88,
            status="SUCCESS",
        )

        selected = get_latest_evaluation_result(test_db_session, test_run.id, evaluator_type="AUTOMATED")
        assert selected is not None
        assert selected.id == latest_success.id
        assert selected.evaluation_sequence == 3
        assert selected.rubric_quality_score == 0.88

        # HUMAN partition should have no result
        human_selected = get_latest_evaluation_result(test_db_session, test_run.id, evaluator_type="HUMAN")
        assert human_selected is None

    def test_all_evaluations_for_run(self, test_db_session: Session, test_run: ExperimentalRun):
        """Verify get_all_evaluations_for_run returns ordered history."""
        persist_evaluation_result(test_db_session, test_run.id, "AUTOMATED", rubric_quality_score=0.6)
        persist_evaluation_result(test_db_session, test_run.id, "AUTOMATED", rubric_quality_score=0.8)
        persist_evaluation_result(test_db_session, test_run.id, "HUMAN", rubric_quality_score=0.75)

        all_records = get_all_evaluations_for_run(test_db_session, test_run.id)
        assert len(all_records) == 3

        auto_records = get_all_evaluations_for_run(test_db_session, test_run.id, evaluator_type="AUTOMATED")
        assert len(auto_records) == 2
        assert [r.evaluation_sequence for r in auto_records] == [1, 2]


# ==============================================================================
# 2. Experiment Batch Lifecycle Service Tests
# ==============================================================================

class TestBatchLifecycleService:
    """Tests for backend.evaluation.finalizer."""

    def test_batch_creation_and_open_status(self, test_db_session: Session):
        """Verify create_experiment_batch initializes batch in OPEN state."""
        batch = create_experiment_batch(
            test_db_session,
            name="Batch Alpha",
            description="Initial calibration batch",
            audit_metadata={"env": "test"},
        )
        assert batch.id is not None
        assert batch.name == "Batch Alpha"
        assert batch.status == "OPEN"
        assert can_accept_records(test_db_session, batch.id) is True
        # assert_batch_open should pass silently
        assert_batch_open(test_db_session, batch.id)

    def test_initiate_finalization_transitions_to_finalizing(self, test_db_session: Session):
        """Verify initiate_batch_finalization transitions OPEN -> FINALIZING."""
        batch = create_experiment_batch(test_db_session, name="Finalizing Test")
        locked_batch = initiate_batch_finalization(test_db_session, batch.id, finalized_by="user-admin")

        assert locked_batch.status == "FINALIZING"
        assert locked_batch.finalization_started_at is not None
        assert locked_batch.finalized_by == "user-admin"
        assert can_accept_records(test_db_session, batch.id) is False

        with pytest.raises(BatchClosedError):
            assert_batch_open(test_db_session, batch.id)

    def test_invalid_lifecycle_transition_rejected(self, test_db_session: Session):
        """Verify invalid transition attempts raise BatchLifecycleError."""
        batch = create_experiment_batch(test_db_session, name="Transition Test")
        initiate_batch_finalization(test_db_session, batch.id)

        # Cannot re-initiate on FINALIZING batch
        with pytest.raises(BatchLifecycleError) as exc_info:
            initiate_batch_finalization(test_db_session, batch.id)
        assert "FINALIZING" in str(exc_info.value)

    def test_finalize_experiment_batch_resolves_active_runs(
        self, test_db_session: Session, task_and_condition: Tuple[Task, ExperimentalCondition]
    ):
        """Verify full finalization transitions active runs (PENDING, RUNNING) to ABANDONED."""
        task, condition = task_and_condition
        batch = create_experiment_batch(test_db_session, name="Active Run Resolution Batch")

        # Create 3 runs: 1 COMPLETED, 1 RUNNING, 1 PENDING
        run_completed = ExperimentalRun(task_id=task.id, condition_id=condition.id, batch_id=batch.id, run_number=1, status="COMPLETED")
        run_running = ExperimentalRun(task_id=task.id, condition_id=condition.id, batch_id=batch.id, run_number=2, status="RUNNING")
        run_pending = ExperimentalRun(task_id=task.id, condition_id=condition.id, batch_id=batch.id, run_number=3, status="PENDING")
        test_db_session.add_all([run_completed, run_running, run_pending])
        test_db_session.flush()

        # Finalize batch
        finalized_batch = finalize_experiment_batch(
            test_db_session,
            batch.id,
            finalized_by="test-finalizer",
            resolve_active_runs=True,
        )

        assert finalized_batch.status == "FINALIZED"
        assert finalized_batch.finalized_at is not None
        assert finalized_batch.audit_metadata.get("abandoned_runs_at_finalization") == 2

        # Check run statuses
        assert run_completed.status == "COMPLETED"
        assert run_running.status == "ABANDONED"
        assert run_running.error_message == "ABANDONED_EXECUTION_UNRESOLVED_AT_FINALIZATION"
        assert run_pending.status == "ABANDONED"
        assert run_pending.error_message == "ABANDONED_EXECUTION_UNRESOLVED_AT_FINALIZATION"

    def test_re_finalization_of_finalized_batch_rejected(self, test_db_session: Session):
        """Verify that an already FINALIZED batch cannot be re-finalized."""
        batch = create_experiment_batch(test_db_session, name="Double Finalize Test")
        finalize_experiment_batch(test_db_session, batch.id)

        with pytest.raises(BatchLifecycleError) as exc_info:
            finalize_experiment_batch(test_db_session, batch.id)
        assert "already FINALIZED" in str(exc_info.value)

    def test_finalization_accounting_mismatch_rollback(
        self, test_db_session: Session, task_and_condition: Tuple[Task, ExperimentalCondition]
    ):
        """Verify that finalization failure due to accounting mismatch leaves batch in OPEN status."""
        task, condition = task_and_condition
        batch = create_experiment_batch(test_db_session, name="Mismatch Batch")

        run = ExperimentalRun(task_id=task.id, condition_id=condition.id, batch_id=batch.id, run_number=1, status="COMPLETED")
        test_db_session.add(run)
        test_db_session.flush()

        # Expect 540 runs, but only 1 exists -> raises AccountingMismatchError
        with pytest.raises(AccountingMismatchError):
            finalize_experiment_batch(
                test_db_session,
                batch.id,
                expected_scheduled_runs=540,
            )

        # Batch status must revert to OPEN
        current_batch = get_experiment_batch(test_db_session, batch.id)
        assert current_batch.status == "OPEN"

    def test_rollback_finalization_to_open(self, test_db_session: Session):
        """Verify rollback_finalization_to_open recovers a FINALIZING batch to OPEN."""
        batch = create_experiment_batch(test_db_session, name="Rollback Test")
        initiate_batch_finalization(test_db_session, batch.id)
        assert batch.status == "FINALIZING"

        reopened = rollback_finalization_to_open(test_db_session, batch.id)
        assert reopened.status == "OPEN"
        assert reopened.finalization_started_at is None


# ==============================================================================
# 3. Task-Level Aggregation & 5-State Accounting Service Tests
# ==============================================================================

class TestAggregationService:
    """Tests for backend.evaluation.aggregator."""

    def test_five_state_accounting_identity_validation(self):
        """Verify FiveStateAccounting validates N_scheduled = sum(states) and rejects violations."""
        # Valid: 2 + 1 + 0 + 0 + 0 = 3
        valid_acct = FiveStateAccounting(
            n_scheduled=3,
            n_successful=2,
            n_failed=1,
            n_indeterminate=0,
            n_unobserved=0,
            n_abandoned=0,
        )
        valid_acct.validate()
        assert valid_acct.n_evaluable == 3
        assert valid_acct.task_success_rate == 66.6667
        assert valid_acct.evaluation_coverage == 100.0

        # Invalid: 2 + 0 + 0 + 0 + 0 = 2 != 3
        invalid_acct = FiveStateAccounting(
            n_scheduled=3,
            n_successful=2,
            n_failed=0,
            n_indeterminate=0,
            n_unobserved=0,
            n_abandoned=0,
        )
        with pytest.raises(AccountingMismatchError) as exc_info:
            invalid_acct.validate()
        assert "Accounting identity violation" in str(exc_info.value)

    def test_zero_denominator_behavior(self):
        """Verify TSR and Coverage return None on zero denominators without crashing."""
        # N_evaluable == 0
        acct_zero_evaluable = FiveStateAccounting(
            n_scheduled=3,
            n_successful=0,
            n_failed=0,
            n_indeterminate=2,
            n_unobserved=1,
            n_abandoned=0,
        )
        acct_zero_evaluable.validate()
        assert acct_zero_evaluable.n_evaluable == 0
        assert acct_zero_evaluable.task_success_rate is None
        assert acct_zero_evaluable.evaluation_coverage == 0.0

        # N_scheduled == 0
        acct_zero_scheduled = FiveStateAccounting(
            n_scheduled=0,
            n_successful=0,
            n_failed=0,
            n_indeterminate=0,
            n_unobserved=0,
            n_abandoned=0,
        )
        acct_zero_scheduled.validate()
        assert acct_zero_scheduled.evaluation_coverage is None

    def test_sample_mean_std_calculation(self):
        """Verify sample mean and std with Bessel's n-1 correction and edge cases."""
        assert calculate_sample_mean_std([]) == (None, None)
        assert calculate_sample_mean_std([0.80]) == (0.80, 0.0)

        mean, std = calculate_sample_mean_std([0.70, 0.80, 0.90])
        assert mean == 0.80
        assert std == 0.10

    def test_aggregate_task_condition_complete_cell(
        self, test_db_session: Session, task_and_condition: Tuple[Task, ExperimentalCondition]
    ):
        """Verify aggregation of a complete cell with 3 runs (2 successful, 1 failed)."""
        task, condition = task_and_condition
        t0 = datetime.now(timezone.utc)

        # Run 1: Successful, high quality, 12000 ms, 450 tokens
        run1 = ExperimentalRun(
            task_id=task.id,
            condition_id=condition.id,
            run_number=1,
            status="COMPLETED",
            started_at=t0,
            completed_at=t0 + timedelta(milliseconds=12000),
        )
        test_db_session.add(run1)
        test_db_session.flush()
        pm1 = PerformanceMeasurement(run_id=run1.id, wall_clock_ms=12000, total_tokens=450)
        test_db_session.add(pm1)
        persist_evaluation_result(test_db_session, run1.id, "AUTOMATED", rubric_quality_score=0.90, task_success=True)

        # Run 2: Successful, moderate quality, 18000 ms, 550 tokens
        run2 = ExperimentalRun(
            task_id=task.id,
            condition_id=condition.id,
            run_number=2,
            status="COMPLETED",
            started_at=t0,
            completed_at=t0 + timedelta(milliseconds=18000),
        )
        test_db_session.add(run2)
        test_db_session.flush()
        pm2 = PerformanceMeasurement(run_id=run2.id, wall_clock_ms=18000, total_tokens=550)
        test_db_session.add(pm2)
        persist_evaluation_result(test_db_session, run2.id, "AUTOMATED", rubric_quality_score=0.80, task_success=True)

        # Run 3: Failed, low quality, 24000 ms, 600 tokens
        run3 = ExperimentalRun(
            task_id=task.id,
            condition_id=condition.id,
            run_number=3,
            status="COMPLETED",
            started_at=t0,
            completed_at=t0 + timedelta(milliseconds=24000),
        )
        test_db_session.add(run3)
        test_db_session.flush()
        pm3 = PerformanceMeasurement(run_id=run3.id, wall_clock_ms=24000, total_tokens=600)
        test_db_session.add(pm3)
        persist_evaluation_result(test_db_session, run3.id, "AUTOMATED", rubric_quality_score=0.40, task_success=False)

        # Execute aggregation
        agg = aggregate_task_condition(test_db_session, task.id, condition.id, scheduled_repetitions=3)

        assert agg.scheduled_repetitions == 3
        assert agg.observed_repetitions == 3
        assert agg.completed_repetitions == 3
        assert agg.successful_evaluations_count == 2
        assert agg.failed_evaluations_count == 1
        assert agg.indeterminate_evaluations_count == 0
        assert agg.unobserved_runs_count == 0
        assert agg.abandoned_runs_count == 0
        assert agg.evaluable_runs_count == 3

        # TSR: 2/3 = 66.6667%
        assert agg.task_success_rate == 66.6667
        # Coverage: 3/3 = 100.0%
        assert agg.evaluation_coverage == 100.0
        # Mean quality: (0.90 + 0.80 + 0.40) / 3 = 0.70
        assert agg.mean_quality == 0.70
        assert agg.std_quality is not None
        # Mean latency: (12000 + 18000 + 24000) / 3 = 18000.0 ms
        assert agg.mean_latency_ms == 18000.0
        # Mean tokens: (450 + 550 + 600) / 3 = 533.3333
        assert agg.mean_total_tokens == 533.3333
        # Efficiency Index: 0.70 * (30000 / 18000) = 0.70 * 1.6667 = 1.1667
        assert agg.efficiency_index_j_eff == 1.1667

        # Status and Pareto eligibility
        assert agg.aggregation_status == "COMPLETE"
        assert agg.pareto_eligible is True

    def test_aggregate_with_unobserved_and_abandoned_runs(
        self, test_db_session: Session, task_and_condition: Tuple[Task, ExperimentalCondition]
    ):
        """Verify unobserved and abandoned runs reduce coverage and never count as agent failures."""
        task, condition = task_and_condition

        # 1 run COMPLETED and successful
        t0 = datetime.now(timezone.utc)
        run1 = ExperimentalRun(
            task_id=task.id,
            condition_id=condition.id,
            run_number=1,
            status="COMPLETED",
            started_at=t0,
            completed_at=t0 + timedelta(milliseconds=15000),
        )
        test_db_session.add(run1)
        test_db_session.flush()
        pm1 = PerformanceMeasurement(run_id=run1.id, wall_clock_ms=15000, total_tokens=400)
        test_db_session.add(pm1)
        persist_evaluation_result(test_db_session, run1.id, "AUTOMATED", rubric_quality_score=0.85, task_success=True)

        # 1 run ABANDONED
        run2 = ExperimentalRun(task_id=task.id, condition_id=condition.id, run_number=2, status="ABANDONED")
        test_db_session.add(run2)
        test_db_session.flush()

        # Run 3 is UNOBSERVED (not created; scheduled=3, observed=2)
        agg = aggregate_task_condition(test_db_session, task.id, condition.id, scheduled_repetitions=3)

        assert agg.scheduled_repetitions == 3
        assert agg.observed_repetitions == 2
        assert agg.completed_repetitions == 1
        assert agg.unobserved_runs_count == 1
        assert agg.abandoned_runs_count == 1
        assert agg.successful_evaluations_count == 1
        assert agg.failed_evaluations_count == 0  # Neither unobserved nor abandoned is an agent failure!
        assert agg.evaluable_runs_count == 1

        # TSR: 1 / 1 = 100.0%
        assert agg.task_success_rate == 100.0
        # Coverage: 1 / 3 = 33.3333% (unobserved and abandoned strictly reduce coverage)
        assert agg.evaluation_coverage == 33.3333

        assert agg.aggregation_status == "PARTIAL"
        assert agg.pareto_eligible is False

    def test_missing_metric_preservation(
        self, test_db_session: Session, task_and_condition: Tuple[Task, ExperimentalCondition]
    ):
        """Verify that missing telemetry remains None and is distinguished from zero tokens."""
        task, condition = task_and_condition

        t0 = datetime.now(timezone.utc)
        run1 = ExperimentalRun(
            task_id=task.id,
            condition_id=condition.id,
            run_number=1,
            status="COMPLETED",
            started_at=t0,
            completed_at=t0 + timedelta(milliseconds=10000),
        )
        test_db_session.add(run1)
        test_db_session.flush()
        # Telemetry has wall clock but total_tokens is None
        pm1 = PerformanceMeasurement(run_id=run1.id, wall_clock_ms=10000, total_tokens=None)
        test_db_session.add(pm1)
        persist_evaluation_result(test_db_session, run1.id, "AUTOMATED", rubric_quality_score=0.80, task_success=True)

        agg = aggregate_task_condition(test_db_session, task.id, condition.id, scheduled_repetitions=1)

        assert agg.mean_latency_ms == 10000.0
        assert agg.mean_total_tokens is None
        assert agg.std_total_tokens is None
        # Incomplete telemetry disqualifies cell from Pareto eligibility
        assert agg.pareto_eligible is False

    def test_efficiency_index_cap(
        self, test_db_session: Session, task_and_condition: Tuple[Task, ExperimentalCondition]
    ):
        """Verify that Efficiency Index J_eff is capped at 10.0 to prevent asymptotic distortion."""
        task, condition = task_and_condition

        # Latency of 50 ms yields 1.0 * (30000 / 50) = 600.0 -> must cap at 10.0
        t0 = datetime.now(timezone.utc)
        run1 = ExperimentalRun(
            task_id=task.id,
            condition_id=condition.id,
            run_number=1,
            status="COMPLETED",
            started_at=t0,
            completed_at=t0 + timedelta(milliseconds=50),
        )
        test_db_session.add(run1)
        test_db_session.flush()
        pm1 = PerformanceMeasurement(run_id=run1.id, wall_clock_ms=50, total_tokens=100)
        test_db_session.add(pm1)
        persist_evaluation_result(test_db_session, run1.id, "AUTOMATED", rubric_quality_score=1.0, task_success=True)

        agg = aggregate_task_condition(test_db_session, task.id, condition.id, scheduled_repetitions=1)
        assert agg.efficiency_index_j_eff == 10.0

    def test_pareto_dominance_and_frontier(self, test_db_session: Session):
        """Verify cell-level Pareto dominance comparison and frontier extraction."""
        # Create 4 synthetic aggregate records
        # Cell A: Quality=0.90, Latency=10000, Tokens=400 (Dominates B)
        cell_a = TaskEvaluationAggregate(
            id=uuid.uuid4(),
            task_id=uuid.uuid4(),
            condition_id="GROUP_A",
            aggregation_status="COMPLETE",
            pareto_eligible=True,
            mean_quality=0.90,
            mean_latency_ms=10000.0,
            mean_total_tokens=400.0,
        )
        # Cell B: Quality=0.75, Latency=15000, Tokens=500 (Dominated by A)
        cell_b = TaskEvaluationAggregate(
            id=uuid.uuid4(),
            task_id=uuid.uuid4(),
            condition_id="GROUP_B",
            aggregation_status="COMPLETE",
            pareto_eligible=True,
            mean_quality=0.75,
            mean_latency_ms=15000.0,
            mean_total_tokens=500.0,
        )
        # Cell C: Quality=0.95, Latency=20000, Tokens=600 (Higher quality, higher latency - Trade-off with A)
        cell_c = TaskEvaluationAggregate(
            id=uuid.uuid4(),
            task_id=uuid.uuid4(),
            condition_id="GROUP_C",
            aggregation_status="COMPLETE",
            pareto_eligible=True,
            mean_quality=0.95,
            mean_latency_ms=20000.0,
            mean_total_tokens=600.0,
        )
        # Cell D: Ineligible (PARTIAL, missing tokens)
        cell_d = TaskEvaluationAggregate(
            id=uuid.uuid4(),
            task_id=uuid.uuid4(),
            condition_id="GROUP_A",
            aggregation_status="PARTIAL",
            pareto_eligible=False,
            mean_quality=0.99,
            mean_latency_ms=5000.0,
            mean_total_tokens=None,
        )

        # Dominance checks
        a_dom_b, available_ab = evaluate_cell_pareto_dominance(cell_a, cell_b)
        assert available_ab is True
        assert a_dom_b is True

        b_dom_a, _ = evaluate_cell_pareto_dominance(cell_b, cell_a)
        assert b_dom_a is False

        a_dom_c, available_ac = evaluate_cell_pareto_dominance(cell_a, cell_c)
        assert available_ac is True
        assert a_dom_c is False  # A does not dominate C

        c_dom_a, _ = evaluate_cell_pareto_dominance(cell_c, cell_a)
        assert c_dom_a is False  # C does not dominate A (trade-off!)

        # Ineligible comparison
        d_dom_a, available_da = evaluate_cell_pareto_dominance(cell_d, cell_a)
        assert available_da is False
        assert d_dom_a is False

        # Frontier extraction: should contain Cell A and Cell C
        frontier = find_pareto_frontier([cell_a, cell_b, cell_c, cell_d])
        frontier_ids = {item.id for item in frontier}
        assert frontier_ids == {cell_a.id, cell_c.id}

    def test_aggregate_upsert_idempotence(
        self, test_db_session: Session, task_and_condition: Tuple[Task, ExperimentalCondition]
    ):
        """Verify calling aggregate_task_condition multiple times updates existing record idempotently."""
        task, condition = task_and_condition
        t0 = datetime.now(timezone.utc)

        run1 = ExperimentalRun(
            task_id=task.id,
            condition_id=condition.id,
            run_number=1,
            status="COMPLETED",
            started_at=t0,
            completed_at=t0 + timedelta(milliseconds=10000),
        )
        test_db_session.add(run1)
        test_db_session.flush()
        pm1 = PerformanceMeasurement(run_id=run1.id, wall_clock_ms=10000, total_tokens=200)
        test_db_session.add(pm1)
        persist_evaluation_result(test_db_session, run1.id, "AUTOMATED", rubric_quality_score=0.80, task_success=True)

        # First aggregation
        agg1 = aggregate_task_condition(test_db_session, task.id, condition.id, scheduled_repetitions=3)
        agg_id1 = agg1.id
        assert agg1.observed_repetitions == 1

        # Add second run and re-aggregate
        run2 = ExperimentalRun(
            task_id=task.id,
            condition_id=condition.id,
            run_number=2,
            status="COMPLETED",
            started_at=t0,
            completed_at=t0 + timedelta(milliseconds=12000),
        )
        test_db_session.add(run2)
        test_db_session.flush()
        pm2 = PerformanceMeasurement(run_id=run2.id, wall_clock_ms=12000, total_tokens=300)
        test_db_session.add(pm2)
        persist_evaluation_result(test_db_session, run2.id, "AUTOMATED", rubric_quality_score=0.90, task_success=True)

        agg2 = aggregate_task_condition(test_db_session, task.id, condition.id, scheduled_repetitions=3)
        assert agg2.id == agg_id1  # Same row updated!
        assert agg2.observed_repetitions == 2
        assert agg2.successful_evaluations_count == 2
        assert agg2.mean_quality == 0.85

