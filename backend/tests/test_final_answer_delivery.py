"""Tests for Final Answer Delivery, Generation, and Response Alignment (Phase 8.4.1).

Validates:
1. TaskExecutionResponse schema guarantees final_answer, deliverable, and final_output.
2. GET /api/runs/{run_id} exposes final_answer, deliverable, and final_output consistently.
3. Execution progress registry and SSE events convey final_answer on execution_complete.
4. Fail-closed safety: missing Writer deliverable refuses to fabricate a final answer.
5. Incomplete or failed pipeline refuses to return a successful final answer.
"""

import uuid
from datetime import datetime, timezone
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.execution_registry import ExecutionEvent, ExecutionProgressRegistry
from backend.models import (
    AgentExecutionRecord,
    ExperimentBatch,
    ExperimentalCondition,
    ExperimentalRun,
    PerformanceMeasurement,
    Task,
)
from backend.routes.common import format_execution_run_response
from backend.schemas import ExecutionRunDetailResponse, TaskExecutionResponse


def _create_seeded_run(
    session: Session,
    status: str = "COMPLETED",
    final_output: str = "# Final Deliverable\nValidated multi-agent synthesis.",
) -> ExperimentalRun:
    """Helper to seed an experimental run with known deliverable for verification."""
    cond = session.query(ExperimentalCondition).filter_by(id="GROUP_A").first()
    if not cond:
        cond = ExperimentalCondition(
            id="GROUP_A",
            name="Baseline Pipeline",
            description="Control condition",
            historical_memory_enabled=False,
            selection_policy="FIXED_PIPELINE",
        )
        session.add(cond)
        session.flush()

    task = Task(
        task_key=f"ANS-TASK-{uuid.uuid4().hex[:6]}",
        title="Final Answer Verification Task",
        prompt="Explain the core mechanism of adaptive multi-agent teaming.",
        category="Synthesis & Summarization",
        complexity_level=2,
        protocol_split="CALIBRATION",
    )
    session.add(task)
    session.flush()

    run = ExperimentalRun(
        task_id=task.id,
        condition_id=cond.id,
        run_number=1,
        status=status,
        final_output=final_output if status == "COMPLETED" else None,
        started_at=datetime.now(timezone.utc),
        completed_at=datetime.now(timezone.utc) if status == "COMPLETED" else None,
    )
    session.add(run)
    session.flush()

    rec_writer = AgentExecutionRecord(
        run_id=run.id,
        agent_name="Writer",
        execution_order=1,
        latency_ms=1500,
        prompt_tokens=500,
        completion_tokens=300,
        status="COMPLETED" if status == "COMPLETED" else "FAILED",
        output_payload={"content": final_output} if status == "COMPLETED" else None,
    )
    session.add(rec_writer)

    pm = PerformanceMeasurement(
        run_id=run.id,
        wall_clock_ms=2500,
        total_prompt_tokens=500,
        total_completion_tokens=300,
        total_tokens=800,
        constraint_success=(status == "COMPLETED"),
    )
    session.add(pm)
    session.commit()
    session.refresh(run)
    return run


def test_task_execution_response_schema_fields():
    """Verify TaskExecutionResponse includes final_answer, deliverable, and final_output."""
    resp = TaskExecutionResponse(
        task_id="t-123",
        run_id="r-456",
        condition_id="GROUP_A",
        status="COMPLETED",
        total_wall_clock_ms=3200,
        total_tokens=650,
        final_output="Detailed final answer",
        final_answer="Detailed final answer",
        deliverable="Detailed final answer",
    )
    assert resp.final_output == "Detailed final answer"
    assert resp.final_answer == "Detailed final answer"
    assert resp.deliverable == "Detailed final answer"


def test_format_execution_run_response_aligns_all_final_answer_aliases(test_db_session: Session):
    """Verify format_execution_run_response populates deliverable, final_answer, final_output, and finalAnswer."""
    expected_text = "# Multi-Agent Synthesis\nHere is the verified research report."
    run = _create_seeded_run(test_db_session, status="COMPLETED", final_output=expected_text)

    detail = format_execution_run_response(run)
    assert isinstance(detail, ExecutionRunDetailResponse)
    assert detail.deliverable == expected_text
    assert detail.final_answer == expected_text
    assert detail.final_output == expected_text
    assert detail.finalAnswer == expected_text
    assert detail.status == "completed"


def test_get_run_detail_api_returns_final_answer(test_client: TestClient, test_db_session: Session):
    """Verify GET /api/runs/{run_id} endpoint returns deliverable and final_answer."""
    expected_text = "# Multi-Agent Synthesis\nHere is the verified research report."
    run = _create_seeded_run(test_db_session, status="COMPLETED", final_output=expected_text)

    resp = test_client.get(f"/api/runs/{run.id}")
    assert resp.status_code == 200
    data = resp.json()

    assert data["deliverable"] == expected_text
    assert data["final_answer"] == expected_text
    assert data["final_output"] == expected_text
    assert data["status"] == "completed"


def test_failed_run_does_not_deliver_fabricated_answer(test_client: TestClient, test_db_session: Session):
    """Verify a failed run has None for final_answer and deliverable."""
    run = _create_seeded_run(test_db_session, status="FAILED", final_output="")

    resp = test_client.get(f"/api/runs/{run.id}")
    assert resp.status_code == 200
    data = resp.json()

    assert data["deliverable"] is None
    assert data["final_answer"] is None
    assert data["final_output"] is None
    assert data["status"] == "failed"


def test_execution_registry_captures_final_answer_on_completion():
    """Verify execution registry captures and serializes final_answer in events and progress."""
    registry = ExecutionProgressRegistry()
    run_id = f"test-run-{uuid.uuid4().hex[:8]}"
    registry.register(run_id, selected_topology=["Researcher", "Analyst", "Writer", "Reviewer"])

    expected_answer = "# Final Reviewed Content\nEvidence-based answer."
    event = ExecutionEvent(
        event_type="execution_complete",
        run_id=run_id,
        timestamp=datetime.now(timezone.utc).isoformat(),
        status="COMPLETED",
        final_output=expected_answer,
        final_answer=expected_answer,
    )

    registry.emit_event(run_id, event)
    progress = registry.get_progress(run_id)

    assert progress is not None
    assert progress.status == "COMPLETED"
    assert progress.final_output == expected_answer
    assert progress.final_answer == expected_answer

    event_dict = event.to_dict()
    assert event_dict["final_output"] == expected_answer
    assert event_dict["final_answer"] == expected_answer
