"""AETHER Phase 8.4.1.3 Execution Request, Run Registration, and Recovery Lifecycle Tests.

Validates:
1. Valid CUSTOM execution request validation and async acceptance.
2. Invalid controlled condition (GROUP_A) for ad-hoc task rejects with HTTP 400.
3. Backend rejection behavior (400 returned, run not admitted).
4. Authoritative backend-generated run ID is returned in the response.
5. Run is registered in execution_registry with PENDING status before workflow starts.
6. Active run is retrievable via GET /api/runs/{run_id} before database persistence.
7. Unknown run ID returns HTTP 404 with explicit message.
8. Failed run exposes genuine error state and error message in registry and GET response.
9. Deliverable and Final Answer aliases are properly populated on active running representation.
"""

import uuid
from unittest.mock import MagicMock
import pytest
from fastapi import BackgroundTasks, HTTPException
from pydantic import ValidationError

from backend.execution_registry import (
    ExecutionEvent,
    ExecutionProgressRegistry,
    execution_registry,
)
from backend.routes.runs import get_run
from backend.routes.tasks import _execute_task_internal
from backend.schemas import (
    TaskExecutionRequest,
    TaskExecutionResponse,
    ExecutionRunDetailResponse,
)


def _make_mock_db(db_run=None):
    """Helper to create a mock db session that returns db_run or None on queries."""
    mock_db = MagicMock()
    mock_db.query.return_value.filter_by.return_value.first.return_value = db_run
    mock_db.query.return_value.options.return_value.filter.return_value.first.return_value = db_run
    return mock_db


def test_valid_custom_execution_request_async_acceptance():
    """Verify that a valid CUSTOM request in async_mode is accepted and returns a backend run ID."""
    mock_db = _make_mock_db(None)
    mock_bg = MagicMock(spec=BackgroundTasks)

    req = TaskExecutionRequest(
        prompt="Explain the difference between heuristic and adaptive team selection in AETHER.",
        condition_id="CUSTOM",
        category="TECHNOLOGY",
        complexity_level=2,
        evaluator_type="AUTOMATED",
        persist_to_db=False,
        async_mode=True,
    )

    resp = _execute_task_internal(req, db=mock_db, background_tasks=mock_bg)

    assert isinstance(resp, TaskExecutionResponse)
    assert resp.status == "PENDING"
    assert resp.condition_id == "CUSTOM"
    assert resp.run_id is not None
    # Verify UUID format
    val_uuid = uuid.UUID(resp.run_id)
    assert str(val_uuid) == resp.run_id
    assert resp.total_wall_clock_ms == 0
    # Verify background task was scheduled
    mock_bg.add_task.assert_called_once()
    # Verify registered in execution registry immediately
    prog = execution_registry.get_progress(resp.run_id)
    assert prog is not None
    assert prog.status == "PENDING"


def test_invalid_controlled_condition_for_adhoc_task_rejected_with_http_400():
    """Verify that an ad-hoc custom prompt requesting GROUP_A is rejected with HTTP 400 (Rule B1)."""
    mock_db = _make_mock_db(None)

    req = TaskExecutionRequest(
        prompt="Ad-hoc prompt attempting to claim controlled baseline condition.",
        condition_id="GROUP_A",
        category="TECHNOLOGY",
        complexity_level=1,
        evaluator_type="AUTOMATED",
        persist_to_db=False,
    )

    with pytest.raises(HTTPException) as exc_info:
        _execute_task_internal(req, db=mock_db)

    assert exc_info.value.status_code == 400
    assert "Custom task execution cannot request controlled experimental condition" in exc_info.value.detail
    assert "GROUP_A" in exc_info.value.detail


def test_prompt_too_short_rejected_by_schema():
    """Verify that prompts under 5 characters are rejected by request validation."""
    with pytest.raises(ValidationError) as exc_info:
        TaskExecutionRequest(
            prompt="Test",
            condition_id="CUSTOM",
            evaluator_type="AUTOMATED",
            persist_to_db=False,
        )

    assert "String should have at least 5 characters" in str(exc_info.value)


def test_active_run_retrievable_from_registry_before_database_persistence():
    """Verify GET /api/runs/{run_id} returns HTTP 200 representation for an active in-memory run."""
    run_id = str(uuid.uuid4())
    execution_registry.register(run_id, selected_topology=["Researcher", "Analyst", "Writer", "Reviewer"])
    
    mock_db = _make_mock_db(None)

    resp = get_run(run_id=run_id, db=mock_db)
    assert isinstance(resp, ExecutionRunDetailResponse)
    assert resp.runId == run_id
    assert resp.status == "pending"
    assert len(resp.steps) == 4
    assert [s.role for s in resp.steps] == ["researcher", "analyst", "writer", "reviewer"]
    assert all(s.status == "pending" for s in resp.steps)


def test_active_run_with_final_answer_populates_all_deliverable_aliases():
    """Verify that when registry holds final_answer, get_run exposes deliverable, final_answer, and finalAnswer."""
    run_id = str(uuid.uuid4())
    execution_registry.register(run_id, selected_topology=["Researcher", "Writer"])
    
    answer_text = "# Executive Synthesis\n\nThompson Sampling dynamically balances exploration and exploitation."
    execution_registry.emit_event(
        run_id,
        ExecutionEvent(
            event_type="execution_complete",
            run_id=run_id,
            timestamp="2026-11-20T00:00:00Z",
            status="COMPLETED",
            final_output=answer_text,
            final_answer=answer_text,
        ),
    )

    mock_db = _make_mock_db(None)

    resp = get_run(run_id=run_id, db=mock_db)
    assert resp.status == "completed"
    assert resp.deliverable == answer_text
    assert resp.final_answer == answer_text
    assert resp.finalAnswer == answer_text
    assert resp.final_output == answer_text


def test_failed_active_run_exposes_error_state():
    """Verify that when execution encounters an error, get_run reflects failed status and logs error."""
    run_id = str(uuid.uuid4())
    execution_registry.register(run_id, selected_topology=["Researcher", "Writer"])
    execution_registry.emit_event(
        run_id,
        ExecutionEvent(
            event_type="execution_error",
            run_id=run_id,
            timestamp="2026-11-20T00:00:00Z",
            status="FAILED",
            error_message="Ollama generation failed: 500 Internal Server Error",
        ),
    )

    mock_db = _make_mock_db(None)

    resp = get_run(run_id=run_id, db=mock_db)
    assert resp.status == "failed"
    assert any("500 Internal Server Error" in log.message for log in resp.logs)


def test_unknown_run_id_returns_http_404():
    """Verify that an unknown run ID returns HTTP 404 with the required not found message."""
    unknown_id = str(uuid.uuid4())
    mock_db = _make_mock_db(None)

    with pytest.raises(HTTPException) as exc_info:
        get_run(run_id=unknown_id, db=mock_db)

    assert exc_info.value.status_code == 404
    assert f"Execution run with ID '{unknown_id}' was not found in active executions or database." in exc_info.value.detail
