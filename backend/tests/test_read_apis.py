"""Comprehensive Unit and Integration Tests for Phase 8.2 Backend Read APIs.

Validates:
1. Task catalog endpoints (GET /api/tasks, GET /api/tasks/{task_id}, GET /api/benchmark/catalog).
2. Execution history endpoints (GET /api/runs, GET /api/runs/{run_id}, traces, evaluation).
3. Batch runs endpoints (GET /api/batches, GET /api/batches/{batch_id}).
4. Metrics and dashboard summaries (GET /api/metrics/dashboard, /api/dashboard/summary, conditions).
5. History and adaptive intelligence overviews (GET /api/history/overview, records, adaptive overview).
6. System diagnostics and model status (GET /api/system/models, logs).
7. Read-only safety: verifies zero state mutation on database entities.
"""

import uuid
from datetime import datetime, timezone
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.models import (
    Task,
    ExperimentalCondition,
    ExperimentBatch,
    ExperimentalRun,
    AgentExecutionRecord,
    PerformanceMeasurement,
    TeamSelectionDecision,
    DecisionExplanation,
    EvaluationResult,
    HistoricalPerformanceRecord,
)


def _seed_test_execution_graph(session: Session) -> ExperimentalRun:
    """Helper to seed a complete execution graph in test_db_session for read validation."""
    # Ensure condition exists
    cond = session.query(ExperimentalCondition).filter_by(id="GROUP_A").first()
    if not cond:
        cond = ExperimentalCondition(
            id="GROUP_A",
            name="Fixed Baseline Pipeline",
            description="Control baseline condition",
            historical_memory_enabled=False,
            selection_policy="FIXED_PIPELINE",
        )
        session.add(cond)

    # Create task
    task = Task(
        task_key=f"TEST-TASK-{uuid.uuid4().hex[:6]}",
        title="Sample Synthesis Task for Read Verification",
        prompt="Analyze the empirical evidence and formulate structured findings.",
        category="Synthesis & Summarization",
        complexity_level=2,
        protocol_split="CALIBRATION",
        deterministic_constraints={"max_words": 500},
    )
    session.add(task)
    session.flush()

    # Create batch
    batch = ExperimentBatch(
        name="Test Verification Batch",
        description="Batch for read API contract testing",
        status="OPEN",
    )
    session.add(batch)
    session.flush()

    # Create run
    run = ExperimentalRun(
        task_id=task.id,
        condition_id=cond.id,
        batch_id=batch.id,
        run_number=1,
        status="COMPLETED",
        final_output="# Synthesized Report\nKey evidence indicates strong convergence.",
        started_at=datetime.now(timezone.utc),
        completed_at=datetime.now(timezone.utc),
    )
    session.add(run)
    session.flush()

    # Agent executions
    rec1 = AgentExecutionRecord(
        run_id=run.id,
        agent_name="Researcher",
        execution_order=1,
        latency_ms=1200,
        prompt_tokens=400,
        completion_tokens=250,
        status="COMPLETED",
        output_payload={"findings": ["finding 1", "finding 2"]},
    )
    rec2 = AgentExecutionRecord(
        run_id=run.id,
        agent_name="Writer",
        execution_order=2,
        latency_ms=1800,
        prompt_tokens=650,
        completion_tokens=350,
        status="COMPLETED",
        output_payload={"draft": "Structured document content"},
    )
    session.add_all([rec1, rec2])

    # Performance measurement
    pm = PerformanceMeasurement(
        run_id=run.id,
        wall_clock_ms=3050,
        total_prompt_tokens=1050,
        total_completion_tokens=600,
        total_tokens=1650,
        constraint_success=True,
        constraint_details={"max_words": True},
        rubric_quality_score=0.88,
        rubric_correctness=0.90,
        rubric_completeness=0.85,
        rubric_coherence=0.89,
        rubric_relevance=0.88,
    )
    session.add(pm)

    # Decision & Explanation
    decision = TeamSelectionDecision(
        run_id=run.id,
        task_id=task.id,
        condition_id=cond.id,
        selected_topology=["Researcher", "Writer"],
        confidence_score=0.95,
    )
    session.add(decision)
    session.flush()

    explanation = DecisionExplanation(
        decision_id=decision.id,
        justification_text="Selected 2-agent configuration based on task complexity tier 2.",
    )
    session.add(explanation)

    # Evaluation Result
    eval_res = EvaluationResult(
        run_id=run.id,
        evaluator_type="AUTOMATED",
        evaluation_sequence=1,
        rubric_quality_score=0.88,
        rubric_correctness=0.90,
        rubric_completeness=0.85,
        rubric_coherence=0.89,
        rubric_relevance=0.88,
        constraint_success=True,
        task_success=True,
        task_success_reason="All rubric anchors exceeded threshold and constraints satisfied.",
        status="SUCCESS",
    )
    session.add(eval_res)
    session.commit()
    return run


class TestTaskCatalogEndpoints:
    """Verifies task catalog retrieval, filtering, and lookup."""

    def test_get_benchmark_catalog(self, test_client: TestClient):
        resp = test_client.get("/api/benchmark/catalog")
        assert resp.status_code == 200
        data = resp.json()
        assert "metadata" in data
        assert "tasks" in data
        assert len(data["tasks"]) == 60
        assert data["metadata"]["total_tasks"] == 60

    def test_list_tasks(self, test_client: TestClient):
        resp = test_client.get("/api/tasks")
        assert resp.status_code == 200
        tasks = resp.json()
        assert isinstance(tasks, list)
        assert len(tasks) >= 60
        # Verify first item matches domain model
        t0 = tasks[0]
        assert "taskId" in t0
        assert "title" in t0
        assert "domain" in t0
        assert "complexity" in t0
        assert "split" in t0
        assert "constraints" in t0

    def test_list_tasks_filtering(self, test_client: TestClient):
        # Filter by complexity level 1
        resp = test_client.get("/api/tasks?complexity_level=1")
        assert resp.status_code == 200
        tasks = resp.json()
        assert len(tasks) > 0
        for t in tasks:
            assert t["complexity"] == "low"

        # Filter by protocol split
        resp_calib = test_client.get("/api/tasks?protocol_split=CALIBRATION")
        assert resp_calib.status_code == 200
        for t in resp_calib.json():
            assert t["split"] == "calibration"

    def test_get_task_by_id_and_key(self, test_client: TestClient):
        # Lookup known benchmark task
        resp = test_client.get("/api/tasks/AETHER-TASK-001")
        assert resp.status_code == 200
        data = resp.json()
        assert data["taskId"] == "AETHER-TASK-001"
        assert "Bitwise" in data["title"]

        # Lookup nonexistent task
        resp_404 = test_client.get("/api/tasks/NONEXISTENT-TASK-KEY")
        assert resp_404.status_code == 404


class TestExecutionHistoryEndpoints:
    """Verifies runs listing, detailed inspection, trace handoffs, and evaluations."""

    def test_list_runs_and_detail(self, test_client: TestClient, test_db_session: Session):
        run = _seed_test_execution_graph(test_db_session)

        # 1. List runs
        resp = test_client.get("/api/runs")
        assert resp.status_code == 200
        runs = resp.json()
        assert len(runs) >= 1
        matched = [r for r in runs if r["runId"] == str(run.id)]
        assert len(matched) == 1
        r0 = matched[0]
        assert r0["group"] == "A"
        assert r0["status"] == "completed"
        assert r0["totalLatencyMs"] == 3050
        assert r0["totalTokens"] == 1650
        assert len(r0["steps"]) == 2
        assert len(r0["handoffs"]) == 1
        assert r0["handoffs"][0]["from"] == "researcher"
        assert r0["handoffs"][0]["to"] == "writer"

        # 2. Detail lookup
        resp_detail = test_client.get(f"/api/runs/{run.id}")
        assert resp_detail.status_code == 200
        d = resp_detail.json()
        assert d["runId"] == str(run.id)
        assert d["rationale"] is not None
        assert d["rationale"]["summary"] == "Selected 2-agent configuration based on task complexity tier 2."
        assert d["evaluation"] is not None
        assert d["evaluation"]["taskSuccess"] is True

        # 3. Traces endpoint
        resp_traces = test_client.get(f"/api/runs/{run.id}/traces")
        assert resp_traces.status_code == 200
        traces = resp_traces.json()
        assert traces["run_id"] == str(run.id)
        assert len(traces["steps"]) == 2
        assert len(traces["handoffs"]) == 1

        # 4. Evaluation endpoint
        resp_eval = test_client.get(f"/api/runs/{run.id}/evaluation")
        assert resp_eval.status_code == 200
        eval_data = resp_eval.json()
        assert eval_data["run_id"] == str(run.id)
        assert len(eval_data["evaluations"]) >= 1

    def test_run_not_found(self, test_client: TestClient):
        fake_id = str(uuid.uuid4())
        resp = test_client.get(f"/api/runs/{fake_id}")
        assert resp.status_code == 404


class TestBatchEndpoints:
    """Verifies experiment batch listing and detail retrieval."""

    def test_batches_empty_and_populated(self, test_client: TestClient, test_db_session: Session):
        # Initial query (empty or seeded)
        resp = test_client.get("/api/batches")
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)

        # Seed run and batch
        run = _seed_test_execution_graph(test_db_session)
        batch_id = str(run.batch_id)

        resp_populated = test_client.get("/api/batches")
        assert resp_populated.status_code == 200
        batches = resp_populated.json()
        matched = [b for b in batches if b["id"] == batch_id]
        assert len(matched) == 1
        assert matched[0]["total_runs"] == 1
        assert matched[0]["completed_runs"] == 1

        # Specific batch detail
        resp_detail = test_client.get(f"/api/batches/{batch_id}")
        assert resp_detail.status_code == 200
        detail = resp_detail.json()
        assert detail["id"] == batch_id
        assert len(detail["runs"]) == 1

    def test_batch_not_found(self, test_client: TestClient):
        fake_id = str(uuid.uuid4())
        resp = test_client.get(f"/api/batches/{fake_id}")
        assert resp.status_code == 404


class TestMetricsAndDashboardEndpoints:
    """Verifies KPI calculations, condition summaries, and live aggregates."""

    def test_dashboard_summary(self, test_client: TestClient, test_db_session: Session):
        _seed_test_execution_graph(test_db_session)

        for path in ["/api/dashboard/summary", "/api/metrics/dashboard"]:
            resp = test_client.get(path)
            assert resp.status_code == 200
            data = resp.json()
            assert data["totalRuns"] >= 1
            assert data["succeeded"] >= 1
            assert len(data["agentUtilization"]) == 4
            assert len(data["groups"]) == 3
            # Group A should have positive runs
            grp_a = next(g for g in data["groups"] if g["group"] == "A")
            assert grp_a["runs"] >= 1
            assert grp_a["successRate"] == 1.0

    def test_condition_metrics(self, test_client: TestClient):
        resp = test_client.get("/api/metrics/conditions")
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)


class TestAdaptiveAndHistoryEndpoints:
    """Verifies experience store, cold start tracking, posteriors, and heatmaps."""

    def test_history_and_adaptive_overviews(self, test_client: TestClient, test_db_session: Session):
        _seed_test_execution_graph(test_db_session)

        # 1. History records (initially empty)
        resp_records = test_client.get("/api/history/records")
        assert resp_records.status_code == 200
        assert isinstance(resp_records.json(), list)

        # 2. History overview
        resp_hist = test_client.get("/api/history/overview")
        assert resp_hist.status_code == 200
        hist_data = resp_hist.json()
        assert len(hist_data["agents"]) == 4
        assert len(hist_data["heatmap"]) == 16  # 4 roles x 4 domains
        assert hist_data["repetitionBarrier"]["status"] == "not_met"

        # 3. Adaptive overview
        resp_adap = test_client.get("/api/adaptive/overview")
        assert resp_adap.status_code == 200
        adap_data = resp_adap.json()
        assert adap_data["coldStart"] is True  # 0 historical records
        assert adap_data["eligibleEvidence"] == 0
        assert len(adap_data["posteriors"]) == 4
        assert len(adap_data["decisions"]) >= 1


class TestSystemDiagnosticsEndpoints:
    """Verifies system models and log retrieval."""

    def test_system_models(self, test_client: TestClient):
        resp = test_client.get("/api/system/models")
        assert resp.status_code == 200
        models = resp.json()
        assert isinstance(models, list)
        names = [m["name"] for m in models]
        assert "qwen2.5:7b" in names

    def test_system_logs(self, test_client: TestClient, test_db_session: Session):
        _seed_test_execution_graph(test_db_session)
        resp = test_client.get("/api/system/logs")
        assert resp.status_code == 200
        logs = resp.json()
        assert isinstance(logs, list)
        assert len(logs) >= 1
        for log in logs:
            assert "at" in log
            assert "level" in log
            assert "message" in log


class TestReadOnlySafety:
    """Enforces strict read-only behavior: queries must not mutate database state."""

    def test_zero_state_mutation(self, test_client: TestClient, test_db_session: Session):
        _seed_test_execution_graph(test_db_session)

        # Record initial row counts
        initial_runs = test_db_session.query(ExperimentalRun).count()
        initial_tasks = test_db_session.query(Task).count()
        initial_records = test_db_session.query(HistoricalPerformanceRecord).count()
        initial_batches = test_db_session.query(ExperimentBatch).count()

        # Perform comprehensive read sweep across all read endpoints
        read_endpoints = [
            "/api/benchmark/catalog",
            "/api/tasks",
            "/api/runs",
            "/api/batches",
            "/api/dashboard/summary",
            "/api/metrics/dashboard",
            "/api/metrics/conditions",
            "/api/history/records",
            "/api/history/overview",
            "/api/adaptive/overview",
            "/api/system/models",
            "/api/system/logs",
        ]
        for ep in read_endpoints:
            r = test_client.get(ep)
            assert r.status_code == 200, f"Read endpoint {ep} returned status {r.status_code}"

        # Verify exact counts remain identical
        assert test_db_session.query(ExperimentalRun).count() == initial_runs
        assert test_db_session.query(Task).count() == initial_tasks
        assert test_db_session.query(HistoricalPerformanceRecord).count() == initial_records
        assert test_db_session.query(ExperimentBatch).count() == initial_batches

