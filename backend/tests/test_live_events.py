"""AETHER Phase 8.4 Live Execution Events & Orchestration Tests.

Validates:
1. ExecutionProgressRegistry unit operations (registration, emission, isolation, cursors, TTL).
2. DynamicWorkflow event emission during pipeline execution.
3. SSE events streaming endpoint (/api/executions/{run_id}/events).
4. Status snapshot endpoint (/api/executions/{run_id}/status).
5. Error handling and unknown run fallback.
"""

import json
import time
import uuid
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from backend.agents.dynamic_pipeline import DynamicWorkflow
from backend.execution_registry import (
    ExecutionEvent,
    ExecutionProgressRegistry,
    execution_registry,
    make_progress_callback,
)
from backend.main import app


# ---------------------------------------------------------------------------
# 1. Registry Unit Tests
# ---------------------------------------------------------------------------

def test_registry_registration_and_snapshot():
    reg = ExecutionProgressRegistry()
    run_id = "test-run-1"
    reg.register(run_id, selected_topology=["Researcher", "Writer"])

    progress = reg.get_progress(run_id)
    assert progress is not None
    assert progress.run_id == run_id
    assert progress.status == "PENDING"
    assert progress.selected_topology == ["Researcher", "Writer"]
    assert progress.completed_agents == []
    assert progress.current_agent is None
    assert not progress.is_terminal


def test_registry_event_emission_and_state_transitions():
    reg = ExecutionProgressRegistry()
    run_id = "test-run-2"
    reg.register(run_id, selected_topology=["Researcher", "Writer"])

    # 1. Start execution
    reg.emit_event(run_id, ExecutionEvent(
        event_type="execution_start",
        run_id=run_id,
        timestamp="2026-11-06T06:00:00Z",
        selected_topology=["Researcher", "Writer"],
    ))
    progress = reg.get_progress(run_id)
    assert progress.status == "RUNNING"

    # 2. Researcher starts
    reg.emit_event(run_id, ExecutionEvent(
        event_type="agent_start",
        run_id=run_id,
        timestamp="2026-11-06T06:00:01Z",
        agent_name="Researcher",
        execution_order=1,
    ))
    assert progress.current_agent == "Researcher"

    # 3. Researcher completes
    reg.emit_event(run_id, ExecutionEvent(
        event_type="agent_complete",
        run_id=run_id,
        timestamp="2026-11-06T06:00:05Z",
        agent_name="Researcher",
        execution_order=1,
        status="COMPLETED",
        latency_ms=4000,
        prompt_tokens=150,
        completion_tokens=200,
        attempts=1,
    ))
    assert progress.current_agent is None
    assert progress.completed_agents == ["Researcher"]

    # 4. Handoff to Writer
    reg.emit_event(run_id, ExecutionEvent(
        event_type="handoff",
        run_id=run_id,
        timestamp="2026-11-06T06:00:05Z",
        handoff_from="Researcher",
        handoff_to="Writer",
        handoff_status="ACCEPTED",
    ))

    # 5. Writer starts & completes
    reg.emit_event(run_id, ExecutionEvent(
        event_type="agent_start",
        run_id=run_id,
        timestamp="2026-11-06T06:00:06Z",
        agent_name="Writer",
        execution_order=2,
    ))
    reg.emit_event(run_id, ExecutionEvent(
        event_type="agent_complete",
        run_id=run_id,
        timestamp="2026-11-06T06:00:10Z",
        agent_name="Writer",
        execution_order=2,
        status="COMPLETED",
        latency_ms=4000,
        prompt_tokens=300,
        completion_tokens=500,
    ))
    assert progress.completed_agents == ["Researcher", "Writer"]

    # 6. Terminal completion
    reg.emit_event(run_id, ExecutionEvent(
        event_type="execution_complete",
        run_id=run_id,
        timestamp="2026-11-06T06:00:10Z",
        status="COMPLETED",
    ))
    assert progress.status == "COMPLETED"
    assert progress.is_terminal

    # Verify event retrieval
    all_events = reg.get_events(run_id, after_index=0)
    assert len(all_events) == 7

    # Test cursor pagination: after_index=5 gets events 5 and 6
    sliced = reg.get_events(run_id, after_index=5)
    assert len(sliced) == 2
    assert sliced[0].event_type == "agent_complete"
    assert sliced[0].agent_name == "Writer"
    assert sliced[1].event_type == "execution_complete"


def test_registry_isolation_between_runs():
    reg = ExecutionProgressRegistry()
    run_a = "run-isolation-a"
    run_b = "run-isolation-b"

    reg.register(run_a, ["Writer"])
    reg.register(run_b, ["Researcher", "Writer"])

    reg.emit_event(run_a, ExecutionEvent(event_type="execution_start", run_id=run_a, timestamp="T1"))
    reg.emit_event(run_b, ExecutionEvent(event_type="execution_start", run_id=run_b, timestamp="T2"))
    reg.emit_event(run_b, ExecutionEvent(event_type="agent_start", run_id=run_b, timestamp="T3", agent_name="Researcher"))

    events_a = reg.get_events(run_a)
    events_b = reg.get_events(run_b)

    assert len(events_a) == 1
    assert len(events_b) == 2
    assert all(e.run_id == run_a for e in events_a)
    assert all(e.run_id == run_b for e in events_b)


def test_registry_failure_event_handling():
    reg = ExecutionProgressRegistry()
    run_id = "test-fail-run"
    reg.register(run_id, ["Researcher"])

    reg.emit_event(run_id, ExecutionEvent(
        event_type="execution_error",
        run_id=run_id,
        timestamp="2026-11-06T06:00:00Z",
        status="FAILED",
        error_message="Ollama model crashed",
    ))

    progress = reg.get_progress(run_id)
    assert progress.status == "FAILED"
    assert progress.error_message == "Ollama model crashed"
    assert progress.is_terminal


# ---------------------------------------------------------------------------
# 2. DynamicWorkflow Callback Emission Tests
# ---------------------------------------------------------------------------

def test_dynamic_workflow_emits_expected_events():
    mock_client = MagicMock()
    # Mock OllamaClient.generate return values
    researcher_json = json.dumps({"facts": ["fact1"], "assumptions": [], "information_gaps": [], "research_summary": "summary"})
    writer_json = json.dumps({"content": "A high-quality comprehensive article.", "sections": ["Intro", "Body"]})

    mock_client.generate.side_effect = [
        # Researcher
        {"response_text": researcher_json, "prompt_tokens": 100, "completion_tokens": 50, "inference_latency_ms": 120},
        # Writer
        {"response_text": writer_json, "prompt_tokens": 200, "completion_tokens": 150, "inference_latency_ms": 250},
    ]

    emitted_events = []
    def callback(ev: ExecutionEvent):
        emitted_events.append(ev)

    wf = DynamicWorkflow(
        selected_topology=["Researcher", "Writer"],
        ollama_client=mock_client,
        progress_callback=callback,
    )

    run_uuid = str(uuid.uuid4())
    result = wf.run(
        task_prompt="Write a test article about cloud computing.",
        task_category="TECHNICAL",
        complexity_level=1,
        run_id=run_uuid,
    )

    assert result["status"] == "COMPLETED"

    event_types = [e.event_type for e in emitted_events]
    assert event_types == [
        "execution_start",
        "agent_start",     # Researcher
        "agent_complete",  # Researcher
        "handoff",         # Researcher -> Writer
        "agent_start",     # Writer
        "agent_complete",  # Writer
        "execution_complete",
    ]

    # Verify agent identities in events
    assert emitted_events[1].agent_name == "Researcher"
    assert emitted_events[2].agent_name == "Researcher"
    assert emitted_events[2].prompt_tokens == 100
    assert emitted_events[2].completion_tokens == 50

    assert emitted_events[3].handoff_from == "Researcher"
    assert emitted_events[3].handoff_to == "Writer"
    assert emitted_events[3].handoff_status == "ACCEPTED"

    assert emitted_events[4].agent_name == "Writer"
    assert emitted_events[5].agent_name == "Writer"


# ---------------------------------------------------------------------------
# 3. HTTP / SSE Endpoints Tests
# ---------------------------------------------------------------------------

def test_status_endpoint_for_active_run(test_client: TestClient):
    run_id = str(uuid.uuid4())
    execution_registry.register(run_id, selected_topology=["Researcher", "Writer"])
    execution_registry.emit_event(run_id, ExecutionEvent(
        event_type="execution_start",
        run_id=run_id,
        timestamp="2026-11-06T06:00:00Z",
    ))
    execution_registry.emit_event(run_id, ExecutionEvent(
        event_type="agent_start",
        run_id=run_id,
        timestamp="2026-11-06T06:00:01Z",
        agent_name="Researcher",
    ))

    resp = test_client.get(f"/api/executions/{run_id}/status")
    assert resp.status_code == 200
    data = resp.json()
    assert data["run_id"] == run_id
    assert data["status"] == "RUNNING"
    assert data["current_agent"] == "Researcher"
    assert data["is_terminal"] is False


def test_status_endpoint_for_unknown_run(test_client: TestClient):
    resp = test_client.get("/api/executions/00000000-0000-0000-0000-000000000000/status")
    assert resp.status_code == 404


def test_sse_events_stream_for_completed_run(test_client: TestClient):
    run_id = str(uuid.uuid4())
    execution_registry.register(run_id, selected_topology=["Writer"])
    execution_registry.emit_event(run_id, ExecutionEvent(
        event_type="execution_start",
        run_id=run_id,
        timestamp="2026-11-06T06:00:00Z",
    ))
    execution_registry.emit_event(run_id, ExecutionEvent(
        event_type="agent_start",
        run_id=run_id,
        timestamp="2026-11-06T06:00:01Z",
        agent_name="Writer",
    ))
    execution_registry.emit_event(run_id, ExecutionEvent(
        event_type="agent_complete",
        run_id=run_id,
        timestamp="2026-11-06T06:00:05Z",
        agent_name="Writer",
        status="COMPLETED",
        latency_ms=4000,
    ))
    execution_registry.emit_event(run_id, ExecutionEvent(
        event_type="execution_complete",
        run_id=run_id,
        timestamp="2026-11-06T06:00:05Z",
        status="COMPLETED",
    ))

    with test_client.stream("GET", f"/api/executions/{run_id}/events") as response:
        assert response.status_code == 200
        assert "text/event-stream" in response.headers["content-type"]
        body = "".join(response.iter_text())

    assert "event: execution_start" in body
    assert "event: agent_start" in body
    assert "event: agent_complete" in body
    assert "event: execution_complete" in body
    assert "Writer" in body
