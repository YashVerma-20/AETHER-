"""AETHER Phase 7.4 Execution Feedback Integration Test Suite.

Verifies the complete closed loop: Evaluate -> Remember -> Adapt -> Collaborate -> Evaluate
Enforces all Seven Mandatory Historical Eligibility Gates, snapshot isolation,
prequential chronology, idempotency, collaboration telemetry, retry preservation,
and transaction rollback safety under test database isolation.
"""

import uuid
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Optional
from unittest.mock import patch, MagicMock

import pytest
from sqlalchemy.orm import Session
from starlette.testclient import TestClient

from backend.evaluation.historical_worker import (
    EligibilityGate,
    HistoricalUpdateStatus,
    TIMEOUT_CEILING_MS,
    apply_historical_update,
)
from backend.evaluation.feedback_integration import (
    ExecutionFeedback,
    FeedbackStatus,
    FeedbackValidationResult,
    FeedbackIntegrationResult,
    collect_execution_feedback,
    validate_execution_feedback,
    integrate_execution_feedback,
    ExecutionFeedbackIntegrator,
)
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
from backend.routing.adaptive_selector import (
    GroupCAdaptiveSelector,
    select_team_adaptively,
    retrieve_authoritative_evidence_pool,
    sample_cost_posterior_mean,
)
from backend.routing.schemas import TaskAnalysisResult


def _create_test_condition(db: Session, condition_id: str) -> ExperimentalCondition:
    cond = db.query(ExperimentalCondition).filter_by(id=condition_id).one_or_none()
    if not cond:
        cond = ExperimentalCondition(
            id=condition_id,
            name=f"Condition {condition_id}",
            description=f"Test condition {condition_id}",
            historical_memory_enabled=(condition_id == "GROUP_C"),
            selection_policy="HISTORY_INFORMED_ADAPTIVE" if condition_id == "GROUP_C" else "STATIC",
        )
        db.add(cond)
        db.flush()
    return cond


def _create_test_task(
    db: Session,
    task_key: str,
    category: str = "RESEARCH",
    complexity: int = 1,
    split: str = "CALIBRATION",
) -> Task:
    task = db.query(Task).filter_by(task_key=task_key).one_or_none()
    if not task:
        task = Task(
            id=uuid.uuid4(),
            task_key=task_key,
            title=f"Test Task {task_key}",
            prompt="Analyze the comparative latency and token performance of multi-agent workflows.",
            category=category,
            complexity_level=complexity,
            protocol_split=split,
            deterministic_constraints={"max_words": 500},
        )
        db.add(task)
        db.flush()
    return task


def _create_test_run(
    db: Session,
    task: Task,
    condition_id: str = "GROUP_C",
    run_number: int = 1,
    status: str = "COMPLETED",
    duration_ms: int = 35000,
) -> ExperimentalRun:
    _create_test_condition(db, condition_id)
    now = datetime.now(timezone.utc)
    started = now - timedelta(milliseconds=duration_ms)
    run = ExperimentalRun(
        id=uuid.uuid4(),
        task_id=task.id,
        condition_id=condition_id,
        run_number=run_number,
        status=status,
        model_id="qwen2.5:7b",
        model_quantization="Q4_K_M",
        context_window=4096,
        temperature=0.2,
        final_output="Comprehensive analysis deliverable verified by reviewer.",
        started_at=started,
        completed_at=now,
    )
    db.add(run)
    db.flush()
    return run


def _create_test_agents_and_decision(
    db: Session,
    run: ExperimentalRun,
    topology: List[str] = ["Researcher", "Analyst", "Writer", "Reviewer"],
    prompt_tokens: int = 400,
    completion_tokens: int = 200,
) -> None:
    # 1. Decision
    decision = TeamSelectionDecision(
        id=uuid.uuid4(),
        run_id=run.id,
        task_id=run.task_id,
        condition_id=run.condition_id,
        selected_topology=topology,
        candidate_topologies=[topology],
        confidence_score=0.95,
        created_at=datetime.now(timezone.utc),
    )
    db.add(decision)

    # 2. Agent Execution Records
    for idx, agent in enumerate(topology, 1):
        rec = AgentExecutionRecord(
            id=uuid.uuid4(),
            run_id=run.id,
            agent_name=agent,
            execution_order=idx,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            latency_ms=8000,
            status="COMPLETED",
            created_at=datetime.now(timezone.utc),
        )
        db.add(rec)
    db.flush()


def _create_test_evaluation(
    db: Session,
    run: ExperimentalRun,
    evaluator_type: str = "AUTOMATED",
    status: str = "SUCCESS",
    task_success: bool = True,
    quality_score: float = 0.85,
) -> EvaluationResult:
    eval_res = EvaluationResult(
        id=uuid.uuid4(),
        run_id=run.id,
        evaluator_type=evaluator_type,
        evaluation_sequence=1,
        rubric_version="v1.0",
        evaluator_id="REVIEWER_AGENT",
        rubric_quality_score=quality_score,
        rubric_correctness=quality_score,
        rubric_completeness=quality_score,
        rubric_coherence=quality_score,
        rubric_relevance=quality_score,
        constraint_success=True,
        constraint_score=1.0,
        pipeline_completion=True,
        task_success=task_success,
        task_success_reason="ALL_CRITERIA_SATISFIED" if task_success else "QUALITY_BELOW_THRESHOLD",
        status=status,
        telemetry_snapshot={
            "wall_clock_ms": 35000,
            "total_tokens": 2400,
            "prompt_tokens": 1600,
            "completion_tokens": 800,
        },
        created_at=datetime.now(timezone.utc),
    )
    db.add(eval_res)
    db.flush()
    return eval_res


class TestExecutionFeedbackIntegration:
    """Targeted audit tests for Phase 7.4 Execution Feedback Integration."""

    # --------------------------------------------------------------------------
    # 1. Valid Group C Calibration Feedback Admission
    # --------------------------------------------------------------------------
    def test_01_valid_group_c_calibration_feedback_admission(self, test_db_session: Session):
        """Verify that a valid Group C calibration run passing all 7 gates is admitted into historical store."""
        task = _create_test_task(test_db_session, "AETHER-TASK-001", "RESEARCH", 1, "CALIBRATION")
        run = _create_test_run(test_db_session, task, "GROUP_C", 1, "COMPLETED", 32000)
        _create_test_agents_and_decision(test_db_session, run, ["Researcher", "Writer"])
        _create_test_evaluation(test_db_session, run, "AUTOMATED", "SUCCESS", True, 0.88)

        integrator = ExecutionFeedbackIntegrator(test_db_session)
        result = integrator.process_run_feedback(run.id)

        assert result.status == FeedbackStatus.ACCEPTED
        assert result.is_eligible is True
        assert result.record_id is not None
        assert result.sample_count == 1
        assert result.topology_signature == "Researcher->Writer"

        # Verify DB record
        record = test_db_session.query(HistoricalPerformanceRecord).filter_by(id=result.record_id).one()
        assert record.sample_count == 1
        assert str(run.id) in record.source_run_ids
        assert record.mean_quality_score == 0.88
        assert record.success_rate == 100.0

    # --------------------------------------------------------------------------
    # 2. Group A Feedback Rejection
    # --------------------------------------------------------------------------
    def test_02_group_a_feedback_rejection(self, test_db_session: Session):
        """Verify that Group A runs are strictly rejected (Gate 1 violation: GATE_1_CONDITION)."""
        task = _create_test_task(test_db_session, "AETHER-TASK-002", "RESEARCH", 1, "CALIBRATION")
        run = _create_test_run(test_db_session, task, "GROUP_A", 1, "COMPLETED", 30000)
        _create_test_agents_and_decision(test_db_session, run, ["Researcher", "Analyst", "Writer", "Reviewer"])
        _create_test_evaluation(test_db_session, run, "AUTOMATED", "SUCCESS", True, 0.80)

        integrator = ExecutionFeedbackIntegrator(test_db_session)
        result = integrator.process_run_feedback(run.id)

        assert result.status == FeedbackStatus.REJECTED
        assert result.is_eligible is False
        assert result.failed_gate == EligibilityGate.GATE_1_CONDITION.value
        assert "GROUP_A" in result.reason

    # --------------------------------------------------------------------------
    # 3. Group B Feedback Rejection
    # --------------------------------------------------------------------------
    def test_03_group_b_feedback_rejection(self, test_db_session: Session):
        """Verify that Group B runs are strictly rejected (Gate 1 violation: GATE_1_CONDITION)."""
        task = _create_test_task(test_db_session, "AETHER-TASK-003", "ANALYSIS", 2, "CALIBRATION")
        run = _create_test_run(test_db_session, task, "GROUP_B", 1, "COMPLETED", 40000)
        _create_test_agents_and_decision(test_db_session, run, ["Researcher", "Analyst", "Writer"])
        _create_test_evaluation(test_db_session, run, "AUTOMATED", "SUCCESS", True, 0.85)

        integrator = ExecutionFeedbackIntegrator(test_db_session)
        result = integrator.process_run_feedback(run.id)

        assert result.status == FeedbackStatus.REJECTED
        assert result.is_eligible is False
        assert result.failed_gate == EligibilityGate.GATE_1_CONDITION.value
        assert "GROUP_B" in result.reason

    # --------------------------------------------------------------------------
    # 4. Held-out Feedback Rejection
    # --------------------------------------------------------------------------
    def test_04_held_out_feedback_rejection(self, test_db_session: Session):
        """Verify that held-out tasks (41-60) are strictly barred from updating calibration evidence (Gate 2: GATE_2_SPLIT)."""
        task = _create_test_task(test_db_session, "AETHER-TASK-045", "TECHNICAL", 3, "HELD_OUT")
        run = _create_test_run(test_db_session, task, "GROUP_C", 1, "COMPLETED", 35000)
        _create_test_agents_and_decision(test_db_session, run, ["Researcher", "Writer"])
        _create_test_evaluation(test_db_session, run, "AUTOMATED", "SUCCESS", True, 0.90)

        integrator = ExecutionFeedbackIntegrator(test_db_session)
        result = integrator.process_run_feedback(run.id)

        assert result.status == FeedbackStatus.REJECTED
        assert result.is_eligible is False
        assert result.failed_gate == EligibilityGate.GATE_2_SPLIT.value
        assert "HELD_OUT" in result.reason

    # --------------------------------------------------------------------------
    # 5. Custom-Task Feedback Rejection
    # --------------------------------------------------------------------------
    def test_05_custom_task_feedback_rejection(self, test_db_session: Session):
        """Verify that custom tasks (not registered calibration benchmark) are rejected (Gate 2: GATE_2_SPLIT)."""
        task = _create_test_task(test_db_session, "TASK-CUSTOM-999", "GENERAL", 1, "CUSTOM")
        run = _create_test_run(test_db_session, task, "GROUP_C", 1, "COMPLETED", 20000)
        _create_test_agents_and_decision(test_db_session, run, ["Writer"])
        _create_test_evaluation(test_db_session, run, "AUTOMATED", "SUCCESS", True, 0.75)

        integrator = ExecutionFeedbackIntegrator(test_db_session)
        result = integrator.process_run_feedback(run.id)

        assert result.status == FeedbackStatus.REJECTED
        assert result.is_eligible is False
        assert result.failed_gate == EligibilityGate.GATE_2_SPLIT.value
        assert "CUSTOM" in result.reason

    # --------------------------------------------------------------------------
    # 6. Failed Evaluator-Status Rejection
    # --------------------------------------------------------------------------
    def test_06_failed_evaluator_status_rejection(self, test_db_session: Session):
        """Verify that runs with evaluator_status != 'SUCCESS' are rejected (Gate 4: GATE_4_EXECUTION_SUCCESS)."""
        task = _create_test_task(test_db_session, "AETHER-TASK-006", "RESEARCH", 1, "CALIBRATION")
        run = _create_test_run(test_db_session, task, "GROUP_C", 1, "COMPLETED", 25000)
        _create_test_agents_and_decision(test_db_session, run, ["Researcher", "Writer"])
        _create_test_evaluation(test_db_session, run, "AUTOMATED", "FAILED", False, 0.20)

        integrator = ExecutionFeedbackIntegrator(test_db_session)
        result = integrator.process_run_feedback(run.id)

        assert result.status == FeedbackStatus.REJECTED
        assert result.is_eligible is False
        assert result.failed_gate == EligibilityGate.GATE_4_EXECUTION_SUCCESS.value
        assert "evaluator execution failed" in result.reason.lower()

    # --------------------------------------------------------------------------
    # 7. Task Success True and False Admission Under Evaluator SUCCESS
    # --------------------------------------------------------------------------
    def test_07_task_success_true_and_false_admission_under_evaluator_success(self, test_db_session: Session):
        """Verify that under evaluator_status='SUCCESS', both task_success=True and False are admitted (no survivorship bias)."""
        task = _create_test_task(test_db_session, "AETHER-TASK-007", "RESEARCH", 1, "CALIBRATION")

        # Run 1: Successful task
        run1 = _create_test_run(test_db_session, task, "GROUP_C", 1, "COMPLETED", 28000)
        _create_test_agents_and_decision(test_db_session, run1, ["Researcher", "Writer"])
        _create_test_evaluation(test_db_session, run1, "AUTOMATED", "SUCCESS", True, 0.90)

        integrator = ExecutionFeedbackIntegrator(test_db_session)
        res1 = integrator.process_run_feedback(run1.id)
        assert res1.status == FeedbackStatus.ACCEPTED
        assert res1.sample_count == 1

        # Run 2: Failed task (e.g. constraints violated, but evaluator ran successfully)
        run2 = _create_test_run(test_db_session, task, "GROUP_C", 2, "COMPLETED", 30000)
        _create_test_agents_and_decision(test_db_session, run2, ["Researcher", "Writer"])
        _create_test_evaluation(test_db_session, run2, "AUTOMATED", "SUCCESS", False, 0.40)

        res2 = integrator.process_run_feedback(run2.id)
        assert res2.status == FeedbackStatus.ACCEPTED
        assert res2.sample_count == 2

        # Check aggregate stats
        record = test_db_session.query(HistoricalPerformanceRecord).filter_by(id=res2.record_id).one()
        assert record.sample_count == 2
        # Success rate should be 1/2 = 50.0%
        assert record.success_rate == 50.0
        # Mean quality should be (0.90 + 0.40) / 2 = 0.65
        assert abs(record.mean_quality_score - 0.65) < 1e-4

    # --------------------------------------------------------------------------
    # 8. Invalid Telemetry Rejection
    # --------------------------------------------------------------------------
    def test_08_invalid_telemetry_rejection(self, test_db_session: Session):
        """Verify that invalid telemetry (non-positive latency, missing tokens, out-of-range quality) is rejected (Gate 5)."""
        task = _create_test_task(test_db_session, "AETHER-TASK-008", "RESEARCH", 1, "CALIBRATION")

        # A: Non-positive duration
        run_a = _create_test_run(test_db_session, task, "GROUP_C", 1, "COMPLETED", 1000)
        run_a.completed_at = run_a.started_at  # 0 duration
        test_db_session.flush()
        _create_test_agents_and_decision(test_db_session, run_a, ["Writer"])
        _create_test_evaluation(test_db_session, run_a, "AUTOMATED", "SUCCESS", True, 0.80)

        integrator = ExecutionFeedbackIntegrator(test_db_session)
        res_a = integrator.process_run_feedback(run_a.id)
        assert res_a.status == FeedbackStatus.REJECTED
        assert res_a.failed_gate == EligibilityGate.GATE_5_COMPLETE_TELEMETRY.value

        # B: Negative or missing quality score
        run_b = _create_test_run(test_db_session, task, "GROUP_C", 2, "COMPLETED", 20000)
        _create_test_agents_and_decision(test_db_session, run_b, ["Writer"])
        _create_test_evaluation(test_db_session, run_b, "AUTOMATED", "SUCCESS", True, 1.50)  # > 1.0

        res_b = integrator.process_run_feedback(run_b.id)
        assert res_b.status == FeedbackStatus.REJECTED
        assert res_b.failed_gate == EligibilityGate.GATE_5_COMPLETE_TELEMETRY.value

    # --------------------------------------------------------------------------
    # 9. Missing or Invalid Topology Rejection
    # --------------------------------------------------------------------------
    def test_09_missing_or_invalid_topology_rejection(self, test_db_session: Session):
        """Verify that runs lacking an authoritative TeamSelectionDecision topology are rejected (Gate 6)."""
        task = _create_test_task(test_db_session, "AETHER-TASK-009", "RESEARCH", 1, "CALIBRATION")
        run = _create_test_run(test_db_session, task, "GROUP_C", 1, "COMPLETED", 22000)
        # Create agent execution records so tokens exist
        for idx, agent in enumerate(["Researcher", "Writer"], 1):
            rec = AgentExecutionRecord(
                id=uuid.uuid4(),
                run_id=run.id,
                agent_name=agent,
                execution_order=idx,
                prompt_tokens=400,
                completion_tokens=200,
                latency_ms=8000,
                status="COMPLETED",
                created_at=datetime.now(timezone.utc),
            )
            test_db_session.add(rec)
        test_db_session.flush()

        # Deliberately omit decision record
        _create_test_evaluation(test_db_session, run, "AUTOMATED", "SUCCESS", True, 0.85)

        integrator = ExecutionFeedbackIntegrator(test_db_session)
        res = integrator.process_run_feedback(run.id)
        assert res.status == FeedbackStatus.REJECTED
        assert res.failed_gate == EligibilityGate.GATE_6_SOURCE_REFERENCES.value
        assert "topology" in res.reason.lower()

    # --------------------------------------------------------------------------
    # 10. Duplicate-Run Protection
    # --------------------------------------------------------------------------
    def test_10_duplicate_run_protection(self, test_db_session: Session):
        """Verify that a run ID already present in HistoricalPerformanceRecord.source_run_ids is rejected (Gate 7)."""
        task = _create_test_task(test_db_session, "AETHER-TASK-010", "RESEARCH", 1, "CALIBRATION")
        run = _create_test_run(test_db_session, task, "GROUP_C", 1, "COMPLETED", 25000)
        _create_test_agents_and_decision(test_db_session, run, ["Researcher", "Writer"])
        eval_res = _create_test_evaluation(test_db_session, run, "AUTOMATED", "SUCCESS", True, 0.82)

        # First admission
        integrator = ExecutionFeedbackIntegrator(test_db_session)
        res1 = integrator.process_run_feedback(run.id)
        assert res1.status == FeedbackStatus.ACCEPTED

        # Directly validate against Gate 7
        feedback = collect_execution_feedback(
            task=task,
            run=run,
            eval_record=eval_res,
            pipeline_result={"selected_topology": ["Researcher", "Writer"], "execution_status": "COMPLETED"},
            total_wall_clock_ms=25000,
            total_tokens=1200,
            evaluator_type="AUTOMATED",
        )
        val = validate_execution_feedback(test_db_session, feedback)
        assert val.is_eligible_for_history is False
        assert val.failed_gate == EligibilityGate.GATE_7_DUPLICATE_PREVENTION.value

    # --------------------------------------------------------------------------
    # 11. Repeated Feedback Submission Idempotency
    # --------------------------------------------------------------------------
    def test_11_repeated_feedback_submission_idempotency(self, test_db_session: Session):
        """Verify that repeated submission of the exact same feedback packet is idempotent (ALREADY_PROCESSED)."""
        task = _create_test_task(test_db_session, "AETHER-TASK-011", "RESEARCH", 1, "CALIBRATION")
        run = _create_test_run(test_db_session, task, "GROUP_C", 1, "COMPLETED", 31000)
        _create_test_agents_and_decision(test_db_session, run, ["Researcher", "Writer"])
        _create_test_evaluation(test_db_session, run, "AUTOMATED", "SUCCESS", True, 0.87)

        integrator = ExecutionFeedbackIntegrator(test_db_session)
        res1 = integrator.process_run_feedback(run.id)
        assert res1.status == FeedbackStatus.ACCEPTED
        sample_count_1 = res1.sample_count

        # Second submission
        res2 = integrator.process_run_feedback(run.id)
        assert res2.status == FeedbackStatus.ALREADY_PROCESSED
        assert res2.is_eligible is False

        # Verify DB record sample_count was NOT incremented
        rec = test_db_session.query(HistoricalPerformanceRecord).filter_by(id=res1.record_id).one()
        assert rec.sample_count == sample_count_1
        assert rec.source_run_ids.count(str(run.id)) == 1

    # --------------------------------------------------------------------------
    # 12. Missing Evaluation-Result Handling
    # --------------------------------------------------------------------------
    def test_12_missing_evaluation_result_handling(self, test_db_session: Session):
        """Verify that a run lacking an authoritative Phase 5 evaluation result is rejected cleanly."""
        task = _create_test_task(test_db_session, "AETHER-TASK-012", "RESEARCH", 1, "CALIBRATION")
        run = _create_test_run(test_db_session, task, "GROUP_C", 1, "COMPLETED", 20000)
        _create_test_agents_and_decision(test_db_session, run, ["Researcher", "Writer"])
        # Deliberately do not create EvaluationResult

        integrator = ExecutionFeedbackIntegrator(test_db_session)
        res = integrator.process_run_feedback(run.id)
        assert res.status == FeedbackStatus.REJECTED
        assert res.is_eligible is False
        assert res.failed_gate == EligibilityGate.GATE_4_EXECUTION_SUCCESS.value

    # --------------------------------------------------------------------------
    # 13. Database Transaction Rollback
    # --------------------------------------------------------------------------
    def test_13_database_transaction_rollback(self, test_db_session: Session):
        """Verify that if an unhandled error occurs during historical store update, changes roll back cleanly."""
        task = _create_test_task(test_db_session, "AETHER-TASK-013", "RESEARCH", 1, "CALIBRATION")
        run = _create_test_run(test_db_session, task, "GROUP_C", 1, "COMPLETED", 25000)
        _create_test_agents_and_decision(test_db_session, run, ["Researcher", "Writer"])
        _create_test_evaluation(test_db_session, run, "AUTOMATED", "SUCCESS", True, 0.85)

        integrator = ExecutionFeedbackIntegrator(test_db_session)

        # Mock apply_historical_update to raise an exception
        with patch("backend.evaluation.feedback_integration.apply_historical_update", side_effect=RuntimeError("Simulated DB Disk Failure")):
            res = integrator.process_run_feedback(run.id)

        assert res.status == FeedbackStatus.ERROR
        assert res.is_eligible is False
        assert "Simulated DB Disk Failure" in res.reason

        # Ensure no historical performance record was created or partially updated
        records = test_db_session.query(HistoricalPerformanceRecord).filter_by(
            task_category=task.category,
            complexity_level=task.complexity_level,
            topology_signature="Researcher->Writer",
        ).all()
        assert len(records) == 0

    # --------------------------------------------------------------------------
    # 14. Calibration Snapshot Update Timing
    # --------------------------------------------------------------------------
    def test_14_calibration_snapshot_update_timing(self, test_db_session: Session):
        """Verify that snapshot update timing conforms to chronological prequential protocol."""
        # Task 1 (index 1)
        task1 = _create_test_task(test_db_session, "AETHER-TASK-001", "RESEARCH", 1, "CALIBRATION")
        run1 = _create_test_run(test_db_session, task1, "GROUP_C", 1, "COMPLETED", 22000)
        _create_test_agents_and_decision(test_db_session, run1, ["Researcher", "Writer"])
        _create_test_evaluation(test_db_session, run1, "AUTOMATED", "SUCCESS", True, 0.90)

        # Before Task 1 feedback: snapshot for Task 1 is empty
        selector = GroupCAdaptiveSelector(db_session=test_db_session)
        snap_t1 = selector.retrieve_calibration_snapshot(current_task_id=task1.task_key)
        assert len(snap_t1.records) == 0

        # Integrate Task 1 feedback
        integrator = ExecutionFeedbackIntegrator(test_db_session)
        res1 = integrator.process_run_feedback(run1.id)
        assert res1.status == FeedbackStatus.ACCEPTED

        # Snapshot for Task 1 itself still excludes Task 1 (prequential isolation)
        snap_t1_after = selector.retrieve_calibration_snapshot(current_task_id=task1.task_key)
        assert len(snap_t1_after.records) == 0

        # Task 2 (index 2) sees Task 1's admitted evidence
        task2 = _create_test_task(test_db_session, "AETHER-TASK-002", "RESEARCH", 1, "CALIBRATION")
        snap_t2 = selector.retrieve_calibration_snapshot(current_task_id=task2.task_key)
        assert len(snap_t2.records) == 1
        assert snap_t2.records[0].topology_signature == "Researcher->Writer"
        assert snap_t2.records[0].sample_count == 1

    # --------------------------------------------------------------------------
    # 15. Same-Task Repetition Snapshot Consistency
    # --------------------------------------------------------------------------
    def test_15_same_task_repetition_snapshot_consistency(self, test_db_session: Session):
        """Verify that all repetitions of a calibration task share the exact same pre-task snapshot (no intra-task leakage)."""
        task1 = _create_test_task(test_db_session, "AETHER-TASK-001", "RESEARCH", 1, "CALIBRATION")
        run1 = _create_test_run(test_db_session, task1, "GROUP_C", 1, "COMPLETED", 20000)
        _create_test_agents_and_decision(test_db_session, run1, ["Researcher", "Writer"])
        _create_test_evaluation(test_db_session, run1, "AUTOMATED", "SUCCESS", True, 0.92)

        integrator = ExecutionFeedbackIntegrator(test_db_session)
        integrator.process_run_feedback(run1.id)

        task2 = _create_test_task(test_db_session, "AETHER-TASK-002", "RESEARCH", 1, "CALIBRATION")
        selector = GroupCAdaptiveSelector(db_session=test_db_session)

        # Repetition 1 of Task 2
        snap_rep1 = selector.retrieve_calibration_snapshot(current_task_id=task2.task_key)
        # Repetition 2 of Task 2
        snap_rep2 = selector.retrieve_calibration_snapshot(current_task_id=task2.task_key)
        # Repetition 3 of Task 2
        snap_rep3 = selector.retrieve_calibration_snapshot(current_task_id=task2.task_key)

        assert snap_rep1.watermark == snap_rep2.watermark == snap_rep3.watermark == 1
        assert snap_rep1.fingerprint == snap_rep2.fingerprint == snap_rep3.fingerprint
        assert len(snap_rep1.records) == 1
        assert snap_rep1.records[0].sample_count == 1  # Only Task 1

        # Now all 3 repetitions of Task 2 complete and integrate feedback
        for r_num in [1, 2, 3]:
            r_run = _create_test_run(test_db_session, task2, "GROUP_C", r_num, "COMPLETED", 22000)
            _create_test_agents_and_decision(test_db_session, r_run, ["Researcher", "Writer"])
            _create_test_evaluation(test_db_session, r_run, "AUTOMATED", "SUCCESS", True, 0.85)
            fb_res = integrator.process_run_feedback(r_run.id)
            assert fb_res.status == FeedbackStatus.ACCEPTED

        # Task 3 (index 3) now sees evidence from both Task 1 and Task 2
        task3 = _create_test_task(test_db_session, "AETHER-TASK-003", "RESEARCH", 1, "CALIBRATION")
        snap_task3 = selector.retrieve_calibration_snapshot(current_task_id=task3.task_key)
        assert len(snap_task3.records) == 1
        assert snap_task3.records[0].sample_count == 4  # 1 from Task 1 + 3 from Task 2

    # --------------------------------------------------------------------------
    # 16. Held-Out Frozen Snapshot Integrity
    # --------------------------------------------------------------------------
    def test_16_held_out_frozen_snapshot_integrity(self, test_db_session: Session):
        """Verify that all held-out tasks receive the exact same frozen calibration snapshot S_40."""
        # Populate calibration task 1
        task1 = _create_test_task(test_db_session, "AETHER-TASK-001", "RESEARCH", 1, "CALIBRATION")
        run1 = _create_test_run(test_db_session, task1, "GROUP_C", 1, "COMPLETED", 22000)
        _create_test_agents_and_decision(test_db_session, run1, ["Researcher", "Writer"])
        _create_test_evaluation(test_db_session, run1, "AUTOMATED", "SUCCESS", True, 0.89)
        integrator = ExecutionFeedbackIntegrator(test_db_session)
        integrator.process_run_feedback(run1.id)

        selector = GroupCAdaptiveSelector(db_session=test_db_session)

        # Held-out task 41 and task 50
        task_h41 = _create_test_task(test_db_session, "AETHER-TASK-041", "TECHNICAL", 2, "HELD_OUT")
        task_h50 = _create_test_task(test_db_session, "AETHER-TASK-050", "ANALYSIS", 3, "HELD_OUT")

        snap_41 = selector.retrieve_calibration_snapshot(current_task_id=task_h41.task_key)
        snap_50 = selector.retrieve_calibration_snapshot(current_task_id=task_h50.task_key)

        assert snap_41.is_frozen is True
        assert snap_50.is_frozen is True
        assert snap_41.fingerprint == snap_50.fingerprint

    # --------------------------------------------------------------------------
    # 17. Partial Token Measurement Preservation
    # --------------------------------------------------------------------------
    def test_17_partial_token_measurement_preservation(self, test_db_session: Session):
        """Verify that partial token measurements are marked PARTIAL and cannot be claimed as complete M-06."""
        task = _create_test_task(test_db_session, "AETHER-TASK-017", "RESEARCH", 1, "CALIBRATION")
        run = _create_test_run(test_db_session, task, "GROUP_C", 1, "COMPLETED", 25000)
        eval_res = _create_test_evaluation(test_db_session, run, "AUTOMATED", "SUCCESS", True, 0.85)

        feedback = collect_execution_feedback(
            task=task,
            run=run,
            eval_record=eval_res,
            pipeline_result={"selected_topology": ["Researcher", "Writer"], "execution_status": "COMPLETED"},
            total_wall_clock_ms=25000,
            total_tokens=400,
            reported_prompt_tokens=400,
            reported_completion_tokens=None,  # Missing completion tokens!
            workflow_token_status="PARTIAL",
            workflow_p_status="COMPLETE",
            workflow_c_status="UNMEASURED",
            known_tokens_subtotal=400,
            evaluator_type="AUTOMATED",
        )

        assert feedback.token_measurement_status == "PARTIAL"
        assert feedback.known_tokens_subtotal == 400

        # Under Phase 7.4.2 metric-specific admission:
        # Partial tokens do NOT disqualify valid run, latency, and success evidence,
        # but are strictly excluded from contributing to Metric M-06.
        val = validate_execution_feedback(test_db_session, feedback)
        assert val.is_eligible_for_history is True
        assert val.validation_details["is_token_eligible_for_m06"] is False
        assert val.validation_details["token_measurement_status"] == "PARTIAL"

    # --------------------------------------------------------------------------
    # 18. Collaboration Trace Preservation
    # --------------------------------------------------------------------------
    def test_18_collaboration_trace_preservation(self, test_db_session: Session):
        """Verify that collaboration handoffs, statuses, and validation warnings are preserved in feedback."""
        task = _create_test_task(test_db_session, "AETHER-TASK-018", "ANALYSIS", 2, "CALIBRATION")
        run = _create_test_run(test_db_session, task, "GROUP_C", 1, "COMPLETED", 30000)

        collab_traces = [
            {
                "handoff_order": 1,
                "source_agent": "Researcher",
                "destination_agent": "Analyst",
                "status": "ACCEPTED",
                "is_valid": True,
                "validation_warnings": ["Minor format deviation"],
            },
            {
                "handoff_order": 2,
                "source_agent": "Analyst",
                "destination_agent": "Writer",
                "status": "ACCEPTED",
                "is_valid": True,
                "validation_warnings": [],
            },
            {
                "handoff_order": 3,
                "source_agent": "Writer",
                "destination_agent": "Reviewer",
                "status": "EXCLUDED",
                "is_valid": False,
                "exclusion_reason": "Reviewer not selected in topology",
            },
        ]

        feedback = collect_execution_feedback(
            task=task,
            run=run,
            pipeline_result={
                "selected_topology": ["Researcher", "Analyst", "Writer"],
                "completed_agents": ["Researcher", "Analyst", "Writer"],
                "execution_status": "COMPLETED",
                "collaboration_traces": collab_traces,
            },
            total_wall_clock_ms=30000,
            total_tokens=1800,
        )

        assert feedback.total_handoffs == 3
        assert feedback.accepted_handoffs_count == 2
        assert feedback.excluded_agents_count == 1
        assert "Minor format deviation" in feedback.validation_warnings

    # --------------------------------------------------------------------------
    # 19. Retry and Recovery Trace Preservation
    # --------------------------------------------------------------------------
    def test_19_retry_and_recovery_trace_preservation(self, test_db_session: Session):
        """Verify that physical attempt counts, recovered nodes, and retry exhaustion are captured."""
        task = _create_test_task(test_db_session, "AETHER-TASK-019", "RESEARCH", 1, "CALIBRATION")
        run = _create_test_run(test_db_session, task, "GROUP_C", 1, "COMPLETED", 34000)

        node_traces = [
            {
                "agent_name": "Researcher",
                "execution_order": 1,
                "status": "COMPLETED",
                "attempts_count": 2,
                "recovered": True,
                "failure_category": "TRANSIENT_VALIDATION_ERROR",
            },
            {
                "agent_name": "Writer",
                "execution_order": 2,
                "status": "COMPLETED",
                "attempts_count": 1,
                "recovered": False,
            },
        ]

        feedback = collect_execution_feedback(
            task=task,
            run=run,
            pipeline_result={
                "selected_topology": ["Researcher", "Writer"],
                "completed_agents": ["Researcher", "Writer"],
                "execution_status": "COMPLETED",
                "node_traces": node_traces,
            },
            total_wall_clock_ms=34000,
            total_tokens=1500,
        )

        assert feedback.total_attempts == 3
        assert feedback.recovered_attempts == 1
        assert feedback.failed_attempts == 0
        assert feedback.has_exhausted_retries is False

    # --------------------------------------------------------------------------
    # 20. End-to-End Feedback Integration via Task Execution Route
    # --------------------------------------------------------------------------
    def test_20_end_to_end_feedback_integration_isolated(self, test_client: TestClient, test_db_session: Session):
        """Verify end-to-end task execution route completes feedback integration for Group C calibration."""
        _create_test_condition(test_db_session, "GROUP_C")
        batch = ExperimentBatch(
            id=uuid.uuid4(),
            name="Batch Phase 7.4 E2E",
            status="OPEN",
            audit_metadata={"condition_id": "GROUP_C", "domain": "RESEARCH", "protocol_split": "CALIBRATION"},
        )
        test_db_session.add(batch)
        test_db_session.flush()

        task = _create_test_task(test_db_session, "AETHER-TASK-001", "RESEARCH", 1, "CALIBRATION")

        # Mock BaselineWorkflow / dynamic workflow to avoid live inference
        mock_output = {
            "task_id": str(task.id),
            "run_id": None,  # Will be populated
            "condition_id": "GROUP_C",
            "selected_topology": ["Researcher", "Writer"],
            "completed_agents": ["Researcher", "Writer"],
            "status": "COMPLETED",
            "execution_status": "COMPLETED",
            "final_output": "Verified research deliverable.",
            "reviewer_output": {
                "passed": True,
                "rubric_assessment": {
                    "correctness_score": 1.0,
                    "completeness_score": 1.0,
                    "coherence_score": 1.0,
                    "relevance_score": 1.0,
                },
            },
            "node_traces": [
                {
                    "agent_name": "Researcher",
                    "execution_order": 1,
                    "status": "COMPLETED",
                    "latency_ms": 10000,
                    "prompt_tokens": 400,
                    "completion_tokens": 200,
                    "prompt_tokens_status": "COMPLETE",
                    "completion_tokens_status": "COMPLETE",
                    "token_measurement_status": "COMPLETE",
                    "known_tokens_subtotal": 600,
                    "attempts_count": 1,
                },
                {
                    "agent_name": "Writer",
                    "execution_order": 2,
                    "status": "COMPLETED",
                    "latency_ms": 12000,
                    "prompt_tokens": 600,
                    "completion_tokens": 300,
                    "prompt_tokens_status": "COMPLETE",
                    "completion_tokens_status": "COMPLETE",
                    "token_measurement_status": "COMPLETE",
                    "known_tokens_subtotal": 900,
                    "attempts_count": 1,
                },
            ],
            "collaboration_traces": [
                {
                    "handoff_order": 1,
                    "source_agent": "Researcher",
                    "destination_agent": "Writer",
                    "status": "ACCEPTED",
                    "is_valid": True,
                    "validation_warnings": [],
                }
            ],
        }

        with patch("backend.routes.tasks.DynamicWorkflow") as mock_dw_cls:
            mock_dw_instance = MagicMock()
            def mock_run(**kwargs):
                out = dict(mock_output)
                out["run_id"] = kwargs.get("run_id")
                out["task_id"] = kwargs.get("task_id")
                return out
            mock_dw_instance.run.side_effect = mock_run
            mock_dw_cls.return_value = mock_dw_instance

            # Repetition 1: Should be held at repetition barrier (PENDING_BARRIER)
            resp1 = test_client.post(
                "/api/tasks/execute",
                json={
                    "prompt": "Investigate dynamic orchestration feedback integration.",
                    "task_key": task.task_key,
                    "condition_id": "GROUP_C",
                    "execution_mode": "CONTROLLED",
                    "batch_id": str(batch.id),
                    "persist_to_db": True,
                },
            )
            assert resp1.status_code == 200, f"Error: {resp1.text}"
            data1 = resp1.json()
            assert data1["status"] == "COMPLETED"
            hist1 = data1.get("historical_update")
            assert hist1 is not None
            assert hist1["status"] == "PENDING_BARRIER"
            assert hist1["sample_count"] is None
            assert test_db_session.query(HistoricalPerformanceRecord).count() == 0

            # Repetition 2: Still held at repetition barrier
            resp2 = test_client.post(
                "/api/tasks/execute",
                json={
                    "prompt": "Investigate dynamic orchestration feedback integration.",
                    "task_key": task.task_key,
                    "condition_id": "GROUP_C",
                    "execution_mode": "CONTROLLED",
                    "batch_id": str(batch.id),
                    "persist_to_db": True,
                },
            )
            assert resp2.status_code == 200, f"Error: {resp2.text}"
            data2 = resp2.json()
            assert data2["status"] == "COMPLETED"
            hist2 = data2.get("historical_update")
            assert hist2 is not None
            assert hist2["status"] == "PENDING_BARRIER"
            assert test_db_session.query(HistoricalPerformanceRecord).count() == 0

            # Repetition 3: Barrier satisfied! Exactly 3 repetitions admitted
            resp3 = test_client.post(
                "/api/tasks/execute",
                json={
                    "prompt": "Investigate dynamic orchestration feedback integration.",
                    "task_key": task.task_key,
                    "condition_id": "GROUP_C",
                    "execution_mode": "CONTROLLED",
                    "batch_id": str(batch.id),
                    "persist_to_db": True,
                },
            )
            assert resp3.status_code == 200, f"Error: {resp3.text}"
            data3 = resp3.json()
            assert data3["status"] == "COMPLETED"
            hist3 = data3.get("historical_update")
            assert hist3 is not None
            assert hist3["status"] == "ACCEPTED"
            assert hist3["sample_count"] == 3

            records = test_db_session.query(HistoricalPerformanceRecord).all()
            assert len(records) == 1
            assert records[0].sample_count == 3
            assert len(records[0].source_run_ids) == 3

    # ==========================================================================
    # Phase 7.4.2 Audit Tests: Metric-Specific Admission & Exact Repetition Barrier
    # ==========================================================================

    # --------------------------------------------------------------------------
    # 21. Complete token measurements admit all eligible metrics
    # --------------------------------------------------------------------------
    def test_21_complete_token_measurements_admit_all_metrics(self, test_db_session: Session):
        """Verify complete token measurements admit TSR, quality, latency, and tokens (M-06)."""
        task = _create_test_task(test_db_session, "AETHER-TASK-001", "RESEARCH", 1, "CALIBRATION")
        runs = []
        for r_num in [1, 2, 3]:
            r = _create_test_run(test_db_session, task, "GROUP_C", r_num, "COMPLETED", 15000)
            _create_test_agents_and_decision(test_db_session, r, ["Researcher", "Writer"], prompt_tokens=400, completion_tokens=200)
            _create_test_evaluation(test_db_session, r, "AUTOMATED", "SUCCESS", True, 0.90)
            runs.append(r)

        integrator = ExecutionFeedbackIntegrator(test_db_session)
        res = integrator.process_run_feedback(runs[-1].id, enforce_repetition_barrier=True)

        assert res.status == FeedbackStatus.ACCEPTED
        rec = test_db_session.query(HistoricalPerformanceRecord).filter_by(id=res.record_id).one()
        assert rec.sample_count == 3
        assert rec.success_rate == 100.0
        assert rec.mean_quality_score == 0.90
        assert rec.mean_wall_clock_ms == 15000.0
        assert rec.mean_tokens == 1200.0  # (400+200)*2

    # --------------------------------------------------------------------------
    # 22. Partial token measurements preserve success and latency, excluding token cost
    # --------------------------------------------------------------------------
    def test_22_partial_token_measurements_preserve_success_and_latency_excluding_tokens(self, test_db_session: Session):
        """Verify partial tokens preserve valid success and latency evidence while excluding incomplete token observations."""
        task = _create_test_task(test_db_session, "AETHER-TASK-001", "RESEARCH", 1, "CALIBRATION")
        runs = []
        for r_num in [1, 2, 3]:
            r = _create_test_run(test_db_session, task, "GROUP_C", r_num, "COMPLETED", 16000)
            # Create agents with partial tokens (completion_tokens=None)
            decision = TeamSelectionDecision(
                id=uuid.uuid4(),
                run_id=r.id,
                task_id=r.task_id,
                condition_id=r.condition_id,
                selected_topology=["Researcher", "Writer"],
                candidate_topologies=[["Researcher", "Writer"]],
                confidence_score=0.95,
                created_at=datetime.now(timezone.utc),
            )
            test_db_session.add(decision)
            for idx, agent in enumerate(["Researcher", "Writer"], 1):
                rec_agent = AgentExecutionRecord(
                    id=uuid.uuid4(),
                    run_id=r.id,
                    agent_name=agent,
                    execution_order=idx,
                    prompt_tokens=400,
                    completion_tokens=None,  # Incomplete / partial!
                    latency_ms=8000,
                    status="COMPLETED",
                    created_at=datetime.now(timezone.utc),
                )
                test_db_session.add(rec_agent)
            test_db_session.flush()

            eval_res = _create_test_evaluation(test_db_session, r, "AUTOMATED", "SUCCESS", True, 0.88)
            # Record partial telemetry status
            eval_res.telemetry_snapshot = {
                "wall_clock_ms": 16000,
                "total_tokens": 400,
                "token_measurement_status": "PARTIAL",
                "known_tokens_subtotal": 400,
            }
            test_db_session.flush()
            runs.append(r)

        integrator = ExecutionFeedbackIntegrator(test_db_session)
        res = integrator.process_run_feedback(runs[-1].id, enforce_repetition_barrier=True)

        assert res.status == FeedbackStatus.ACCEPTED
        rec = test_db_session.query(HistoricalPerformanceRecord).filter_by(id=res.record_id).one()
        assert rec.sample_count == 3
        assert rec.success_rate == 100.0
        assert rec.mean_quality_score == 0.88
        assert rec.mean_wall_clock_ms == 16000.0
        # Partial tokens are strictly excluded from mean_tokens!
        assert rec.mean_tokens is None

    # --------------------------------------------------------------------------
    # 23. Completely missing token measurements preserve success and latency
    # --------------------------------------------------------------------------
    def test_23_completely_missing_token_measurements_preserve_success_and_latency(self, test_db_session: Session):
        """Verify unmeasured tokens preserve valid success and latency evidence with mean_tokens=None."""
        task = _create_test_task(test_db_session, "AETHER-TASK-001", "RESEARCH", 1, "CALIBRATION")
        runs = []
        for r_num in [1, 2, 3]:
            r = _create_test_run(test_db_session, task, "GROUP_C", r_num, "COMPLETED", 14000)
            decision = TeamSelectionDecision(
                id=uuid.uuid4(),
                run_id=r.id,
                task_id=r.task_id,
                condition_id=r.condition_id,
                selected_topology=["Researcher", "Writer"],
                candidate_topologies=[["Researcher", "Writer"]],
                confidence_score=0.95,
                created_at=datetime.now(timezone.utc),
            )
            test_db_session.add(decision)
            for idx, agent in enumerate(["Researcher", "Writer"], 1):
                rec_agent = AgentExecutionRecord(
                    id=uuid.uuid4(),
                    run_id=r.id,
                    agent_name=agent,
                    execution_order=idx,
                    prompt_tokens=None,  # Completely unmeasured!
                    completion_tokens=None,
                    latency_ms=7000,
                    status="COMPLETED",
                    created_at=datetime.now(timezone.utc),
                )
                test_db_session.add(rec_agent)
            test_db_session.flush()

            eval_res = _create_test_evaluation(test_db_session, r, "AUTOMATED", "SUCCESS", True, 0.92)
            eval_res.telemetry_snapshot = {
                "wall_clock_ms": 14000,
                "total_tokens": None,
                "token_measurement_status": "UNMEASURED",
            }
            test_db_session.flush()
            runs.append(r)

        integrator = ExecutionFeedbackIntegrator(test_db_session)
        res = integrator.process_run_feedback(runs[-1].id, enforce_repetition_barrier=True)

        assert res.status == FeedbackStatus.ACCEPTED
        rec = test_db_session.query(HistoricalPerformanceRecord).filter_by(id=res.record_id).one()
        assert rec.sample_count == 3
        assert rec.success_rate == 100.0
        assert rec.mean_quality_score == 0.92
        assert rec.mean_wall_clock_ms == 14000.0
        assert rec.mean_tokens is None

    # --------------------------------------------------------------------------
    # 24. Bayesian selector does not interpret missing token measurements as zero
    # --------------------------------------------------------------------------
    def test_24_bayesian_selector_does_not_interpret_missing_tokens_as_zero(self):
        """Verify sample_cost_posterior_mean uses unobserved prior (1500.0) when mean_tokens is None, never zero."""
        import numpy as np
        rng = np.random.default_rng(42)

        # Draw cost sample when mean is None
        sample_missing = sample_cost_posterior_mean(
            mean=None,
            std=None,
            sample_count=3,
            rng=rng,
            default_mean=1500.0,
        )
        assert sample_missing > 0.0
        # Expected value is exp(mu_ln + sigma^2/2) == default_mean (1500.0)
        assert abs(sample_missing - 1500.0) < 500.0
        assert sample_missing != 0.0

    # --------------------------------------------------------------------------
    # 25. Two repetitions remain pending at barrier
    # --------------------------------------------------------------------------
    def test_25_two_repetitions_remain_pending_at_barrier(self, test_db_session: Session):
        """Verify that 2 completed repetitions remain PENDING_BARRIER with zero store updates."""
        task = _create_test_task(test_db_session, "AETHER-TASK-001", "RESEARCH", 1, "CALIBRATION")
        run1 = _create_test_run(test_db_session, task, "GROUP_C", 1, "COMPLETED", 15000)
        _create_test_agents_and_decision(test_db_session, run1, ["Researcher", "Writer"])
        _create_test_evaluation(test_db_session, run1, "AUTOMATED", "SUCCESS", True, 0.90)

        run2 = _create_test_run(test_db_session, task, "GROUP_C", 2, "COMPLETED", 16000)
        _create_test_agents_and_decision(test_db_session, run2, ["Researcher", "Writer"])
        _create_test_evaluation(test_db_session, run2, "AUTOMATED", "SUCCESS", True, 0.90)

        integrator = ExecutionFeedbackIntegrator(test_db_session)
        res = integrator.process_run_feedback(run2.id, enforce_repetition_barrier=True)

        assert res.status == FeedbackStatus.PENDING_BARRIER
        assert test_db_session.query(HistoricalPerformanceRecord).count() == 0

    # --------------------------------------------------------------------------
    # 26. Exactly three valid repetitions finalize barrier
    # --------------------------------------------------------------------------
    def test_26_exactly_three_valid_repetitions_finalize_barrier(self, test_db_session: Session):
        """Verify exactly three distinct completed runs finalize the barrier."""
        task = _create_test_task(test_db_session, "AETHER-TASK-001", "RESEARCH", 1, "CALIBRATION")
        runs = []
        for r_num in [1, 2, 3]:
            r = _create_test_run(test_db_session, task, "GROUP_C", r_num, "COMPLETED", 15000)
            _create_test_agents_and_decision(test_db_session, r, ["Researcher", "Writer"])
            _create_test_evaluation(test_db_session, r, "AUTOMATED", "SUCCESS", True, 0.90)
            runs.append(r)

        integrator = ExecutionFeedbackIntegrator(test_db_session)
        res = integrator.process_run_feedback(runs[-1].id, enforce_repetition_barrier=True)

        assert res.status == FeedbackStatus.ACCEPTED
        assert res.sample_count == 3
        rec = test_db_session.query(HistoricalPerformanceRecord).one()
        assert len(rec.source_run_ids) == 3

    # --------------------------------------------------------------------------
    # 27. More than three repetitions quarantined and rejected
    # --------------------------------------------------------------------------
    def test_27_more_than_three_repetitions_quarantined_and_rejected(self, test_db_session: Session):
        """Verify repetition overflow (>3 runs) is quarantined and rejected, never silently aggregated."""
        task = _create_test_task(test_db_session, "AETHER-TASK-001", "RESEARCH", 1, "CALIBRATION")
        runs = []
        # Create 4 completed runs
        for r_num in [1, 2, 3, 4]:
            r = _create_test_run(test_db_session, task, "GROUP_C", r_num, "COMPLETED", 15000)
            _create_test_agents_and_decision(test_db_session, r, ["Researcher", "Writer"])
            _create_test_evaluation(test_db_session, r, "AUTOMATED", "SUCCESS", True, 0.90)
            runs.append(r)

        integrator = ExecutionFeedbackIntegrator(test_db_session)
        res = integrator.process_run_feedback(runs[-1].id, enforce_repetition_barrier=True)

        assert res.status == FeedbackStatus.REJECTED
        assert res.failed_gate == "REPETITION_BARRIER_OVERFLOW"
        assert "exceeding the authorized 3-repetition limit" in (res.reason or "")
        # Historical memory must not silently aggregate the overflowed task
        assert test_db_session.query(HistoricalPerformanceRecord).count() == 0

    # --------------------------------------------------------------------------
    # 28. Duplicate run in barrier rejected
    # --------------------------------------------------------------------------
    def test_28_duplicate_run_in_barrier_rejected(self, test_db_session: Session):
        """Verify non-distinct run IDs in barrier cause rejection."""
        task = _create_test_task(test_db_session, "AETHER-TASK-001", "RESEARCH", 1, "CALIBRATION")
        run1 = _create_test_run(test_db_session, task, "GROUP_C", 1, "COMPLETED", 15000)
        _create_test_agents_and_decision(test_db_session, run1, ["Researcher", "Writer"])
        _create_test_evaluation(test_db_session, run1, "AUTOMATED", "SUCCESS", True, 0.90)

        # Admitted first
        integrator = ExecutionFeedbackIntegrator(test_db_session)
        res_first = integrator.process_run_feedback(run1.id, enforce_repetition_barrier=False)
        assert res_first.status == FeedbackStatus.ACCEPTED

        # Resubmitting same run
        res_dup = integrator.process_run_feedback(run1.id, enforce_repetition_barrier=False)
        assert res_dup.status == FeedbackStatus.ALREADY_PROCESSED
        assert res_dup.failed_gate == EligibilityGate.GATE_7_DUPLICATE_PREVENTION.value

    # --------------------------------------------------------------------------
    # 29. Mixed task or condition in barrier rejected
    # --------------------------------------------------------------------------
    def test_29_mixed_task_or_condition_in_barrier_rejected(self, test_db_session: Session):
        """Verify runs with mixed task or condition attribution cannot finalize a batch."""
        task1 = _create_test_task(test_db_session, "AETHER-TASK-001", "RESEARCH", 1, "CALIBRATION")
        task2 = _create_test_task(test_db_session, "AETHER-TASK-002", "RESEARCH", 1, "CALIBRATION")

        # Create feedback pointing to mismatched task
        run = _create_test_run(test_db_session, task1, "GROUP_C", 1, "COMPLETED", 15000)
        _create_test_agents_and_decision(test_db_session, run, ["Researcher", "Writer"])
        eval_res = _create_test_evaluation(test_db_session, run, "AUTOMATED", "SUCCESS", True, 0.90)

        fb_mixed = collect_execution_feedback(
            task=task2,  # Mismatched task!
            run=run,
            pipeline_result={"selected_topology": ["Researcher", "Writer"], "completed_agents": ["Researcher", "Writer"], "execution_status": "COMPLETED"},
            eval_record=eval_res,
            total_wall_clock_ms=15000,
            total_tokens=600,
        )
        val = validate_execution_feedback(test_db_session, fb_mixed)
        assert val.is_eligible_for_history is False
        assert val.failed_gate == EligibilityGate.GATE_6_SOURCE_REFERENCES.value

    # --------------------------------------------------------------------------
    # 30. Failed evaluation blocks barrier finalization
    # --------------------------------------------------------------------------
    def test_30_failed_evaluation_blocks_barrier_finalization(self, test_db_session: Session):
        """Verify any failed evaluation in the 3-repetition batch prevents store finalization."""
        task = _create_test_task(test_db_session, "AETHER-TASK-001", "RESEARCH", 1, "CALIBRATION")

        run1 = _create_test_run(test_db_session, task, "GROUP_C", 1, "COMPLETED", 15000)
        _create_test_agents_and_decision(test_db_session, run1, ["Researcher", "Writer"])
        _create_test_evaluation(test_db_session, run1, "AUTOMATED", "SUCCESS", True, 0.90)

        run2 = _create_test_run(test_db_session, task, "GROUP_C", 2, "COMPLETED", 16000)
        _create_test_agents_and_decision(test_db_session, run2, ["Researcher", "Writer"])
        # Failed evaluator!
        _create_test_evaluation(test_db_session, run2, "AUTOMATED", "FAILED", False, 0.0)

        run3 = _create_test_run(test_db_session, task, "GROUP_C", 3, "COMPLETED", 17000)
        _create_test_agents_and_decision(test_db_session, run3, ["Researcher", "Writer"])
        _create_test_evaluation(test_db_session, run3, "AUTOMATED", "SUCCESS", True, 0.85)

        integrator = ExecutionFeedbackIntegrator(test_db_session)
        res = integrator.process_run_feedback(run3.id, enforce_repetition_barrier=True)

        assert res.status == FeedbackStatus.REJECTED
        assert res.failed_gate == EligibilityGate.GATE_4_EXECUTION_SUCCESS.value
        assert test_db_session.query(HistoricalPerformanceRecord).count() == 0

    # --------------------------------------------------------------------------
    # 31. Task success false admitted under evaluator SUCCESS
    # --------------------------------------------------------------------------
    def test_31_task_success_false_admitted_under_evaluator_success(self, test_db_session: Session):
        """Verify task_success=False under evaluator_status=SUCCESS is admitted with 0% success rate (zero survivorship bias)."""
        task = _create_test_task(test_db_session, "AETHER-TASK-001", "RESEARCH", 1, "CALIBRATION")
        runs = []
        for r_num in [1, 2, 3]:
            r = _create_test_run(test_db_session, task, "GROUP_C", r_num, "COMPLETED", 15000)
            _create_test_agents_and_decision(test_db_session, r, ["Researcher", "Writer"])
            _create_test_evaluation(test_db_session, r, "AUTOMATED", "SUCCESS", False, 0.40)
            runs.append(r)

        integrator = ExecutionFeedbackIntegrator(test_db_session)
        res = integrator.process_run_feedback(runs[-1].id, enforce_repetition_barrier=True)

        assert res.status == FeedbackStatus.ACCEPTED
        rec = test_db_session.query(HistoricalPerformanceRecord).one()
        assert rec.sample_count == 3
        assert rec.success_rate == 0.0

    # --------------------------------------------------------------------------
    # 32. Group A and Group B remain ineligible
    # --------------------------------------------------------------------------
    def test_32_group_a_and_group_b_remain_ineligible(self, test_db_session: Session):
        """Verify Group A and Group B runs are strictly rejected at Gate 1."""
        task = _create_test_task(test_db_session, "AETHER-TASK-001", "RESEARCH", 1, "CALIBRATION")
        run_a = _create_test_run(test_db_session, task, "GROUP_A", 1, "COMPLETED", 15000)
        _create_test_agents_and_decision(test_db_session, run_a, ["Researcher", "Writer"])
        _create_test_evaluation(test_db_session, run_a, "AUTOMATED", "SUCCESS", True, 0.90)

        integrator = ExecutionFeedbackIntegrator(test_db_session)
        res_a = integrator.process_run_feedback(run_a.id, enforce_repetition_barrier=False)
        assert res_a.status == FeedbackStatus.REJECTED
        assert res_a.failed_gate == EligibilityGate.GATE_1_CONDITION.value

        run_b = _create_test_run(test_db_session, task, "GROUP_B", 1, "COMPLETED", 15000)
        _create_test_agents_and_decision(test_db_session, run_b, ["Researcher", "Writer"])
        _create_test_evaluation(test_db_session, run_b, "AUTOMATED", "SUCCESS", True, 0.90)

        res_b = integrator.process_run_feedback(run_b.id, enforce_repetition_barrier=False)
        assert res_b.status == FeedbackStatus.REJECTED
        assert res_b.failed_gate == EligibilityGate.GATE_1_CONDITION.value

    # --------------------------------------------------------------------------
    # 33. Held-out tasks remain ineligible and S40 frozen
    # --------------------------------------------------------------------------
    def test_33_held_out_tasks_remain_ineligible_and_s40_frozen(self, test_db_session: Session):
        """Verify held-out tasks (41-60) are rejected at Gate 2 and leave S40 frozen."""
        task_calib = _create_test_task(test_db_session, "AETHER-TASK-001", "RESEARCH", 1, "CALIBRATION")
        runs = []
        for r_num in [1, 2, 3]:
            r = _create_test_run(test_db_session, task_calib, "GROUP_C", r_num, "COMPLETED", 15000)
            _create_test_agents_and_decision(test_db_session, r, ["Researcher", "Writer"])
            _create_test_evaluation(test_db_session, r, "AUTOMATED", "SUCCESS", True, 0.90)
            runs.append(r)

        integrator = ExecutionFeedbackIntegrator(test_db_session)
        integrator.process_run_feedback(runs[-1].id, enforce_repetition_barrier=True)

        selector = GroupCAdaptiveSelector(db_session=test_db_session)
        task_ho = _create_test_task(test_db_session, "AETHER-TASK-041", "RESEARCH", 1, "HELD_OUT")

        s40_before = selector.retrieve_calibration_snapshot(current_task_id=task_ho.task_key)
        assert s40_before.watermark == 40
        assert s40_before.is_frozen is True
        fp_before = s40_before.fingerprint

        run_ho = _create_test_run(test_db_session, task_ho, "GROUP_C", 1, "COMPLETED", 18000)
        _create_test_agents_and_decision(test_db_session, run_ho, ["Researcher", "Writer"])
        _create_test_evaluation(test_db_session, run_ho, "AUTOMATED", "SUCCESS", True, 0.90)

        res_ho = integrator.process_run_feedback(run_ho.id, enforce_repetition_barrier=False)
        assert res_ho.status == FeedbackStatus.REJECTED
        assert res_ho.failed_gate == EligibilityGate.GATE_2_SPLIT.value

        s40_after = selector.retrieve_calibration_snapshot(current_task_id=task_ho.task_key)
        assert s40_after.fingerprint == fp_before

    # --------------------------------------------------------------------------
    # 34. Missing data is never converted to zero
    # --------------------------------------------------------------------------
    def test_34_missing_data_is_never_converted_to_zero(self, test_db_session: Session):
        """Verify unmeasured prompt/completion tokens remain strictly None and are not coerced to 0."""
        task = _create_test_task(test_db_session, "AETHER-TASK-001", "RESEARCH", 1, "CALIBRATION")
        run = _create_test_run(test_db_session, task, "GROUP_C", 1, "COMPLETED", 15000)
        _create_test_agents_and_decision(test_db_session, run, ["Researcher", "Writer"])
        eval_record = _create_test_evaluation(test_db_session, run, "AUTOMATED", "SUCCESS", True, 0.90)

        fb = collect_execution_feedback(
            task=task,
            run=run,
            pipeline_result={"selected_topology": ["Researcher", "Writer"], "completed_agents": ["Researcher", "Writer"], "execution_status": "COMPLETED"},
            eval_record=eval_record,
            total_wall_clock_ms=15000,
            total_tokens=None,
            reported_prompt_tokens=None,
            reported_completion_tokens=None,
            workflow_token_status="UNMEASURED",
            known_tokens_subtotal=None,
        )
        assert fb.total_tokens is None
        assert fb.prompt_tokens is None
        assert fb.completion_tokens is None
        assert fb.known_tokens_subtotal is None

    # --------------------------------------------------------------------------
    # 35. Repeated feedback submission remains idempotent
    # --------------------------------------------------------------------------
    def test_35_repeated_feedback_submission_remains_idempotent(self, test_db_session: Session):
        """Verify repeated feedback submission returns ALREADY_PROCESSED and preserves record state."""
        task = _create_test_task(test_db_session, "AETHER-TASK-001", "RESEARCH", 1, "CALIBRATION")
        runs = []
        for r_num in [1, 2, 3]:
            r = _create_test_run(test_db_session, task, "GROUP_C", r_num, "COMPLETED", 15000)
            _create_test_agents_and_decision(test_db_session, r, ["Researcher", "Writer"])
            _create_test_evaluation(test_db_session, r, "AUTOMATED", "SUCCESS", True, 0.90)
            runs.append(r)

        integrator = ExecutionFeedbackIntegrator(test_db_session)
        res_initial = integrator.process_run_feedback(runs[-1].id, enforce_repetition_barrier=True)
        assert res_initial.status == FeedbackStatus.ACCEPTED

        rec_before = test_db_session.query(HistoricalPerformanceRecord).one()
        count_before = rec_before.sample_count

        res_repeat = integrator.process_run_feedback(runs[-1].id, enforce_repetition_barrier=False)
        assert res_repeat.status == FeedbackStatus.ALREADY_PROCESSED

        rec_after = test_db_session.query(HistoricalPerformanceRecord).one()
        assert rec_after.sample_count == count_before
        assert rec_after.source_run_ids == rec_before.source_run_ids
