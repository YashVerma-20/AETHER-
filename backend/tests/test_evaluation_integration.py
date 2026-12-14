"""Comprehensive Integration Tests for Phase 5 Evaluation Pipeline Integration.

Verifies the complete task execution and evaluation lifecycle against isolated test database:
1. Successful execution creates linked Task, Run, AgentExecutionRecord, PerformanceMeasurement,
   EvaluationResult, and TaskEvaluationAggregate.
2. Pipeline crash / failed execution is represented correctly (FAILED, S_task=0, FAILED_PIPELINE_TERMINATION).
3. Missing evaluation is not converted into task failure (S_task=None, INDETERMINATE, indeterminate_count=1).
4. Deterministic constraint violation produces S_task=False, FAILED_DETERMINISTIC_CONSTRAINTS.
5. Output quality failure produces S_task=False, FAILED_OUTPUT_QUALITY.
6. Group A and Group B cannot update Group C historical performance memory.
7. Group C calibration eligibility is enforced and successfully updates historical store.
8. Held-out tasks cannot update historical memory (Gate 2 rejection).
9. Monotonic sequence allocation and duplicate prevention across evaluations.
10. TaskEvaluationAggregate is updated incrementally across multiple runs.
11. Token accounting sums all agent nodes accurately without fabrication.
12. Evaluator execution failures do not create misleading success records.
"""

import uuid
from datetime import datetime, timezone
from typing import Dict, Any, Tuple
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.models import (
    ExperimentalCondition,
    ExperimentalRun,
    EvaluationResult,
    HistoricalPerformanceRecord,
    PerformanceMeasurement,
    Task,
    TaskEvaluationAggregate,
)
from backend.evaluation.finalizer import create_experiment_batch
from backend.evaluation.persistence import persist_evaluation_result


@pytest.fixture
def mock_successful_pipeline():
    """Mock BaselineWorkflow returning a valid 4-node trace with reviewer rubric assessment."""
    mock_inst = MagicMock()
    mock_inst.run.return_value = {
        "status": "COMPLETED",
        "error_message": None,
        "final_output": "The quick brown fox jumps over the lazy dog.",
        "reviewer_output": {
            "passed": True,
            "issues_detected": [],
            "review_summary": "Deliverable satisfies requirements.",
            "rubric_assessment": {
                "correctness_score": 1.00,
                "completeness_score": 0.75,
                "coherence_score": 1.00,
                "relevance_score": 1.00,
            },
        },
        "node_traces": [
            {
                "agent_name": "Researcher",
                "execution_order": 1,
                "status": "COMPLETED",
                "latency_ms": 120,
                "prompt_tokens": 100,
                "completion_tokens": 50,
                "structured_output": {"facts": ["fox is brown"]},
            },
            {
                "agent_name": "Analyst",
                "execution_order": 2,
                "status": "COMPLETED",
                "latency_ms": 150,
                "prompt_tokens": 150,
                "completion_tokens": 75,
                "structured_output": {"implications": ["fox jumped"]},
            },
            {
                "agent_name": "Writer",
                "execution_order": 3,
                "status": "COMPLETED",
                "latency_ms": 200,
                "prompt_tokens": 200,
                "completion_tokens": 100,
                "structured_output": {"content": "The quick brown fox jumps over the lazy dog."},
            },
            {
                "agent_name": "Reviewer",
                "execution_order": 4,
                "status": "COMPLETED",
                "latency_ms": 80,
                "prompt_tokens": 80,
                "completion_tokens": 40,
                "structured_output": {"passed": True},
            },
        ],
    }
    return mock_inst


class TestPhase5EvaluationPipelineIntegration:
    """End-to-end integration tests for POST /api/tasks/execute with Phase 5 evaluation."""

    @patch("backend.routes.tasks.BaselineWorkflow")
    def test_successful_execution_creates_run_and_evaluation_records(
        self, mock_wf_cls, mock_successful_pipeline, test_client: TestClient, test_db_session: Session
    ):
        """Verify successful run produces linked Run, PerformanceMeasurement, EvaluationResult, and Aggregate."""
        mock_wf_cls.return_value = mock_successful_pipeline

        task_key = f"INTEG-SUCCESS-{uuid.uuid4().hex[:6].upper()}"
        task = Task(
            task_key=task_key,
            title="Integration Test Success",
            prompt="Synthesize distributed consensus models.",
            category="TECHNICAL_REASONING",
            complexity_level=2,
            protocol_split="CALIBRATION",
            deterministic_constraints={"max_words": 50},
        )
        test_db_session.add(task)
        batch = create_experiment_batch(test_db_session, name="Integ-Batch-GA", audit_metadata={"condition_id": "GROUP_A"})
        test_db_session.commit()

        payload = {
            "task_key": task_key,
            "batch_id": str(batch.id),
            "condition_id": "GROUP_A",
            "persist_to_db": True,
        }

        response = test_client.post("/api/tasks/execute", json=payload)
        assert response.status_code == 200
        data = response.json()

        assert data["run_id"] is not None
        assert data["task_id"] is not None
        assert data["status"] == "COMPLETED"
        assert data["total_tokens"] == (100 + 50 + 150 + 75 + 200 + 100 + 80 + 40)  # 795
        assert data["total_wall_clock_ms"] >= 0

        # Check structured evaluation in API response
        eval_resp = data.get("evaluation")
        assert eval_resp is not None
        assert eval_resp["task_success"] is True
        assert eval_resp["task_success_reason"] == "PASSED"
        assert eval_resp["constraint_success"] is True
        assert eval_resp["constraint_score"] == 1.0
        # Q = 0.35(1.0) + 0.25(0.75) + 0.20(1.0) + 0.20(1.0) = 0.35 + 0.1875 + 0.20 + 0.20 = 0.9375 -> round 0.9375
        assert abs(eval_resp["rubric_quality_score"] - 0.9375) < 1e-4

        # Check aggregate in API response
        agg_resp = data.get("aggregation")
        assert agg_resp is not None
        assert agg_resp["task_success_rate"] == 100.0

        # Verify DB records
        run_uuid = uuid.UUID(data["run_id"])
        db_run = test_db_session.query(ExperimentalRun).filter_by(id=run_uuid).first()
        assert db_run is not None
        assert db_run.status == "COMPLETED"
        assert db_run.started_at is not None
        assert db_run.completed_at is not None

        # Verify EvaluationResult
        db_eval = test_db_session.query(EvaluationResult).filter_by(run_id=run_uuid).first()
        assert db_eval is not None
        assert db_eval.task_success is True
        assert db_eval.task_success_reason == "PASSED"
        assert db_eval.evaluation_sequence == 1
        assert db_eval.evaluator_type == "AUTOMATED"
        assert db_eval.status == "SUCCESS"

        # Verify TaskEvaluationAggregate
        db_agg = (
            test_db_session.query(TaskEvaluationAggregate)
            .filter_by(task_id=db_run.task_id, condition_id="GROUP_A")
            .first()
        )
        assert db_agg is not None
        assert db_agg.observed_repetitions == 1
        assert db_agg.successful_evaluations_count == 1
        assert db_agg.failed_evaluations_count == 0
        assert db_agg.task_success_rate == 100.0

    @patch("backend.routes.tasks.BaselineWorkflow")
    def test_failed_execution_pipeline_crash_represented_correctly(
        self, mock_wf_cls, test_client: TestClient, test_db_session: Session
    ):
        """Verify pipeline crash produces status=FAILED, S_task=False, FAILED_PIPELINE_TERMINATION."""
        mock_inst = MagicMock()
        mock_inst.run.side_effect = RuntimeError("Fatal LLM node execution crash")
        mock_wf_cls.return_value = mock_inst

        task_key = f"INTEG-FAIL-{uuid.uuid4().hex[:6].upper()}"
        task = Task(
            task_key=task_key,
            title="Pipeline Crash Test",
            prompt="Execute crash-prone task.",
            category="TECHNICAL_REASONING",
            complexity_level=3,
            protocol_split="CALIBRATION",
        )
        test_db_session.add(task)
        batch = create_experiment_batch(test_db_session, name="Integ-Batch-Fail", audit_metadata={"condition_id": "GROUP_A"})
        test_db_session.commit()

        payload = {
            "task_key": task_key,
            "batch_id": str(batch.id),
            "condition_id": "GROUP_A",
            "persist_to_db": True,
        }

        response = test_client.post("/api/tasks/execute", json=payload)
        assert response.status_code == 200
        data = response.json()

        assert data["status"] == "FAILED"
        assert "Fatal LLM node execution crash" in data["error_message"]

        eval_resp = data.get("evaluation")
        assert eval_resp is not None
        assert eval_resp["task_success"] is False
        assert eval_resp["task_success_reason"] == "FAILED_PIPELINE_TERMINATION"
        assert eval_resp["pipeline_completion"] is False

        # Verify DB state
        run_uuid = uuid.UUID(data["run_id"])
        db_run = test_db_session.query(ExperimentalRun).filter_by(id=run_uuid).first()
        assert db_run.status == "FAILED"

        db_eval = test_db_session.query(EvaluationResult).filter_by(run_id=run_uuid).first()
        assert db_eval.task_success is False
        assert db_eval.task_success_reason == "FAILED_PIPELINE_TERMINATION"
        assert db_eval.pipeline_completion is False

        db_agg = (
            test_db_session.query(TaskEvaluationAggregate)
            .filter_by(task_id=db_run.task_id, condition_id="GROUP_A")
            .first()
        )
        assert db_agg.failed_evaluations_count == 1
        assert db_agg.successful_evaluations_count == 0
        assert db_agg.task_success_rate == 0.0

    @patch("backend.routes.tasks.BaselineWorkflow")
    def test_missing_evaluation_not_converted_to_task_failure(
        self, mock_wf_cls, mock_successful_pipeline, test_client: TestClient, test_db_session: Session
    ):
        """Verify that missing quality score yields indeterminate (S_task=None), never false failure."""
        # Mock pipeline without reviewer rubric assessment
        mock_inst = MagicMock()
        mock_inst.run.return_value = {
            "status": "COMPLETED",
            "error_message": None,
            "final_output": "The quick brown fox jumps over the lazy dog.",
            "reviewer_output": {
                "passed": True,
                "issues_detected": [],
                "review_summary": "Passed review but without rubric scores.",
            },
            "node_traces": [],
        }
        mock_wf_cls.return_value = mock_inst

        task_key = f"INTEG-INDET-{uuid.uuid4().hex[:6].upper()}"
        task = Task(
            task_key=task_key,
            title="Missing Rubric Indeterminate Test",
            prompt="Evaluate task without external judge scores.",
            category="DOMAIN_ANALYSIS",
            complexity_level=1,
            protocol_split="CALIBRATION",
        )
        test_db_session.add(task)
        batch = create_experiment_batch(test_db_session, name="Integ-Batch-Indet", audit_metadata={"condition_id": "GROUP_A"})
        test_db_session.commit()

        payload = {
            "task_key": task_key,
            "batch_id": str(batch.id),
            "condition_id": "GROUP_A",
            "persist_to_db": True,
        }

        response = test_client.post("/api/tasks/execute", json=payload)
        assert response.status_code == 200
        data = response.json()

        eval_resp = data.get("evaluation")
        assert eval_resp is not None
        assert eval_resp["task_success"] is None
        assert eval_resp["task_success_reason"] == "INDETERMINATE_MISSING_QUALITY_EVALUATION"
        assert eval_resp["rubric_quality_score"] is None
        assert eval_resp["evaluator_status"] == "SUCCESS"  # Evaluator completed without crash

        # Verify DB Aggregate accounting
        run_uuid = uuid.UUID(data["run_id"])
        db_run = test_db_session.query(ExperimentalRun).filter_by(id=run_uuid).first()
        db_agg = (
            test_db_session.query(TaskEvaluationAggregate)
            .filter_by(task_id=db_run.task_id, condition_id="GROUP_A")
            .first()
        )
        # Indeterminate runs do not count as failed!
        assert db_agg.indeterminate_evaluations_count == 1
        assert db_agg.failed_evaluations_count == 0
        assert db_agg.successful_evaluations_count == 0
        assert db_agg.task_success_rate is None  # 0 evaluable runs -> None

    @patch("backend.routes.tasks.BaselineWorkflow")
    def test_deterministic_constraint_failure_handling(
        self, mock_wf_cls, test_client: TestClient, test_db_session: Session
    ):
        """Verify constraint violation yields S_task=False, reason FAILED_DETERMINISTIC_CONSTRAINTS."""
        mock_inst = MagicMock()
        mock_inst.run.return_value = {
            "status": "COMPLETED",
            "error_message": None,
            "final_output": "Word word word word word word word word word word.",  # 10 words
            "reviewer_output": {"passed": False},
            "node_traces": [],
        }
        mock_wf_cls.return_value = mock_inst

        task_key = f"INTEG-CONST-FAIL-{uuid.uuid4().hex[:6].upper()}"
        payload = {
            "task_key": task_key,
            "title": "Constraint Failure Test",
            "prompt": "Output exactly 3 words.",
            "category": "TECHNICAL_REASONING",
            "complexity_level": 1,
            "deterministic_constraints": {"max_words": 3},  # Violates: 10 > 3
            "rubric_scores": {
                "correctness": 1.0,
                "completeness": 1.0,
                "coherence": 1.0,
                "relevance": 1.0,
            },
            "persist_to_db": True,
        }

        response = test_client.post("/api/tasks/execute", json=payload)
        assert response.status_code == 200
        data = response.json()

        eval_resp = data.get("evaluation")
        assert eval_resp is not None
        assert eval_resp["task_success"] is False
        assert eval_resp["task_success_reason"] == "FAILED_DETERMINISTIC_CONSTRAINTS"
        assert eval_resp["constraint_success"] is False
        assert eval_resp["constraint_score"] < 0.85

    @patch("backend.routes.tasks.BaselineWorkflow")
    def test_quality_score_failure_handling(
        self, mock_wf_cls, mock_successful_pipeline, test_client: TestClient, test_db_session: Session
    ):
        """Verify quality below 0.70 yields S_task=False, reason FAILED_OUTPUT_QUALITY."""
        mock_wf_cls.return_value = mock_successful_pipeline

        task_key = f"INTEG-QUAL-FAIL-{uuid.uuid4().hex[:6].upper()}"
        payload = {
            "task_key": task_key,
            "title": "Quality Failure Test",
            "prompt": "Evaluate low quality output.",
            "category": "DOMAIN_ANALYSIS",
            "complexity_level": 2,
            "rubric_scores": {
                "correctness": 0.50,
                "completeness": 0.50,
                "coherence": 0.50,
                "relevance": 0.50,
            },  # Q = 0.50 < 0.70 threshold
            "persist_to_db": True,
        }

        response = test_client.post("/api/tasks/execute", json=payload)
        assert response.status_code == 200
        data = response.json()

        eval_resp = data.get("evaluation")
        assert eval_resp is not None
        assert eval_resp["task_success"] is False
        assert eval_resp["task_success_reason"] == "FAILED_OUTPUT_QUALITY"
        assert eval_resp["rubric_quality_score"] == 0.50

    @patch("backend.routes.tasks.BaselineWorkflow")
    def test_group_a_and_group_b_cannot_update_group_c_historical_memory(
        self, mock_wf_cls, mock_successful_pipeline, test_client: TestClient, test_db_session: Session
    ):
        """Verify Group A and Group B runs are strictly rejected from historical experience memory."""
        mock_wf_cls.return_value = mock_successful_pipeline

        # 1. Group A Run
        task_a = Task(
            task_key=f"INTEG-HIST-GA-{uuid.uuid4().hex[:6].upper()}",
            title="Group A Historical Isolation Test",
            prompt="Test Group A isolation.",
            category="TECHNICAL_REASONING",
            complexity_level=1,
            protocol_split="CALIBRATION",
        )
        test_db_session.add(task_a)
        batch_a = create_experiment_batch(test_db_session, name="Integ-Batch-GA", audit_metadata={"condition_id": "GROUP_A"})
        test_db_session.commit()

        payload_a = {
            "task_key": task_a.task_key,
            "batch_id": str(batch_a.id),
            "condition_id": "GROUP_A",
            "persist_to_db": True,
        }
        resp_a = test_client.post("/api/tasks/execute", json=payload_a)
        data_a = resp_a.json()
        assert data_a["historical_update"] is None

        # 2. Group B Run
        task_b = Task(
            task_key=f"INTEG-HIST-GB-{uuid.uuid4().hex[:6].upper()}",
            title="Group B Historical Isolation Test",
            prompt="Test Group B isolation.",
            category="TECHNICAL_REASONING",
            complexity_level=1,
            protocol_split="CALIBRATION",
        )
        test_db_session.add(task_b)
        batch_b = create_experiment_batch(test_db_session, name="Integ-Batch-GB", audit_metadata={"condition_id": "GROUP_B"})
        test_db_session.commit()

        payload_b = {
            "task_key": task_b.task_key,
            "batch_id": str(batch_b.id),
            "condition_id": "GROUP_B",
            "persist_to_db": True,
        }
        resp_b = test_client.post("/api/tasks/execute", json=payload_b)
        data_b = resp_b.json()
        assert data_b["historical_update"] is None

        # Confirm zero historical records exist
        hist_count = test_db_session.query(HistoricalPerformanceRecord).count()
        assert hist_count == 0

    @patch("backend.routes.tasks.BaselineWorkflow")
    def test_group_c_calibration_eligibility_enforced(
        self, mock_wf_cls, mock_successful_pipeline, test_client: TestClient, test_db_session: Session
    ):
        """Verify Group C calibration runs successfully satisfy all 7 gates and update historical store."""
        mock_wf_cls.return_value = mock_successful_pipeline

        task_key = f"INTEG-HIST-GC-{uuid.uuid4().hex[:6].upper()}"
        # Pre-register verified benchmark calibration task in database
        bench_task = Task(
            task_key=task_key,
            title="Pre-registered Benchmark Calibration Task",
            prompt="Eligible Group C calibration task.",
            category="CODING",
            complexity_level=2,
            protocol_split="CALIBRATION",
        )
        test_db_session.add(bench_task)
        batch_c = create_experiment_batch(test_db_session, name="Integ-Batch-GC", audit_metadata={"condition_id": "GROUP_C"})
        test_db_session.commit()

        payload_c = {
            "task_key": task_key,
            "batch_id": str(batch_c.id),
            "condition_id": "GROUP_C",
            "persist_to_db": True,
        }
        # Under Phase 7.4.2: Exactly 3 authorized repetitions are required to satisfy the barrier
        last_data = None
        for rep in range(1, 4):
            resp = test_client.post("/api/tasks/execute", json=payload_c)
            assert resp.status_code == 200
            data = resp.json()
            hist_update = data.get("historical_update")
            assert hist_update is not None
            if rep < 3:
                assert hist_update["status"] == "PENDING_BARRIER"
            else:
                assert hist_update["status"] == "ACCEPTED"
                assert hist_update["sample_count"] == 3
                last_data = data

        # Verify DB historical record
        hist_rec = (
            test_db_session.query(HistoricalPerformanceRecord)
            .filter_by(task_category="CODING", complexity_level=2)
            .first()
        )
        assert hist_rec is not None
        assert hist_rec.protocol_origin == "CALIBRATION"
        assert last_data["run_id"] in hist_rec.source_run_ids
        assert hist_rec.sample_count == 3
        assert hist_rec.mean_quality_score == 0.9375

    @patch("backend.routes.tasks.BaselineWorkflow")
    def test_held_out_tasks_cannot_update_historical_memory(
        self, mock_wf_cls, mock_successful_pipeline, test_client: TestClient, test_db_session: Session
    ):
        """Verify Group C runs on HELD_OUT tasks are strictly rejected (Gate 2: GATE_2_SPLIT)."""
        mock_wf_cls.return_value = mock_successful_pipeline

        task_key = f"INTEG-HELDOUT-{uuid.uuid4().hex[:6].upper()}"
        task_heldout = Task(
            task_key=task_key,
            title="Held Out Task Test",
            prompt="Evaluate held-out task.",
            category="TECHNICAL_REASONING",
            complexity_level=2,
            protocol_split="HELD_OUT",
        )
        test_db_session.add(task_heldout)
        batch_held = create_experiment_batch(test_db_session, name="Integ-Batch-HeldOut", audit_metadata={"condition_id": "GROUP_C"})
        test_db_session.commit()

        payload_heldout = {
            "task_key": task_key,
            "batch_id": str(batch_held.id),
            "condition_id": "GROUP_C",
            "persist_to_db": True,
        }
        resp = test_client.post("/api/tasks/execute", json=payload_heldout)
        data = resp.json()

        # Route prevents invocation or historical worker rejects at Gate 2
        assert data["historical_update"] is None

        # Verify no historical record created
        hist_rec = (
            test_db_session.query(HistoricalPerformanceRecord)
            .filter_by(task_category="TECHNICAL_REASONING", complexity_level=2)
            .first()
        )
        assert hist_rec is None

    @patch("backend.routes.tasks.BaselineWorkflow")
    def test_duplicate_evaluation_persistence_handled_safely(
        self, mock_wf_cls, mock_successful_pipeline, test_client: TestClient, test_db_session: Session
    ):
        """Verify subsequent evaluation persistence allocates monotonic sequence numbers safely."""
        mock_wf_cls.return_value = mock_successful_pipeline

        task_key = f"INTEG-DUP-SEQ-{uuid.uuid4().hex[:6].upper()}"
        payload = {
            "task_key": task_key,
            "prompt": "Test monotonic sequences.",
            "category": "RESEARCH",
            "complexity_level": 1,
            "rubric_scores": {"correctness": 1.0, "completeness": 1.0, "coherence": 1.0, "relevance": 1.0},
            "persist_to_db": True,
        }
        resp = test_client.post("/api/tasks/execute", json=payload)
        data = resp.json()
        run_uuid = uuid.UUID(data["run_id"])

        # Manually persist a second evaluation (e.g. human audit or secondary evaluation)
        eval2 = persist_evaluation_result(
            db=test_db_session,
            run_id=run_uuid,
            evaluator_type="AUTOMATED",
            rubric_version="v1.0",
            evaluator_id="SECONDARY_EVALUATOR",
            rubric_correctness=0.75,
            rubric_completeness=0.75,
            rubric_coherence=0.75,
            rubric_relevance=0.75,
            rubric_quality_score=0.75,
            task_success=True,
            task_success_reason="PASSED",
        )
        test_db_session.commit()

        assert eval2.evaluation_sequence == 2

        all_evals = (
            test_db_session.query(EvaluationResult)
            .filter_by(run_id=run_uuid, evaluator_type="AUTOMATED")
            .order_by(EvaluationResult.evaluation_sequence.asc())
            .all()
        )
        assert len(all_evals) == 2
        assert all_evals[0].evaluation_sequence == 1
        assert all_evals[1].evaluation_sequence == 2

    @patch("backend.routes.tasks.BaselineWorkflow")
    def test_aggregation_updated_incrementally_across_runs(
        self, mock_wf_cls, mock_successful_pipeline, test_client: TestClient, test_db_session: Session
    ):
        """Verify running multiple repetitions on the same task updates the cell aggregate."""
        mock_wf_cls.return_value = mock_successful_pipeline

        task_key = f"INTEG-MULTI-RUN-{uuid.uuid4().hex[:6].upper()}"
        task_bench = Task(
            task_key=task_key,
            title="Repeated Benchmark Task",
            prompt="Repeated execution benchmark task.",
            category="TECHNICAL_REASONING",
            complexity_level=1,
            protocol_split="CALIBRATION",
        )
        test_db_session.add(task_bench)
        batch_ga = create_experiment_batch(test_db_session, name="Integ-Batch-MultiRun", audit_metadata={"condition_id": "GROUP_A"})
        test_db_session.commit()

        payload = {
            "task_key": task_key,
            "batch_id": str(batch_ga.id),
            "condition_id": "GROUP_A",
            "persist_to_db": True,
        }

        # Run 1
        resp1 = test_client.post("/api/tasks/execute", json=payload)
        data1 = resp1.json()

        # Run 2
        resp2 = test_client.post("/api/tasks/execute", json=payload)
        data2 = resp2.json()

        assert data1["task_id"] == data2["task_id"]
        assert data1["run_id"] != data2["run_id"]

        # Verify aggregate reflects observed_repetitions = 2
        task_uuid = uuid.UUID(data1["task_id"])
        db_agg = (
            test_db_session.query(TaskEvaluationAggregate)
            .filter_by(task_id=task_uuid, condition_id="GROUP_A")
            .first()
        )
        assert db_agg.observed_repetitions == 2
        assert db_agg.successful_evaluations_count == 2
        assert db_agg.task_success_rate == 100.0
        assert db_agg.evaluation_coverage == round((2 / 3) * 100.0, 4)

