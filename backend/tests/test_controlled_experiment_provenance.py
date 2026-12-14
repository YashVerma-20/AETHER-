"""Targeted Controlled Experiment Provenance Tests (Milestone 1.2).

Verifies the seven attack and misuse cases against isolated test database:
1. Custom task requests Group C.
2. Registered calibration task is submitted with an untrusted client-generated rubric score.
3. Client attempts to select a condition inconsistent with its trusted experiment assignment.
4. Client attempts to change a task's protocol split.
5. Client attempts to attach a run to an unrelated batch.
6. Client submits a validly formatted but untrusted automated score.
7. Unauthorized requests attempt to produce historical-memory updates.

Verifies the resulting persisted database records, not only HTTP status codes.
"""

import uuid
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.evaluation.finalizer import create_experiment_batch
from backend.models import (
    EvaluationResult,
    ExperimentBatch,
    ExperimentalCondition,
    ExperimentalRun,
    HistoricalPerformanceRecord,
    Task,
    TaskEvaluationAggregate,
)


@pytest.fixture
def mock_clean_workflow():
    """Mock BaselineWorkflow returning a valid trace."""
    mock_inst = MagicMock()
    mock_inst.run.return_value = {
        "status": "COMPLETED",
        "error_message": None,
        "final_output": "The quick brown fox jumps over the lazy dog.",
        "reviewer_output": {
            "passed": True,
            "issues_detected": [],
            "review_summary": "Passed review.",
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
                "latency_ms": 100,
                "prompt_tokens": 100,
                "completion_tokens": 50,
            },
            {
                "agent_name": "Reviewer",
                "execution_order": 2,
                "status": "COMPLETED",
                "latency_ms": 80,
                "prompt_tokens": 80,
                "completion_tokens": 40,
            },
        ],
    }
    return mock_inst


class TestAttackCase1CustomTaskRequestsGroupC:
    """Attack 1: Custom task requests Group C."""

    @patch("backend.routes.tasks.BaselineWorkflow")
    def test_custom_task_requests_group_c_rejected(
        self, mock_wf_cls, mock_clean_workflow, test_client: TestClient, test_db_session: Session
    ):
        """Verify an unregistered/custom task attempting to execute under Group C is rejected with HTTP 400."""
        mock_wf_cls.return_value = mock_clean_workflow

        task_key = f"CUSTOM-GC-{uuid.uuid4().hex[:6].upper()}"
        payload = {
            "task_key": task_key,
            "title": "Malicious Custom Task",
            "prompt": "Attempting to update Group C historical memory from an unregistered prompt.",
            "category": "RESEARCH",
            "complexity_level": 1,
            "condition_id": "GROUP_C",
            "persist_to_db": True,
        }

        response = test_client.post("/api/tasks/execute", json=payload)
        assert response.status_code == 400
        assert "Custom task execution cannot request controlled experimental condition 'GROUP_C'" in response.json()["detail"]

        # Verify DB: Zero runs, zero tasks with CALIBRATION, zero historical records
        run = test_db_session.query(ExperimentalRun).join(Task).filter(Task.task_key == task_key).first()
        assert run is None
        hist = test_db_session.query(HistoricalPerformanceRecord).count()
        assert hist == 0

    @patch("backend.routes.tasks.BaselineWorkflow")
    def test_custom_task_requests_group_a_or_b_rejected(
        self, mock_wf_cls, mock_clean_workflow, test_client: TestClient, test_db_session: Session
    ):
        """Verify custom task attempting to impersonate Group A or Group B is rejected with HTTP 400."""
        mock_wf_cls.return_value = mock_clean_workflow

        for cond in ("GROUP_A", "GROUP_B"):
            payload = {
                "task_key": f"CUSTOM-IMP-{cond}-{uuid.uuid4().hex[:6].upper()}",
                "prompt": f"Attempting to impersonate {cond}.",
                "condition_id": cond,
                "persist_to_db": True,
            }
            response = test_client.post("/api/tasks/execute", json=payload)
            assert response.status_code == 400
            assert f"Custom task execution cannot request controlled experimental condition '{cond}'" in response.json()["detail"]


class TestAttackCase2RubricProvenanceProtection:
    """Attack 2 & 6: Client-supplied rubric scores on registered benchmark tasks."""

    @patch("backend.routes.tasks.BaselineWorkflow")
    def test_registered_calibration_task_with_client_rubric_rejected(
        self, mock_wf_cls, mock_clean_workflow, test_client: TestClient, test_db_session: Session
    ):
        """Verify client-supplied rubric scores are rejected on registered calibration tasks."""
        mock_wf_cls.return_value = mock_clean_workflow

        task_key = f"BENCH-CAL-{uuid.uuid4().hex[:6].upper()}"
        task = Task(
            task_key=task_key,
            title="Benchmark Calibration Task",
            prompt="Genuine benchmark task.",
            category="CODING",
            complexity_level=2,
            protocol_split="CALIBRATION",
        )
        test_db_session.add(task)

        batch = create_experiment_batch(
            test_db_session,
            name="Batch-Calibration-C",
            audit_metadata={"condition_id": "GROUP_C"},
        )
        test_db_session.commit()

        # Client attempts to submit arbitrary 1.0 rubric scores
        payload = {
            "task_key": task_key,
            "batch_id": str(batch.id),
            "condition_id": "GROUP_C",
            "rubric_scores": {
                "correctness": 1.00,
                "completeness": 1.00,
                "coherence": 1.00,
                "relevance": 1.00,
            },
            "persist_to_db": True,
        }

        response = test_client.post("/api/tasks/execute", json=payload)
        assert response.status_code == 400
        assert "Client-supplied rubric scores cannot be recorded as trusted automated evaluation evidence" in response.json()["detail"]

        # Verify DB: Zero runs, zero evaluations, zero historical records
        runs_count = test_db_session.query(ExperimentalRun).filter_by(task_id=task.id).count()
        assert runs_count == 0
        eval_count = test_db_session.query(EvaluationResult).count()
        assert eval_count == 0
        hist_count = test_db_session.query(HistoricalPerformanceRecord).count()
        assert hist_count == 0

    @patch("backend.routes.tasks.BaselineWorkflow")
    def test_client_rubric_scores_quarantined_in_custom_preview(
        self, mock_wf_cls, mock_clean_workflow, test_client: TestClient, test_db_session: Session
    ):
        """Verify client rubric scores in custom preview are recorded strictly as untrusted preview."""
        mock_wf_cls.return_value = mock_clean_workflow

        task_key = f"CUSTOM-PREVIEW-{uuid.uuid4().hex[:6].upper()}"
        payload = {
            "task_key": task_key,
            "title": "Custom Preview Task",
            "prompt": "Running a custom preview execution.",
            "category": "RESEARCH",
            "complexity_level": 1,
            "condition_id": "CUSTOM",
            "rubric_scores": {
                "correctness": 0.75,
                "completeness": 0.50,
                "coherence": 0.75,
                "relevance": 1.00,
            },
            "persist_to_db": True,
        }

        response = test_client.post("/api/tasks/execute", json=payload)
        assert response.status_code == 200
        data = response.json()
        assert data["condition_id"] == "CUSTOM"

        # Verify DB: Recorded as UNTRUSTED_CLIENT_PREVIEW, NEVER updating aggregates or historical memory
        db_eval = test_db_session.query(EvaluationResult).filter_by(run_id=data["run_id"]).first()
        assert db_eval is not None
        assert db_eval.evaluator_id == "UNTRUSTED_CLIENT_PREVIEW"
        assert db_eval.rubric_version == "preview"

        # Aggregate and historical store MUST NOT be touched
        agg_count = test_db_session.query(TaskEvaluationAggregate).count()
        assert agg_count == 0
        hist_count = test_db_session.query(HistoricalPerformanceRecord).count()
        assert hist_count == 0


class TestAttackCase3ConditionInconsistentWithBatch:
    """Attack 3: Client attempts to select a condition inconsistent with batch assignment."""

    @patch("backend.routes.tasks.BaselineWorkflow")
    def test_condition_inconsistent_with_batch_rejected(
        self, mock_wf_cls, mock_clean_workflow, test_client: TestClient, test_db_session: Session
    ):
        """Verify condition mismatch between client request and batch configuration is rejected."""
        mock_wf_cls.return_value = mock_clean_workflow

        task_key = f"BENCH-COND-MIS-{uuid.uuid4().hex[:6].upper()}"
        task = Task(
            task_key=task_key,
            title="Benchmark Task for Group A Batch",
            prompt="Benchmark prompt.",
            category="CODING",
            complexity_level=1,
            protocol_split="CALIBRATION",
        )
        test_db_session.add(task)

        # Batch configured strictly for GROUP_A
        batch = create_experiment_batch(
            test_db_session,
            name="Batch-GroupA-Only",
            audit_metadata={"condition_id": "GROUP_A"},
        )
        test_db_session.commit()

        # Client requests GROUP_B while attaching to GROUP_A batch
        payload = {
            "task_key": task_key,
            "batch_id": str(batch.id),
            "condition_id": "GROUP_B",
            "persist_to_db": True,
        }

        response = test_client.post("/api/tasks/execute", json=payload)
        assert response.status_code == 400
        assert "Condition mismatch: client requested condition 'GROUP_B', but batch" in response.json()["detail"]

        # Verify zero runs in batch
        runs_in_batch = test_db_session.query(ExperimentalRun).filter_by(batch_id=batch.id).count()
        assert runs_in_batch == 0


class TestAttackCase4ProtocolSplitMutation:
    """Attack 4: Client attempts to change a task's protocol split."""

    @patch("backend.routes.tasks.BaselineWorkflow")
    def test_client_cannot_change_held_out_to_calibration(
        self, mock_wf_cls, mock_clean_workflow, test_client: TestClient, test_db_session: Session
    ):
        """Verify client cannot mutate a HELD_OUT task into CALIBRATION."""
        mock_wf_cls.return_value = mock_clean_workflow

        task_key = f"BENCH-HELD-OUT-{uuid.uuid4().hex[:6].upper()}"
        task = Task(
            task_key=task_key,
            title="Genuine Held-Out Task",
            prompt="Sensitive evaluation task that must remain held out.",
            category="MATHEMATICAL_CALCULATION",
            complexity_level=3,
            protocol_split="HELD_OUT",
        )
        test_db_session.add(task)

        batch = create_experiment_batch(
            test_db_session,
            name="Batch-GroupC-HeldOut",
            audit_metadata={"condition_id": "GROUP_C"},
        )
        test_db_session.commit()

        # Client attempts to re-classify as CALIBRATION
        payload = {
            "task_key": task_key,
            "batch_id": str(batch.id),
            "condition_id": "GROUP_C",
            "protocol_split": "CALIBRATION",
            "persist_to_db": True,
        }

        response = test_client.post("/api/tasks/execute", json=payload)
        assert response.status_code == 400
        assert "Protocol split mutation forbidden" in response.json()["detail"]

        # Verify task protocol_split remains strictly HELD_OUT in DB
        db_task = test_db_session.query(Task).filter_by(id=task.id).first()
        assert db_task.protocol_split == "HELD_OUT"

        # Zero runs created
        assert test_db_session.query(ExperimentalRun).filter_by(task_id=task.id).count() == 0


class TestAttackCase5AttachToUnrelatedBatch:
    """Attack 5: Client attempts to attach a run to an unrelated batch."""

    @patch("backend.routes.tasks.BaselineWorkflow")
    def test_attach_task_to_unrelated_batch_rejected(
        self, mock_wf_cls, mock_clean_workflow, test_client: TestClient, test_db_session: Session
    ):
        """Verify task not in assigned batch metadata is rejected."""
        mock_wf_cls.return_value = mock_clean_workflow

        task_allowed = Task(
            task_key=f"TASK-ALLOWED-{uuid.uuid4().hex[:4]}",
            title="Allowed Task",
            prompt="Prompt allowed.",
            category="TECHNICAL_REASONING",
            complexity_level=1,
            protocol_split="CALIBRATION",
        )
        task_unrelated = Task(
            task_key=f"TASK-UNRELATED-{uuid.uuid4().hex[:4]}",
            title="Unrelated Task",
            prompt="Prompt unrelated.",
            category="STRUCTURED_EXTRACTION",
            complexity_level=2,
            protocol_split="CALIBRATION",
        )
        test_db_session.add_all([task_allowed, task_unrelated])

        # Batch restricted to task_allowed
        batch = create_experiment_batch(
            test_db_session,
            name="Restricted-Batch",
            audit_metadata={
                "condition_id": "GROUP_A",
                "task_keys": [task_allowed.task_key],
                "domain": "TECHNICAL_REASONING",
            },
        )
        test_db_session.commit()

        # Attempt to attach task_unrelated to restricted batch
        payload = {
            "task_key": task_unrelated.task_key,
            "batch_id": str(batch.id),
            "condition_id": "GROUP_A",
            "persist_to_db": True,
        }

        response = test_client.post("/api/tasks/execute", json=payload)
        assert response.status_code == 400
        assert "is not authorized for experiment batch" in response.json()["detail"]

        # Verify zero runs attached to batch
        assert test_db_session.query(ExperimentalRun).filter_by(batch_id=batch.id).count() == 0


class TestAttackCase7HistoricalMemoryProtection:
    """Attack 7: Unauthorized requests attempt to produce historical-memory updates."""

    @patch("backend.routes.tasks.BaselineWorkflow")
    def test_unauthorized_paths_cannot_update_historical_memory(
        self, mock_wf_cls, mock_clean_workflow, test_client: TestClient, test_db_session: Session
    ):
        """Verify Group A, Group B, Held-out, and Custom runs cannot update HistoricalPerformanceRecord."""
        mock_wf_cls.return_value = mock_clean_workflow

        # 1. Custom Run
        resp_custom = test_client.post(
            "/api/tasks/execute",
            json={
                "task_key": f"CUSTOM-HIST-ATTACK-{uuid.uuid4().hex[:4]}",
                "prompt": "Custom prompt.",
                "condition_id": "CUSTOM",
                "persist_to_db": True,
            },
        )
        assert resp_custom.status_code == 200
        assert resp_custom.json()["historical_update"] is None

        # 2. Group A Controlled Run
        t_ga = Task(
            task_key=f"TASK-GA-{uuid.uuid4().hex[:4]}",
            title="GA Task",
            prompt="Prompt.",
            category="CODING",
            complexity_level=1,
            protocol_split="CALIBRATION",
        )
        test_db_session.add(t_ga)
        b_ga = create_experiment_batch(test_db_session, name="Batch-GA", audit_metadata={"condition_id": "GROUP_A"})
        test_db_session.commit()

        resp_ga = test_client.post(
            "/api/tasks/execute",
            json={
                "task_key": t_ga.task_key,
                "batch_id": str(b_ga.id),
                "condition_id": "GROUP_A",
                "persist_to_db": True,
            },
        )
        assert resp_ga.status_code == 200
        assert resp_ga.json()["historical_update"] is None

        # 3. Group B Controlled Run
        t_gb = Task(
            task_key=f"TASK-GB-{uuid.uuid4().hex[:4]}",
            title="GB Task",
            prompt="Prompt.",
            category="CODING",
            complexity_level=1,
            protocol_split="CALIBRATION",
        )
        test_db_session.add(t_gb)
        b_gb = create_experiment_batch(test_db_session, name="Batch-GB", audit_metadata={"condition_id": "GROUP_B"})
        test_db_session.commit()

        resp_gb = test_client.post(
            "/api/tasks/execute",
            json={
                "task_key": t_gb.task_key,
                "batch_id": str(b_gb.id),
                "condition_id": "GROUP_B",
                "persist_to_db": True,
            },
        )
        assert resp_gb.status_code == 200
        assert resp_gb.json()["historical_update"] is None

        # 4. Group C Held-Out Controlled Run
        t_gc_held = Task(
            task_key=f"TASK-GC-HELD-{uuid.uuid4().hex[:4]}",
            title="GC Held-Out Task",
            prompt="Prompt.",
            category="CODING",
            complexity_level=1,
            protocol_split="HELD_OUT",
        )
        test_db_session.add(t_gc_held)
        b_gc = create_experiment_batch(test_db_session, name="Batch-GC", audit_metadata={"condition_id": "GROUP_C"})
        test_db_session.commit()

        resp_gc_held = test_client.post(
            "/api/tasks/execute",
            json={
                "task_key": t_gc_held.task_key,
                "batch_id": str(b_gc.id),
                "condition_id": "GROUP_C",
                "persist_to_db": True,
            },
        )
        assert resp_gc_held.status_code == 200
        assert resp_gc_held.json()["historical_update"] is None

        # Confirm: Exact count of HistoricalPerformanceRecord across all above runs is ZERO
        hist_count = test_db_session.query(HistoricalPerformanceRecord).count()
        assert hist_count == 0

