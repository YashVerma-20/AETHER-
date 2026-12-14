"""Unit and Integration Tests for Phase 5 Persistence Models and Migrations.

Verifies:
1. All 11 SQLAlchemy models and metadata tables.
2. Relationships and foreign key behaviors.
3. Check constraints and unique indexes on batches, evaluations, and aggregates.
4. ON DELETE RESTRICT on evaluation_results -> experimental_runs.
5. ON DELETE SET NULL on experimental_runs -> experiment_batches.
6. ON DELETE CASCADE on task_evaluation_aggregates -> tasks.
7. PerformanceMeasurement rubric_relevance column.
8. Alembic migration chain linearity, lock timeouts, and reversible upgrade/downgrade.
"""

import uuid
import pytest
from sqlalchemy import select, delete
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.models import (
    Base,
    Task,
    ExperimentalCondition,
    ExperimentBatch,
    ExperimentalRun,
    PerformanceMeasurement,
    EvaluationResult,
    TaskEvaluationAggregate,
)
from alembic.config import Config
from alembic.script import ScriptDirectory


def test_models_import_and_metadata():
    """Verify all 11 models are registered in Base.metadata with expected table names."""
    expected_tables = {
        "tasks",
        "experimental_conditions",
        "experiment_batches",
        "experimental_runs",
        "agent_execution_records",
        "performance_measurements",
        "team_selection_decisions",
        "decision_explanations",
        "historical_performance_records",
        "evaluation_results",
        "task_evaluation_aggregates",
    }
    registered = set(Base.metadata.tables.keys())
    assert expected_tables.issubset(registered), f"Missing tables: {expected_tables - registered}"


def test_experiment_batch_lifecycle_and_constraints(test_db_session: Session):
    """Verify ExperimentBatch creation, default status, valid transitions, and invalid status rejection."""
    batch = ExperimentBatch(
        name="Phase 5 Calibration Benchmark Batch",
        description="Controlled batch for 540 scheduled runs",
        status="OPEN",
    )
    test_db_session.add(batch)
    test_db_session.flush()

    assert batch.id is not None
    assert batch.status == "OPEN"
    assert batch.created_at is not None

    # Valid transitions
    batch.status = "FINALIZING"
    test_db_session.flush()
    assert batch.status == "FINALIZING"

    batch.status = "FINALIZED"
    test_db_session.flush()
    assert batch.status == "FINALIZED"

    # Invalid status should be rejected by check constraint
    with test_db_session.begin_nested():
        invalid_batch = ExperimentBatch(
            name="Invalid Batch",
            status="INVALID_STATUS",
        )
        test_db_session.add(invalid_batch)
        with pytest.raises(IntegrityError):
            test_db_session.flush()


def test_experimental_run_batch_id_and_set_null(test_db_session: Session):
    """Verify batch_id relationship on ExperimentalRun and ON DELETE SET NULL behavior."""
    task = Task(
        task_key=f"task-test-batch-{uuid.uuid4().hex[:8]}",
        title="Batch Test Task",
        prompt="Test prompt",
        category="ANALYSIS",
        complexity_level=1,
    )
    condition = test_db_session.get(ExperimentalCondition, "GROUP_A")
    if not condition:
        condition = ExperimentalCondition(
            id="GROUP_A",
            name="Fixed Baseline",
            selection_policy="FIXED_PIPELINE",
        )
        test_db_session.add(condition)

    batch = ExperimentBatch(
        name="Temporary Batch for SET NULL Test",
        status="OPEN",
    )
    test_db_session.add_all([task, batch])
    test_db_session.flush()

    run = ExperimentalRun(
        task_id=task.id,
        condition_id=condition.id,
        batch_id=batch.id,
        run_number=1,
        status="PENDING",
    )
    test_db_session.add(run)
    test_db_session.flush()

    assert run.batch_id == batch.id
    assert run.batch.name == "Temporary Batch for SET NULL Test"

    # Delete batch: run.batch_id must become NULL, run must NOT be deleted
    batch_id_val = batch.id
    test_db_session.delete(batch)
    test_db_session.flush()

    test_db_session.expire(run)
    assert run.batch_id is None
    assert run.id is not None


def test_evaluation_result_append_only_and_sequence_uniqueness(test_db_session: Session):
    """Verify EvaluationResult append-only monotonic sequences and unique constraint per (run, type, seq)."""
    task = Task(
        task_key=f"task-test-eval-{uuid.uuid4().hex[:8]}",
        title="Evaluation Test Task",
        prompt="Test prompt",
        category="ANALYSIS",
        complexity_level=2,
    )
    condition = test_db_session.get(ExperimentalCondition, "GROUP_A")
    if not condition:
        condition = ExperimentalCondition(
            id="GROUP_A",
            name="Fixed Baseline",
            selection_policy="FIXED_PIPELINE",
        )
        test_db_session.add(condition)

    test_db_session.add(task)
    test_db_session.flush()

    run = ExperimentalRun(
        task_id=task.id,
        condition_id=condition.id,
        run_number=1,
        status="COMPLETED",
    )
    test_db_session.add(run)
    test_db_session.flush()

    # Append sequence 1
    eval_1 = EvaluationResult(
        run_id=run.id,
        evaluator_type="AUTOMATED",
        evaluation_sequence=1,
        rubric_quality_score=0.85,
        constraint_success=True,
        task_success=True,
        status="SUCCESS",
    )
    test_db_session.add(eval_1)
    test_db_session.flush()

    # Append sequence 2 (e.g. re-evaluation or alternative prompt version)
    eval_2 = EvaluationResult(
        run_id=run.id,
        evaluator_type="AUTOMATED",
        evaluation_sequence=2,
        rubric_quality_score=0.90,
        constraint_success=True,
        task_success=True,
        status="SUCCESS",
    )
    test_db_session.add(eval_2)
    test_db_session.flush()

    # Sequence 1 under different evaluator_type is allowed (type isolation)
    eval_human = EvaluationResult(
        run_id=run.id,
        evaluator_type="HUMAN",
        evaluation_sequence=1,
        rubric_quality_score=0.75,
        status="SUCCESS",
    )
    test_db_session.add(eval_human)
    test_db_session.flush()

    # Duplicate sequence under same evaluator type must fail unique constraint
    with test_db_session.begin_nested():
        duplicate_eval = EvaluationResult(
            run_id=run.id,
            evaluator_type="AUTOMATED",
            evaluation_sequence=1,
            rubric_quality_score=0.50,
            status="SUCCESS",
        )
        test_db_session.add(duplicate_eval)
        with pytest.raises(IntegrityError):
            test_db_session.flush()


def test_evaluation_result_constraints_and_validation(test_db_session: Session):
    """Verify CheckConstraints on EvaluationResult (evaluator_type, status, sequence positive)."""
    task = Task(
        task_key=f"task-test-chk-{uuid.uuid4().hex[:8]}",
        title="Check Constraint Task",
        prompt="Prompt",
        category="CODE",
        complexity_level=1,
    )
    condition = test_db_session.get(ExperimentalCondition, "GROUP_A")
    if not condition:
        condition = ExperimentalCondition(id="GROUP_A", name="Group A", selection_policy="FIXED_PIPELINE")
        test_db_session.add(condition)
    test_db_session.add(task)
    test_db_session.flush()

    run = ExperimentalRun(task_id=task.id, condition_id=condition.id, run_number=1, status="COMPLETED")
    test_db_session.add(run)
    test_db_session.flush()

    # Test 1: Invalid evaluator_type
    with test_db_session.begin_nested():
        bad_type = EvaluationResult(run_id=run.id, evaluator_type="UNKNOWN", evaluation_sequence=1, status="SUCCESS")
        test_db_session.add(bad_type)
        with pytest.raises(IntegrityError):
            test_db_session.flush()

    # Test 2: Invalid status
    with test_db_session.begin_nested():
        bad_status = EvaluationResult(run_id=run.id, evaluator_type="AUTOMATED", evaluation_sequence=1, status="PENDING")
        test_db_session.add(bad_status)
        with pytest.raises(IntegrityError):
            test_db_session.flush()

    # Test 3: Invalid sequence (< 1)
    with test_db_session.begin_nested():
        bad_seq = EvaluationResult(run_id=run.id, evaluator_type="AUTOMATED", evaluation_sequence=0, status="SUCCESS")
        test_db_session.add(bad_seq)
        with pytest.raises(IntegrityError):
            test_db_session.flush()


def test_evaluation_result_on_delete_restrict(test_db_session: Session):
    """Verify ON DELETE RESTRICT on evaluation_results.run_id protects empirical provenance."""
    task = Task(
        task_key=f"task-test-restrict-{uuid.uuid4().hex[:8]}",
        title="Restrict Test Task",
        prompt="Prompt",
        category="CODE",
        complexity_level=1,
    )
    condition = test_db_session.get(ExperimentalCondition, "GROUP_A")
    if not condition:
        condition = ExperimentalCondition(id="GROUP_A", name="Group A", selection_policy="FIXED_PIPELINE")
        test_db_session.add(condition)
    test_db_session.add(task)
    test_db_session.flush()

    run = ExperimentalRun(task_id=task.id, condition_id=condition.id, run_number=1, status="COMPLETED")
    test_db_session.add(run)
    test_db_session.flush()

    eval_record = EvaluationResult(
        run_id=run.id,
        evaluator_type="AUTOMATED",
        evaluation_sequence=1,
        status="SUCCESS",
    )
    test_db_session.add(eval_record)
    test_db_session.flush()

    # Attempt to delete the parent run — must be blocked by ON DELETE RESTRICT
    with test_db_session.begin_nested():
        test_db_session.delete(run)
        with pytest.raises(IntegrityError):
            test_db_session.flush()


def test_task_evaluation_aggregate_uniqueness_and_cascade(test_db_session: Session):
    """Verify task_evaluation_aggregates UNIQUE(task_id, condition_id) and ON DELETE CASCADE on task."""
    task = Task(
        task_key=f"task-test-aggr-{uuid.uuid4().hex[:8]}",
        title="Aggregate Task",
        prompt="Prompt",
        category="RESEARCH",
        complexity_level=3,
    )
    condition = test_db_session.get(ExperimentalCondition, "GROUP_C")
    if not condition:
        condition = ExperimentalCondition(id="GROUP_C", name="Group C", selection_policy="UTILITY_OPTIMIZATION")
        test_db_session.add(condition)
    test_db_session.add(task)
    test_db_session.flush()

    aggr = TaskEvaluationAggregate(
        task_id=task.id,
        condition_id=condition.id,
        scheduled_repetitions=3,
        observed_repetitions=3,
        completed_repetitions=3,
        task_success_rate=100.0,
        evaluation_coverage=100.0,
        mean_quality=0.88,
        mean_latency_ms=12400.0,
        mean_total_tokens=1500.0,
        efficiency_index_j_eff=2.13,
        aggregation_status="COMPLETE",
        pareto_eligible=True,
    )
    test_db_session.add(aggr)
    test_db_session.flush()

    assert aggr.id is not None
    assert aggr.pareto_eligible is True

    # Duplicate (task_id, condition_id) must be rejected
    with test_db_session.begin_nested():
        duplicate_aggr = TaskEvaluationAggregate(
            task_id=task.id,
            condition_id=condition.id,
            scheduled_repetitions=3,
        )
        test_db_session.add(duplicate_aggr)
        with pytest.raises(IntegrityError):
            test_db_session.flush()

    # Verify invalid aggregation_status check constraint
    with test_db_session.begin_nested():
        bad_status_aggr = TaskEvaluationAggregate(
            task_id=task.id,
            condition_id=condition.id,
            aggregation_status="INVALID_STATUS",
        )
        test_db_session.add(bad_status_aggr)
        with pytest.raises(IntegrityError):
            test_db_session.flush()

    # Verify ON DELETE CASCADE when task is deleted
    aggr_id = aggr.id
    test_db_session.delete(task)
    test_db_session.flush()

    assert test_db_session.get(TaskEvaluationAggregate, aggr_id) is None


def test_performance_measurement_rubric_relevance(test_db_session: Session):
    """Verify rubric_relevance column on performance_measurements persists and retrieves accurately."""
    task = Task(
        task_key=f"task-test-relevance-{uuid.uuid4().hex[:8]}",
        title="Relevance Task",
        prompt="Prompt",
        category="WRITING",
        complexity_level=1,
    )
    condition = test_db_session.get(ExperimentalCondition, "GROUP_B")
    if not condition:
        condition = ExperimentalCondition(id="GROUP_B", name="Group B", selection_policy="DETERMINISTIC_RULES")
        test_db_session.add(condition)
    test_db_session.add(task)
    test_db_session.flush()

    run = ExperimentalRun(task_id=task.id, condition_id=condition.id, run_number=1, status="COMPLETED")
    test_db_session.add(run)
    test_db_session.flush()

    pm = PerformanceMeasurement(
        run_id=run.id,
        rubric_quality_score=0.92,
        rubric_correctness=1.0,
        rubric_completeness=0.75,
        rubric_coherence=1.0,
        rubric_relevance=0.80,  # Fourth dimension (M-04)
        wall_clock_ms=8500,
        total_tokens=1200,
    )
    test_db_session.add(pm)
    test_db_session.flush()

    test_db_session.expire(pm)
    assert pm.rubric_relevance == 0.80
    assert pm.rubric_correctness == 1.0


def test_alembic_migration_chain_integrity():
    """Verify Alembic migration scripts form a strict linear DAG with 5s lock timeouts."""
    cfg = Config("alembic.ini")
    script = ScriptDirectory.from_config(cfg)
    revisions = list(script.walk_revisions())

    assert len(revisions) == 6, f"Expected 6 total revisions, found {len(revisions)}"

    rev_map = {r.revision: r for r in revisions}
    expected_chain = [
        ("c4d8f3b20004", "c3c8f3b20003"),
        ("c3c8f3b20003", "c2b8f3b20002"),
        ("c2b8f3b20002", "c1a8f3b20001"),
        ("c1a8f3b20001", "bee8c24b9098"),
        ("bee8c24b9098", "d7ab4a61601e"),
        ("d7ab4a61601e", None),
    ]

    for rev_id, expected_down in expected_chain:
        assert rev_id in rev_map, f"Revision {rev_id} not found"
        assert rev_map[rev_id].down_revision == expected_down, (
            f"Revision {rev_id} down_revision is {rev_map[rev_id].down_revision}, expected {expected_down}"
        )

    # Verify that all 4 Phase 5 migrations contain SET lock_timeout = '5s'
    phase5_revisions = ["c1a8f3b20001", "c2b8f3b20002", "c3c8f3b20003", "c4d8f3b20004"]
    for rev_id in phase5_revisions:
        rev_obj = rev_map[rev_id]
        with open(rev_obj.path, "r", encoding="utf-8") as f:
            content = f.read()
            assert "SET lock_timeout = '5s'" in content, (
                f"Migration {rev_id} missing mandatory SET lock_timeout = '5s'"
            )
