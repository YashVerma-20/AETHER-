"""AETHER Regression Tests for Telemetry Consistency and Timestamp Semantics.

Verifies:
1. True UTC calendar timestamps (datetime.now(timezone.utc)) in backend/routes/tasks.py.
2. Prevention of 1970 monotonic epoch artifacts (year >= 2026).
3. Monotonic duration precision preserved via time.perf_counter().
4. Exception and incomplete run lifecycle handling with valid timestamps.
5. Authoritative M-05 wall-clock latency derivation in backend/evaluation/aggregator.py.
6. Legacy PerformanceMeasurement.wall_clock_ms override prevention.
7. Exact agreement between aggregator and historical_worker extraction.
8. Timeout ceiling cap (180,000 ms) and invalid duration rejection.
"""

import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Tuple
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.evaluation.aggregator import (
    TIMEOUT_CEILING_MS,
    aggregate_task_condition,
    extract_run_latency_agg,
)
from backend.evaluation.historical_worker import extract_run_latency
from backend.evaluation.persistence import persist_evaluation_result
from backend.models import (
    AgentExecutionRecord,
    EvaluationResult,
    ExperimentalCondition,
    ExperimentalRun,
    PerformanceMeasurement,
    Task,
)


@pytest.fixture
def test_task_and_condition(test_db_session: Session) -> Tuple[Task, ExperimentalCondition]:
    """Provide an isolated Task and ExperimentalCondition in a transaction savepoint."""
    cond = test_db_session.query(ExperimentalCondition).filter_by(id="GROUP_A").first()
    if not cond:
        cond = ExperimentalCondition(
            id="GROUP_A",
            name="Fixed Baseline Pipeline",
            description="Fixed 4-agent sequential workflow",
            historical_memory_enabled=False,
            selection_policy="FIXED_PIPELINE",
        )
        test_db_session.add(cond)
        test_db_session.flush()

    task = Task(
        task_key=f"TELEMETRY-TEST-{uuid.uuid4().hex[:6].upper()}",
        title="Telemetry Test Task",
        prompt="Verify telemetry and execution timestamps.",
        category="CODING",
        complexity_level=2,
        protocol_split="BENCHMARK",
    )
    test_db_session.add(task)
    test_db_session.flush()

    return task, cond


class TestExecutionTimestampSemantics:
    """Task A: Verification of execution timestamp semantics in backend/routes/tasks.py."""

    @patch("backend.routes.tasks.BaselineWorkflow")
    def test_execute_task_records_utc_calendar_timestamps(
        self, mock_wf_cls, test_client: TestClient, test_db_session: Session
    ):
        """Verify POST /api/tasks/execute records valid UTC calendar timestamps, not 1970 epochs."""
        mock_instance = MagicMock()
        mock_instance.run.return_value = {
            "status": "COMPLETED",
            "error_message": None,
            "final_output": "Telemetry validated output.",
            "reviewer_output": {"passed": True},
            "node_traces": [
                {
                    "agent_name": "Researcher",
                    "execution_order": 1,
                    "status": "COMPLETED",
                    "latency_ms": 150,
                    "prompt_tokens": 50,
                    "completion_tokens": 25,
                }
            ],
        }
        mock_wf_cls.return_value = mock_instance

        before_request = datetime.now(timezone.utc) - timedelta(seconds=1)

        payload = {
            "task_key": f"CALENDAR-TEST-{uuid.uuid4().hex[:6].upper()}",
            "title": "Calendar Timestamp Verification",
            "prompt": "Inspect UTC calendar timestamps.",
            "category": "RESEARCH",
            "complexity_level": 1,
            "persist_to_db": True,
        }
        response = test_client.post("/api/tasks/execute", json=payload)
        after_request = datetime.now(timezone.utc) + timedelta(seconds=1)

        assert response.status_code == 200
        data = response.json()
        assert data["run_id"] is not None

        # Inspect persisted ExperimentalRun record
        run = test_db_session.query(ExperimentalRun).filter_by(id=data["run_id"]).first()
        assert run is not None
        assert run.started_at is not None
        assert run.completed_at is not None

        # 1. Year must be modern calendar year (not epoch January 1970)
        assert run.started_at.year >= 2026
        assert run.completed_at.year >= 2026

        # 2. Timestamps must fall within test window
        assert before_request <= run.started_at <= after_request
        assert before_request <= run.completed_at <= after_request
        assert run.completed_at >= run.started_at

        # 3. Monotonic duration alignment
        duration_ms = (run.completed_at - run.started_at).total_seconds() * 1000
        assert abs(duration_ms - data["total_wall_clock_ms"]) < 50

        # Cleanup within test session
        test_db_session.query(EvaluationResult).filter_by(run_id=run.id).delete()
        test_db_session.delete(run.task)
        test_db_session.commit()

    @patch("backend.routes.tasks.BaselineWorkflow")
    def test_failed_execution_path_persists_valid_calendar_timestamps(
        self, mock_wf_cls, test_client: TestClient, test_db_session: Session
    ):
        """Verify that an execution crash persists FAILED run with valid UTC timestamps."""
        mock_instance = MagicMock()
        mock_instance.run.side_effect = RuntimeError("Fatal LLM runner disconnect simulation")
        mock_wf_cls.return_value = mock_instance

        before_request = datetime.now(timezone.utc) - timedelta(seconds=1)

        payload = {
            "task_key": f"FAILED-TEST-{uuid.uuid4().hex[:6].upper()}",
            "title": "Failed Run Persistence Test",
            "prompt": "Test crash handling and timestamp persistence.",
            "category": "CODING",
            "complexity_level": 3,
            "persist_to_db": True,
        }
        response = test_client.post("/api/tasks/execute", json=payload)
        after_request = datetime.now(timezone.utc) + timedelta(seconds=1)

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "FAILED"
        assert "Fatal LLM runner disconnect simulation" in data["error_message"]
        assert data["run_id"] is not None

        # Inspect persisted ExperimentalRun record
        run = test_db_session.query(ExperimentalRun).filter_by(id=data["run_id"]).first()
        assert run is not None
        assert run.status == "FAILED"
        assert run.started_at is not None
        assert run.completed_at is not None
        assert run.started_at.year >= 2026
        assert run.completed_at.year >= 2026
        assert before_request <= run.started_at <= after_request
        assert before_request <= run.completed_at <= after_request
        assert run.completed_at >= run.started_at

        # Cleanup
        test_db_session.query(EvaluationResult).filter_by(run_id=run.id).delete()
        test_db_session.delete(run.task)
        test_db_session.commit()

    @patch("backend.routes.tasks.BaselineWorkflow")
    def test_failed_execution_without_db_persistence(
        self, mock_wf_cls, test_client: TestClient, test_db_session: Session
    ):
        """Verify that when persist_to_db is False, crash returns FAILED response without DB insertion."""
        mock_instance = MagicMock()
        mock_instance.run.side_effect = ValueError("Non-persisted pipeline error")
        mock_wf_cls.return_value = mock_instance

        payload = {
            "task_key": f"NO-DB-FAIL-{uuid.uuid4().hex[:6].upper()}",
            "title": "No-DB Crash Test",
            "prompt": "Test non-persisted crash return structure.",
            "category": "ANALYSIS",
            "complexity_level": 1,
            "persist_to_db": False,
        }
        response = test_client.post("/api/tasks/execute", json=payload)
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "FAILED"
        assert data["task_id"] is None
        assert data["run_id"] is None
        assert "Non-persisted pipeline error" in data["error_message"]
        assert data["total_wall_clock_ms"] >= 0


class TestAggregatorLatencyHarmonization:
    """Task B: Verification of authoritative M-05 latency calculation and harmonization."""

    def test_valid_timestamps_produce_expected_m05(
        self, test_db_session: Session, test_task_and_condition: Tuple[Task, ExperimentalCondition]
    ):
        """Verify valid timestamps produce exact expected M-05 in aggregator and worker."""
        task, condition = test_task_and_condition
        t0 = datetime.now(timezone.utc)

        # Run 1: 10,000 ms
        run1 = ExperimentalRun(
            task_id=task.id,
            condition_id=condition.id,
            run_number=1,
            status="COMPLETED",
            started_at=t0,
            completed_at=t0 + timedelta(seconds=10),
        )
        test_db_session.add(run1)
        test_db_session.flush()
        persist_evaluation_result(test_db_session, run1.id, "AUTOMATED", rubric_quality_score=0.9, task_success=True)

        # Run 2: 20,000 ms
        run2 = ExperimentalRun(
            task_id=task.id,
            condition_id=condition.id,
            run_number=2,
            status="COMPLETED",
            started_at=t0,
            completed_at=t0 + timedelta(seconds=20),
        )
        test_db_session.add(run2)
        test_db_session.flush()
        persist_evaluation_result(test_db_session, run2.id, "AUTOMATED", rubric_quality_score=0.8, task_success=True)

        # Run 3: 30,000 ms
        run3 = ExperimentalRun(
            task_id=task.id,
            condition_id=condition.id,
            run_number=3,
            status="COMPLETED",
            started_at=t0,
            completed_at=t0 + timedelta(seconds=30),
        )
        test_db_session.add(run3)
        test_db_session.flush()
        persist_evaluation_result(test_db_session, run3.id, "AUTOMATED", rubric_quality_score=0.7, task_success=True)

        agg = aggregate_task_condition(test_db_session, task.id, condition.id, scheduled_repetitions=3)

        # Mean latency: (10000 + 20000 + 30000) / 3 = 20000.0 ms
        assert agg.mean_latency_ms == 20000.0
        assert agg.std_latency_ms == 10000.0

    def test_missing_started_at_produces_unavailable_m05(
        self, test_db_session: Session, test_task_and_condition: Tuple[Task, ExperimentalCondition]
    ):
        """Verify that missing started_at produces unavailable M-05 (None) in aggregator and worker."""
        task, condition = test_task_and_condition
        t0 = datetime.now(timezone.utc)

        run = ExperimentalRun(
            task_id=task.id,
            condition_id=condition.id,
            run_number=1,
            status="COMPLETED",
            started_at=None,
            completed_at=t0 + timedelta(seconds=10),
        )
        test_db_session.add(run)
        test_db_session.flush()
        persist_evaluation_result(test_db_session, run.id, "AUTOMATED", rubric_quality_score=0.85, task_success=True)

        assert extract_run_latency_agg(run) is None
        assert extract_run_latency(run) is None

        agg = aggregate_task_condition(test_db_session, task.id, condition.id, scheduled_repetitions=1)
        assert agg.mean_latency_ms is None
        assert agg.std_latency_ms is None

    def test_missing_completed_at_produces_unavailable_m05(
        self, test_db_session: Session, test_task_and_condition: Tuple[Task, ExperimentalCondition]
    ):
        """Verify that missing completed_at produces unavailable M-05 (None) in aggregator and worker."""
        task, condition = test_task_and_condition
        t0 = datetime.now(timezone.utc)

        run = ExperimentalRun(
            task_id=task.id,
            condition_id=condition.id,
            run_number=1,
            status="COMPLETED",
            started_at=t0,
            completed_at=None,
        )
        test_db_session.add(run)
        test_db_session.flush()
        persist_evaluation_result(test_db_session, run.id, "AUTOMATED", rubric_quality_score=0.85, task_success=True)

        assert extract_run_latency_agg(run) is None
        assert extract_run_latency(run) is None

        agg = aggregate_task_condition(test_db_session, task.id, condition.id, scheduled_repetitions=1)
        assert agg.mean_latency_ms is None
        assert agg.std_latency_ms is None

    def test_non_positive_durations_rejected(
        self, test_db_session: Session, test_task_and_condition: Tuple[Task, ExperimentalCondition]
    ):
        """Verify that non-positive durations (zero and negative) are rejected by both services."""
        task, condition = test_task_and_condition
        t0 = datetime.now(timezone.utc)

        # Zero duration: completed_at == started_at
        run_zero = ExperimentalRun(
            task_id=task.id,
            condition_id=condition.id,
            run_number=1,
            status="COMPLETED",
            started_at=t0,
            completed_at=t0,
        )
        test_db_session.add(run_zero)
        test_db_session.flush()

        assert extract_run_latency_agg(run_zero) is None
        assert extract_run_latency(run_zero) is None

        # Negative duration: completed_at < started_at
        run_neg = ExperimentalRun(
            task_id=task.id,
            condition_id=condition.id,
            run_number=2,
            status="COMPLETED",
            started_at=t0,
            completed_at=t0 - timedelta(seconds=5),
        )
        test_db_session.add(run_neg)
        test_db_session.flush()

        assert extract_run_latency_agg(run_neg) is None
        assert extract_run_latency(run_neg) is None

        # Aggregator treats cell with only invalid durations as having None latency
        persist_evaluation_result(test_db_session, run_zero.id, "AUTOMATED", rubric_quality_score=0.8, task_success=True)
        persist_evaluation_result(test_db_session, run_neg.id, "AUTOMATED", rubric_quality_score=0.7, task_success=True)
        agg = aggregate_task_condition(test_db_session, task.id, condition.id, scheduled_repetitions=2)
        assert agg.mean_latency_ms is None

    def test_legacy_wall_clock_cannot_override_valid_timestamps(
        self, test_db_session: Session, test_task_and_condition: Tuple[Task, ExperimentalCondition]
    ):
        """Verify that when timestamps exist, conflicting PerformanceMeasurement.wall_clock_ms is ignored."""
        task, condition = test_task_and_condition
        t0 = datetime.now(timezone.utc)

        # Timestamp duration: 15,000 ms
        # Conflicting legacy wall_clock_ms: 99,999 ms
        run1 = ExperimentalRun(
            task_id=task.id,
            condition_id=condition.id,
            run_number=1,
            status="COMPLETED",
            started_at=t0,
            completed_at=t0 + timedelta(seconds=15),
        )
        test_db_session.add(run1)
        test_db_session.flush()

        # Add conflicting legacy measurement
        pm = PerformanceMeasurement(run_id=run1.id, wall_clock_ms=99999, total_tokens=500)
        test_db_session.add(pm)

        persist_evaluation_result(test_db_session, run1.id, "AUTOMATED", rubric_quality_score=0.85, task_success=True)

        agg = aggregate_task_condition(test_db_session, task.id, condition.id, scheduled_repetitions=1)

        # Authoritative timestamps must govern: 15,000.0 ms, NOT 99,999.0 ms
        assert agg.mean_latency_ms == 15000.0
        assert agg.mean_latency_ms != 99999.0
        assert extract_run_latency_agg(run1) == 15000.0
        assert extract_run_latency(run1) == 15000

    def test_legacy_measurements_cannot_rescue_missing_timestamps(
        self, test_db_session: Session, test_task_and_condition: Tuple[Task, ExperimentalCondition]
    ):
        """Verify that legacy PerformanceMeasurement.wall_clock_ms CANNOT rescue missing timestamps."""
        task, condition = test_task_and_condition

        # Both timestamps absent
        run1 = ExperimentalRun(
            task_id=task.id,
            condition_id=condition.id,
            run_number=1,
            status="COMPLETED",
            started_at=None,
            completed_at=None,
        )
        test_db_session.add(run1)
        test_db_session.flush()

        pm = PerformanceMeasurement(run_id=run1.id, wall_clock_ms=12500, total_tokens=400)
        test_db_session.add(pm)
        persist_evaluation_result(test_db_session, run1.id, "AUTOMATED", rubric_quality_score=0.8, task_success=True)

        # Neither aggregator nor worker may use legacy measurement
        assert extract_run_latency_agg(run1) is None
        assert extract_run_latency(run1) is None

        agg = aggregate_task_condition(test_db_session, task.id, condition.id, scheduled_repetitions=1)
        assert agg.mean_latency_ms is None
        assert agg.std_latency_ms is None

    def test_aggregator_and_historical_worker_latency_agreement_across_cases(
        self, test_db_session: Session, test_task_and_condition: Tuple[Task, ExperimentalCondition]
    ):
        """Verify that aggregator and historical_worker strictly agree on all valid and invalid cases."""
        task, condition = test_task_and_condition
        t0 = datetime.now(timezone.utc)

        # Case 1: Valid sub-second / millisecond duration
        run_valid = ExperimentalRun(
            task_id=task.id,
            condition_id=condition.id,
            run_number=1,
            status="COMPLETED",
            started_at=t0,
            completed_at=t0 + timedelta(seconds=12, milliseconds=345),
        )
        # Case 2: Missing started_at
        run_no_start = ExperimentalRun(
            task_id=task.id,
            condition_id=condition.id,
            run_number=2,
            status="COMPLETED",
            started_at=None,
            completed_at=t0 + timedelta(seconds=10),
        )
        # Case 3: Missing completed_at
        run_no_end = ExperimentalRun(
            task_id=task.id,
            condition_id=condition.id,
            run_number=3,
            status="COMPLETED",
            started_at=t0,
            completed_at=None,
        )
        # Case 4: Non-positive (negative duration)
        run_negative = ExperimentalRun(
            task_id=task.id,
            condition_id=condition.id,
            run_number=4,
            status="COMPLETED",
            started_at=t0,
            completed_at=t0 - timedelta(seconds=1),
        )
        # Case 5: Duration exceeding 180,000 ms ceiling
        run_over_ceiling = ExperimentalRun(
            task_id=task.id,
            condition_id=condition.id,
            run_number=5,
            status="COMPLETED",
            started_at=t0,
            completed_at=t0 + timedelta(seconds=250),
        )

        test_db_session.add_all([run_valid, run_no_start, run_no_end, run_negative, run_over_ceiling])
        test_db_session.flush()

        # Comparisons
        assert extract_run_latency(run_valid) == 12345
        assert extract_run_latency_agg(run_valid) == 12345.0
        assert float(extract_run_latency(run_valid)) == extract_run_latency_agg(run_valid)

        assert extract_run_latency(run_no_start) is None
        assert extract_run_latency_agg(run_no_start) is None

        assert extract_run_latency(run_no_end) is None
        assert extract_run_latency_agg(run_no_end) is None

        assert extract_run_latency(run_negative) is None
        assert extract_run_latency_agg(run_negative) is None

        assert extract_run_latency(run_over_ceiling) == 180000
        assert extract_run_latency_agg(run_over_ceiling) == 180000.0

    def test_timeout_ceiling_and_timed_out_run_behavior(
        self, test_db_session: Session, test_task_and_condition: Tuple[Task, ExperimentalCondition]
    ):
        """Verify that duration exceeding 180,000 ms is capped and TIMED_OUT status receives ceiling."""
        task, condition = test_task_and_condition
        t0 = datetime.now(timezone.utc)

        # 1. Run exceeding ceiling
        run_over = ExperimentalRun(
            task_id=task.id,
            condition_id=condition.id,
            run_number=1,
            status="COMPLETED",
            started_at=t0,
            completed_at=t0 + timedelta(seconds=250),
        )
        test_db_session.add(run_over)
        test_db_session.flush()
        persist_evaluation_result(test_db_session, run_over.id, "AUTOMATED", rubric_quality_score=0.7, task_success=True)

        agg = aggregate_task_condition(test_db_session, task.id, condition.id, scheduled_repetitions=1)
        assert agg.mean_latency_ms == float(TIMEOUT_CEILING_MS)
        assert agg.mean_latency_ms == 180000.0

        # 2. Run with status == TIMED_OUT gets 180,000 ms ceiling in aggregator
        run_timeout = ExperimentalRun(
            task_id=task.id,
            condition_id=condition.id,
            run_number=2,
            status="TIMED_OUT",
            started_at=t0,
            completed_at=t0 + timedelta(seconds=190),
        )
        test_db_session.add(run_timeout)
        test_db_session.flush()

        agg2 = aggregate_task_condition(test_db_session, task.id, condition.id, scheduled_repetitions=2)
        # Both runs contribute 180,000 ms
        assert agg2.mean_latency_ms == 180000.0
        assert agg2.failed_evaluations_count == 1

    def test_aggregator_failed_runs_latency_inclusion(
        self, test_db_session: Session, test_task_and_condition: Tuple[Task, ExperimentalCondition]
    ):
        """Verify that FAILED runs with valid timestamps have their latency included in cell aggregate."""
        task, condition = test_task_and_condition
        t0 = datetime.now(timezone.utc)

        # Run 1: FAILED after 8 seconds
        run1 = ExperimentalRun(
            task_id=task.id,
            condition_id=condition.id,
            run_number=1,
            status="FAILED",
            started_at=t0,
            completed_at=t0 + timedelta(seconds=8),
            error_message="Agent loop execution aborted",
        )
        test_db_session.add(run1)
        test_db_session.flush()

        agg = aggregate_task_condition(test_db_session, task.id, condition.id, scheduled_repetitions=1)

        assert agg.failed_evaluations_count == 1
        assert agg.mean_latency_ms == 8000.0

