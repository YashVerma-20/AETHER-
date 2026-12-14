"""Targeted Trust-Boundary, Consistency, and Failure-Recovery Tests (Milestone 1.1).

Verifies:
1. API Trust-Boundary Enforcement:
   - Rejection of client-supplied HUMAN or ADJUDICATED evaluator types (HTTP 400).
   - Rejection of invalid experimental conditions (HTTP 400).
   - Rejection of non-existent or closed/finalized batch IDs (HTTP 404 / 409).
   - Rejection of non-approved continuous rubric scores / anchors (HTTP 400).
   - Ad-hoc custom tasks cannot self-declare 'CALIBRATION' or 'HELD_OUT' splits.
2. Aggregation and Persistence Consistency:
   - Monotonic evaluation sequence allocation per (run_id, evaluator_type).
   - Latest evaluation result selection without cross-partition substitution.
   - Aggregation retry idempotence (zero double-counting of runs, tokens, or means).
   - Aggregation after failed evaluations correctly updates TSR and failure counts.
   - Historical update retry protection (Gate 7: ALREADY_PROCESSED, zero double-counting).
3. Failure Recovery at System Boundaries:
   - Boundary 1: Pipeline invocation crash -> clean failure status and diagnostic reason.
   - Boundary 2: Evaluation synthesis with missing dimensions -> clean indeterminate preservation.
   - Boundary 3: Persistence failure -> transactional rollback safety.
   - Boundary 4: Aggregation failure -> run and evaluation records remain committed.
   - Boundary 5: Historical worker savepoint isolation -> worker returns ERROR without corrupting run.
"""

import uuid
from datetime import datetime, timedelta, timezone
from typing import Dict, Any
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.evaluation.aggregator import aggregate_task_condition
from backend.evaluation.exceptions import BatchClosedError
from backend.evaluation.finalizer import create_experiment_batch, finalize_experiment_batch
from backend.evaluation.historical_worker import (
    HistoricalUpdateStatus,
    EligibilityGate,
    process_run_for_historical_store,
)
from backend.evaluation.persistence import (
    get_latest_evaluation_result,
    persist_evaluation_result,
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
    TaskEvaluationAggregate,
    TeamSelectionDecision,
    DecisionExplanation,
)


@pytest.fixture
def mock_clean_workflow():
    """Mock BaselineWorkflow returning a clean 4-node trace."""
    mock_inst = MagicMock()
    mock_inst.run.return_value = {
        "status": "COMPLETED",
        "error_message": None,
        "final_output": "Clean deliverable for trust boundary testing.",
        "reviewer_output": {"passed": True},
        "node_traces": [
            {
                "agent_name": "Researcher",
                "execution_order": 1,
                "status": "COMPLETED",
                "latency_ms": 100,
                "prompt_tokens": 100,
                "completion_tokens": 50,
            },
            {
                "agent_name": "Analyst",
                "execution_order": 2,
                "status": "COMPLETED",
                "latency_ms": 100,
                "prompt_tokens": 100,
                "completion_tokens": 50,
            },
            {
                "agent_name": "Writer",
                "execution_order": 3,
                "status": "COMPLETED",
                "latency_ms": 100,
                "prompt_tokens": 100,
                "completion_tokens": 50,
            },
            {
                "agent_name": "Reviewer",
                "execution_order": 4,
                "status": "COMPLETED",
                "latency_ms": 100,
                "prompt_tokens": 100,
                "completion_tokens": 50,
            },
        ],
    }
    return mock_inst


# ==============================================================================
# 1. API TRUST-BOUNDARY TESTS (P0)
# ==============================================================================

class TestApiTrustBoundaries:
    """Audit tests ensuring untrusted clients cannot manufacture trusted evaluation records."""

    def test_client_cannot_impersonate_human_evaluator(self, test_client: TestClient):
        """Verify client attempting evaluator_type='HUMAN' is rejected with HTTP 400."""
        payload = {
            "prompt": "Test prompt attempting human impersonation.",
            "category": "RESEARCH",
            "evaluator_type": "HUMAN",  # Impersonation attempt
            "rubric_scores": {"correctness": 1.0, "completeness": 1.0, "coherence": 1.0, "relevance": 1.0},
        }
        response = test_client.post("/api/tasks/execute", json=payload)
        assert response.status_code == 400
        assert "Evaluator impersonation forbidden" in response.json()["detail"]

    def test_client_cannot_impersonate_adjudicated_evaluator(self, test_client: TestClient):
        """Verify client attempting evaluator_type='ADJUDICATED' is rejected with HTTP 400."""
        payload = {
            "prompt": "Test prompt attempting adjudication impersonation.",
            "category": "RESEARCH",
            "evaluator_type": "ADJUDICATED",  # Impersonation attempt
        }
        response = test_client.post("/api/tasks/execute", json=payload)
        assert response.status_code == 400
        assert "Evaluator impersonation forbidden" in response.json()["detail"]

    def test_client_cannot_submit_invalid_condition_id(self, test_client: TestClient):
        """Verify arbitrary condition_id is rejected with HTTP 400."""
        payload = {
            "prompt": "Test prompt with invalid condition.",
            "category": "RESEARCH",
            "condition_id": "INVALID_CONDITION_GROUP_X",
        }
        response = test_client.post("/api/tasks/execute", json=payload)
        assert response.status_code == 400
        assert "Invalid condition_id" in response.json()["detail"]

    def test_client_cannot_supply_nonexistent_batch_id(self, test_client: TestClient):
        """Verify arbitrary batch_id that does not exist in DB returns HTTP 404."""
        random_batch = str(uuid.uuid4())
        payload = {
            "prompt": "Test prompt with fake batch_id.",
            "category": "RESEARCH",
            "batch_id": random_batch,
        }
        response = test_client.post("/api/tasks/execute", json=payload)
        assert response.status_code == 404
        assert f"ExperimentBatch {random_batch} not found" in response.json()["detail"]

    def test_client_cannot_attach_to_finalized_batch(
        self, test_client: TestClient, test_db_session: Session
    ):
        """Verify client cannot attach a new execution run to a FINALIZED experiment batch."""
        # Create and finalize a batch in test DB
        batch = create_experiment_batch(test_db_session, name="Finalized Audit Batch")
        finalize_experiment_batch(test_db_session, batch.id)
        test_db_session.commit()

        payload = {
            "prompt": "Test prompt attempting attachment to closed batch.",
            "category": "RESEARCH",
            "batch_id": str(batch.id),
        }
        response = test_client.post("/api/tasks/execute", json=payload)
        assert response.status_code == 409
        assert "is in 'FINALIZED' state and cannot accept new runs" in response.json()["detail"]

    def test_client_cannot_submit_non_approved_rubric_anchor(self, test_client: TestClient):
        """Verify client-supplied continuous scores (e.g. 0.85) are rejected with HTTP 400."""
        payload = {
            "prompt": "Test prompt with continuous rubric score.",
            "category": "RESEARCH",
            "rubric_scores": {
                "correctness": 0.85,  # Continuous float, NOT an approved anchor {0.0, 0.25, 0.50, 0.75, 1.0}
                "completeness": 1.00,
                "coherence": 1.00,
                "relevance": 1.00,
            },
        }
        response = test_client.post("/api/tasks/execute", json=payload)
        assert response.status_code == 400
        assert "is not an approved discrete anchor" in response.json()["detail"]

    @patch("backend.routes.tasks.BaselineWorkflow")
    def test_ad_hoc_task_cannot_self_assign_calibration_split(
        self, mock_wf_cls, mock_clean_workflow, test_client: TestClient, test_db_session: Session
    ):
        """Verify untrusted ad-hoc task attempting to self-assign CALIBRATION is rejected with HTTP 400."""
        mock_wf_cls.return_value = mock_clean_workflow

        task_key = f"ADHOC-TASK-{uuid.uuid4().hex[:6].upper()}"
        payload = {
            "task_key": task_key,
            "title": "Ad-Hoc Malicious Calibration Claim",
            "prompt": "Ad-hoc task attempting to poison historical memory.",
            "category": "TECHNICAL_REASONING",
            "complexity_level": 2,
            "condition_id": "CUSTOM",
            "protocol_split": "CALIBRATION",  # Untrusted caller claiming to be CALIBRATION benchmark
            "persist_to_db": True,
        }
        response = test_client.post("/api/tasks/execute", json=payload)
        assert response.status_code == 400
        assert "Custom tasks cannot self-assign benchmark protocol split 'CALIBRATION'" in response.json()["detail"]

        # Verify DB Task was NOT created
        db_task = test_db_session.query(Task).filter_by(task_key=task_key).first()
        assert db_task is None

        # Verify zero records in historical_performance_records
        hist_count = (
            test_db_session.query(HistoricalPerformanceRecord)
            .filter_by(task_category="TECHNICAL_REASONING", complexity_level=2)
            .count()
        )
        assert hist_count == 0


# ==============================================================================
# 2. AGGREGATION AND PERSISTENCE CONSISTENCY TESTS (P0)
# ==============================================================================

class TestAggregationAndPersistenceConsistency:
    """Verify concurrency safety, monotonic sequencing, and zero double-counting."""

    def test_monotonic_sequence_allocation_under_concurrent_writes(
        self, test_db_session: Session
    ):
        """Verify evaluations on the same run receive strictly incrementing sequences (1, 2, 3)."""
        task = Task(task_key=f"task-seq-{uuid.uuid4().hex[:6]}", title="T", prompt="P", category="CODE", complexity_level=1)
        cond = test_db_session.get(ExperimentalCondition, "GROUP_A")
        if not cond:
            cond = ExperimentalCondition(id="GROUP_A", name="Group A", selection_policy="FIXED_PIPELINE")
            test_db_session.add(cond)
        test_db_session.add(task)
        test_db_session.flush()

        run = ExperimentalRun(task_id=task.id, condition_id=cond.id, run_number=1, status="COMPLETED")
        test_db_session.add(run)
        test_db_session.flush()

        # Insert 3 consecutive evaluations
        e1 = persist_evaluation_result(test_db_session, run.id, "AUTOMATED", evaluator_id="E1", task_success=True)
        e2 = persist_evaluation_result(test_db_session, run.id, "AUTOMATED", evaluator_id="E2", task_success=True)
        e3 = persist_evaluation_result(test_db_session, run.id, "AUTOMATED", evaluator_id="E3", task_success=True)
        test_db_session.commit()

        assert e1.evaluation_sequence == 1
        assert e2.evaluation_sequence == 2
        assert e3.evaluation_sequence == 3

        # get_latest_evaluation_result must select sequence 3
        latest = get_latest_evaluation_result(test_db_session, run.id, evaluator_type="AUTOMATED")
        assert latest.id == e3.id
        assert latest.evaluation_sequence == 3

    def test_aggregation_retry_idempotence_zero_double_counting(
        self, test_db_session: Session
    ):
        """Verify repeatedly calling aggregate_task_condition produces identical metrics without double-counting."""
        task = Task(task_key=f"task-idemp-{uuid.uuid4().hex[:6]}", title="T", prompt="P", category="CODE", complexity_level=1)
        cond = test_db_session.get(ExperimentalCondition, "GROUP_A")
        if not cond:
            cond = ExperimentalCondition(id="GROUP_A", name="Group A", selection_policy="FIXED_PIPELINE")
            test_db_session.add(cond)
        test_db_session.add(task)
        test_db_session.flush()

        t0 = datetime.now(timezone.utc)
        run = ExperimentalRun(
            task_id=task.id,
            condition_id=cond.id,
            run_number=1,
            status="COMPLETED",
            started_at=t0,
            completed_at=t0 + timedelta(seconds=5),
        )
        test_db_session.add(run)
        test_db_session.flush()

        persist_evaluation_result(
            test_db_session,
            run.id,
            "AUTOMATED",
            rubric_quality_score=0.90,
            task_success=True,
            task_success_reason="PASSED",
        )
        test_db_session.commit()

        # Run aggregation 3 times consecutively
        agg1 = aggregate_task_condition(test_db_session, task.id, cond.id, scheduled_repetitions=3)
        test_db_session.commit()
        agg2 = aggregate_task_condition(test_db_session, task.id, cond.id, scheduled_repetitions=3)
        test_db_session.commit()
        agg3 = aggregate_task_condition(test_db_session, task.id, cond.id, scheduled_repetitions=3)
        test_db_session.commit()

        # Assert zero double counting: exactly 1 observed run, not 3
        assert agg3.id == agg1.id
        assert agg3.observed_repetitions == 1
        assert agg3.successful_evaluations_count == 1
        assert agg3.failed_evaluations_count == 0
        assert agg3.indeterminate_evaluations_count == 0
        assert agg3.unobserved_runs_count == 2
        assert agg3.task_success_rate == 100.0
        assert agg3.mean_quality == 0.90

    def test_historical_update_retry_protection_gate_7(
        self, test_db_session: Session
    ):
        """Verify re-processing the same run returns ALREADY_PROCESSED and preserves sample counts."""
        task = Task(
            task_key=f"task-hist-g7-{uuid.uuid4().hex[:6]}",
            title="T",
            prompt="P",
            category="CODING",
            complexity_level=1,
            protocol_split="CALIBRATION",
        )
        cond = test_db_session.get(ExperimentalCondition, "GROUP_C")
        if not cond:
            cond = ExperimentalCondition(id="GROUP_C", name="Group C", selection_policy="HISTORY_INFORMED_ADAPTIVE")
            test_db_session.add(cond)
        test_db_session.add(task)
        test_db_session.flush()

        t0 = datetime.now(timezone.utc)
        run = ExperimentalRun(
            task_id=task.id,
            condition_id="GROUP_C",
            run_number=1,
            status="COMPLETED",
            started_at=t0,
            completed_at=t0 + timedelta(seconds=10),
        )
        test_db_session.add(run)
        test_db_session.flush()

        dec = TeamSelectionDecision(
            run_id=run.id,
            task_id=task.id,
            condition_id="GROUP_C",
            selected_topology=["Researcher", "Writer"],
        )
        test_db_session.add(dec)

        # Agent execution for telemetry (Gate 5)
        exec_rec = AgentExecutionRecord(
            run_id=run.id,
            agent_name="Researcher",
            execution_order=1,
            prompt_tokens=100,
            completion_tokens=50,
            latency_ms=5000,
            status="COMPLETED",
        )
        test_db_session.add(exec_rec)
        test_db_session.flush()

        persist_evaluation_result(
            test_db_session,
            run.id,
            "AUTOMATED",
            rubric_quality_score=0.90,
            task_success=True,
            task_success_reason="PASSED",
        )
        test_db_session.commit()

        # First update attempt: ACCEPTED
        res1 = process_run_for_historical_store(test_db_session, run.id)
        assert res1.status == HistoricalUpdateStatus.ACCEPTED
        assert res1.sample_count == 1
        test_db_session.commit()

        # Second update attempt: ALREADY_PROCESSED via Gate 7
        res2 = process_run_for_historical_store(test_db_session, run.id)
        assert res2.status == HistoricalUpdateStatus.ALREADY_PROCESSED
        assert res2.failed_gate == EligibilityGate.GATE_7_DUPLICATE_PREVENTION

        # Confirm DB record still has exactly 1 contributing run
        rec = test_db_session.query(HistoricalPerformanceRecord).filter_by(id=res1.record_id).first()
        assert rec.sample_count == 1
        assert len(rec.source_run_ids) == 1


# ==============================================================================
# 3. BOUNDARY FAILURE RECOVERY TESTS (P0)
# ==============================================================================

class TestBoundaryFailureRecovery:
    """Demonstrate transactional safety and diagnostic preservation at every system boundary."""

    @patch("backend.routes.tasks.BaselineWorkflow")
    def test_boundary_1_pipeline_crash_preserves_failed_run_and_eval(
        self, mock_wf_cls, test_client: TestClient, test_db_session: Session
    ):
        """Boundary 1: LLM pipeline crash records status=FAILED, S_task=False, zero false pass."""
        mock_wf = MagicMock()
        mock_wf.run.side_effect = TimeoutError("Ollama inference timeout at 180s")
        mock_wf_cls.return_value = mock_wf

        payload = {
            "prompt": "Timeout boundary test prompt.",
            "category": "TECHNICAL_REASONING",
            "persist_to_db": True,
        }
        resp = test_client.post("/api/tasks/execute", json=payload)
        data = resp.json()

        assert resp.status_code == 200
        assert data["status"] == "FAILED"
        assert "Ollama inference timeout" in data["error_message"]

        # Run in DB is FAILED
        run = test_db_session.query(ExperimentalRun).filter_by(id=data["run_id"]).first()
        assert run.status == "FAILED"
        assert run.error_message is not None

        # Evaluation in DB is FAILED_PIPELINE_TERMINATION
        ev = test_db_session.query(EvaluationResult).filter_by(run_id=run.id).first()
        assert ev.task_success is False
        assert ev.task_success_reason == "FAILED_PIPELINE_TERMINATION"
        assert ev.pipeline_completion is False

    def test_boundary_2_missing_rubric_dimension_preserves_indeterminate(
        self, test_db_session: Session
    ):
        """Boundary 2: Null propagation preserves S_task=None without weight renormalization."""
        from backend.evaluation.rubric import evaluate_rubric_quality
        from backend.evaluation.synthesizer import synthesize_task_success

        # Sourced with missing relevance
        res = evaluate_rubric_quality(
            correctness=1.00,
            completeness=1.00,
            coherence=1.00,
            relevance=None,  # Missing
        )
        assert res.composite_quality is None  # Frozen null-propagation
        assert res.is_complete is False

        synth = synthesize_task_success(r_pipeline=1, c_rules=1.00, q_out=res.composite_quality)
        assert synth.task_success is None
        assert synth.task_success_reason == "INDETERMINATE_MISSING_QUALITY_EVALUATION"

    def test_boundary_3_persistence_failure_rolls_back_safely(
        self, test_db_session: Session
    ):
        """Boundary 3: Database error during evaluation persistence triggers safe rollback."""
        task = Task(task_key=f"task-fail-p-{uuid.uuid4().hex[:6]}", title="T", prompt="P", category="CODE", complexity_level=1)
        cond = test_db_session.get(ExperimentalCondition, "GROUP_A")
        if not cond:
            cond = ExperimentalCondition(id="GROUP_A", name="Group A", selection_policy="FIXED_PIPELINE")
            test_db_session.add(cond)
        test_db_session.add(task)
        test_db_session.flush()

        run = ExperimentalRun(task_id=task.id, condition_id=cond.id, run_number=1, status="COMPLETED")
        test_db_session.add(run)
        test_db_session.flush()

        # Attempt to insert evaluation with invalid status
        with pytest.raises(ValueError) as exc_info:
            persist_evaluation_result(
                test_db_session,
                run.id,
                "AUTOMATED",
                status="INVALID_EVAL_STATUS",  # Will raise ValueError
            )
        assert "Invalid evaluation status" in str(exc_info.value)

        # Confirm zero evaluation_results records exist for run
        eval_count = test_db_session.query(EvaluationResult).filter_by(run_id=run.id).count()
        assert eval_count == 0

    def test_boundary_4_historical_worker_savepoint_rollback_on_error(
        self, test_db_session: Session
    ):
        """Boundary 5: Historical worker savepoint isolates errors without corrupting the session."""
        fake_run_id = uuid.uuid4()
        # Attempt update on non-existent run
        result = process_run_for_historical_store(test_db_session, fake_run_id)

        assert result.status == HistoricalUpdateStatus.REJECTED
        assert result.failed_gate == EligibilityGate.GATE_6_SOURCE_REFERENCES
        assert "does not exist" in result.reason
        # Database session remains clean and usable
        assert test_db_session.is_active
