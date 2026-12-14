"""AETHER Live Execution Events Router (Phase 8.4).

Provides Server-Sent Events (SSE) streaming for real-time agent execution
monitoring. Streams agent transitions, active nodes, handoffs, latency,
and tokens as they occur.

Endpoints:
- GET /api/executions/{run_id}/events: SSE stream of ExecutionEvents
- GET /api/executions/{run_id}/status: Snapshot JSON of current execution state
"""

import asyncio
import json
import logging
from typing import Any, AsyncGenerator, Dict, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from sse_starlette.sse import EventSourceResponse, ServerSentEvent

from backend.database import get_db
from backend.execution_registry import ExecutionEvent, execution_registry
from backend.models import ExperimentalRun, AgentExecutionRecord

logger = logging.getLogger("aether.events")

router = APIRouter(prefix="/api/executions", tags=["Live Execution Events"])


# Maximum seconds the SSE stream will stay open without completion before timing out
STREAM_TIMEOUT_SECONDS = 15 * 60  # 15 minutes


async def _event_generator(
    run_id: str,
    after_index: int,
    request: Request,
    db: Session,
) -> AsyncGenerator[ServerSentEvent, None]:
    """Asynchronous generator yielding ServerSentEvents for a given run_id."""
    cursor = after_index
    elapsed = 0.0
    poll_interval = 0.35  # seconds

    # Check if run is known in the in-memory registry (allow up to 4.0s grace period for startup)
    wait_time = 0.0
    while not execution_registry.is_registered(run_id) and wait_time < 4.0:
        await asyncio.sleep(0.2)
        wait_time += 0.2

    in_registry = execution_registry.is_registered(run_id)

    if not in_registry:
        # Check if this run exists in the database as a completed historical run
        try:
            run_uuid = UUID(run_id)
            db_run = db.scalars(
                select(ExperimentalRun).where(ExperimentalRun.id == run_uuid)
            ).first()
        except (ValueError, TypeError):
            db_run = None

        if db_run is None:
            # Run not found anywhere
            yield ServerSentEvent(
                data=json.dumps({
                    "event_type": "execution_error",
                    "run_id": run_id,
                    "error_message": f"Run {run_id} not found in active executions or database.",
                }),
                event="execution_error",
                id=str(cursor),
            )
            return

        # Synthesize historical events from DB record
        agent_execs = sorted(db_run.agent_executions, key=lambda a: a.execution_order)
        topology = [a.agent_name for a in agent_execs]

        # 1. execution_start
        yield ServerSentEvent(
            data=json.dumps({
                "event_type": "execution_start",
                "run_id": run_id,
                "timestamp": db_run.started_at.isoformat() if db_run.started_at else "",
                "selected_topology": topology,
            }),
            event="execution_start",
            id=str(cursor),
        )
        cursor += 1

        # 2. agent events and handoffs
        for i, a in enumerate(agent_execs):
            # Handoff from previous agent if applicable
            if i > 0:
                prev_agent = agent_execs[i - 1].agent_name
                yield ServerSentEvent(
                    data=json.dumps({
                        "event_type": "handoff",
                        "run_id": run_id,
                        "timestamp": a.created_at.isoformat() if a.created_at else "",
                        "handoff_from": prev_agent,
                        "handoff_to": a.agent_name,
                        "handoff_status": "ACCEPTED" if a.status == "COMPLETED" else "REJECTED",
                    }),
                    event="handoff",
                    id=str(cursor),
                )
                cursor += 1

            # agent_start
            yield ServerSentEvent(
                data=json.dumps({
                    "event_type": "agent_start",
                    "run_id": run_id,
                    "timestamp": a.created_at.isoformat() if a.created_at else "",
                    "agent_name": a.agent_name,
                    "execution_order": a.execution_order,
                }),
                event="agent_start",
                id=str(cursor),
            )
            cursor += 1

            # agent_complete or agent_failure
            event_type = "agent_complete" if a.status == "COMPLETED" else "agent_failure"
            yield ServerSentEvent(
                data=json.dumps({
                    "event_type": event_type,
                    "run_id": run_id,
                    "timestamp": a.created_at.isoformat() if a.created_at else "",
                    "agent_name": a.agent_name,
                    "execution_order": a.execution_order,
                    "status": a.status,
                    "latency_ms": a.latency_ms,
                    "prompt_tokens": a.prompt_tokens,
                    "completion_tokens": a.completion_tokens,
                    "attempts": 1,
                    "error_message": None,
                }),
                event=event_type,
                id=str(cursor),
            )
            cursor += 1

        # 3. execution_complete or execution_error
        terminal_type = "execution_complete" if db_run.status == "COMPLETED" else "execution_error"
        terminal_payload = {
            "event_type": terminal_type,
            "run_id": run_id,
            "timestamp": db_run.completed_at.isoformat() if db_run.completed_at else "",
            "status": db_run.status,
        }
        if terminal_type == "execution_complete":
            terminal_payload["final_output"] = db_run.final_output
            terminal_payload["final_answer"] = db_run.final_output
            terminal_payload["deliverable"] = db_run.final_output
        yield ServerSentEvent(
            data=json.dumps(terminal_payload),
            event=terminal_type,
            id=str(cursor),
        )
        return

    # Stream from active in-memory registry
    while elapsed < STREAM_TIMEOUT_SECONDS:
        if await request.is_disconnected():
            logger.info("Client disconnected from SSE stream for run %s", run_id)
            break

        events = execution_registry.get_events(run_id, after_index=cursor)
        for ev in events:
            yield ServerSentEvent(
                data=json.dumps(ev.to_dict()),
                event=ev.event_type,
                id=str(cursor),
            )
            cursor += 1

        # Terminal condition: run has finished and all events delivered
        if execution_registry.is_terminal(run_id):
            remaining = execution_registry.get_events(run_id, after_index=cursor)
            for ev in remaining:
                yield ServerSentEvent(
                    data=json.dumps(ev.to_dict()),
                    event=ev.event_type,
                    id=str(cursor),
                )
                cursor += 1
            break

        await asyncio.sleep(poll_interval)
        elapsed += poll_interval


@router.get(
    "/{run_id}/events",
    summary="Subscribe to live execution events via SSE",
    description="Streams Server-Sent Events representing real-time execution transitions, agent nodes, handoffs, and telemetry.",
)
async def stream_execution_events(
    run_id: str,
    request: Request,
    after: int = Query(default=0, ge=0, description="Resume event stream after cursor index"),
    db: Session = Depends(get_db),
):
    """Server-Sent Events endpoint for live execution visualization."""
    return EventSourceResponse(
        _event_generator(run_id=run_id, after_index=after, request=request, db=db),
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get(
    "/{run_id}/status",
    summary="Get current execution status snapshot",
    description="Returns JSON snapshot of in-memory execution state, or persisted DB run status.",
)
def get_execution_status(
    run_id: str,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Return JSON status snapshot of an active or completed run."""
    progress = execution_registry.get_progress(run_id)
    if progress is not None:
        return {
            "run_id": progress.run_id,
            "status": progress.status,
            "selected_topology": progress.selected_topology,
            "completed_agents": progress.completed_agents,
            "current_agent": progress.current_agent,
            "error_message": progress.error_message,
            "event_count": len(progress.events),
            "is_terminal": progress.is_terminal,
            "final_output": progress.final_output,
            "final_answer": progress.final_answer,
            "deliverable": progress.final_output,
        }

    # Fallback to database
    try:
        run_uuid = UUID(run_id)
        db_run = db.scalars(
            select(ExperimentalRun).where(ExperimentalRun.id == run_uuid)
        ).first()
    except (ValueError, TypeError):
        db_run = None

    if db_run is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Execution run '{run_id}' not found.",
        )

    agent_names = [a.agent_name for a in sorted(db_run.agent_executions, key=lambda a: a.execution_order)]
    return {
        "run_id": str(db_run.id),
        "status": db_run.status,
        "selected_topology": agent_names,
        "completed_agents": [a.agent_name for a in db_run.agent_executions if a.status == "COMPLETED"],
        "current_agent": None,
        "error_message": None,
        "event_count": len(db_run.agent_executions) * 2 + 2,
        "is_terminal": True,
        "final_output": db_run.final_output,
        "final_answer": db_run.final_output,
        "deliverable": db_run.final_output,
    }


@router.post(
    "/{run_id}/events",
    summary="Publish an execution event into the registry",
    description="Internal/test endpoint allowing external emitters or test runners to publish execution events.",
)
def publish_execution_event(run_id: str, event: Dict[str, Any]) -> Dict[str, Any]:
    """Publish a progress event into the in-memory registry."""
    from datetime import datetime, timezone

    if not execution_registry.is_registered(run_id):
        topology = event.get("selected_topology") or []
        execution_registry.register(run_id, selected_topology=topology)

    ev = ExecutionEvent(
        event_type=event.get("event_type", "custom"),
        run_id=run_id,
        timestamp=event.get("timestamp") or datetime.now(timezone.utc).isoformat(),
        agent_name=event.get("agent_name"),
        execution_order=event.get("execution_order"),
        latency_ms=event.get("latency_ms"),
        prompt_tokens=event.get("prompt_tokens"),
        completion_tokens=event.get("completion_tokens"),
        status=event.get("status"),
        error_message=event.get("error_message"),
        attempts=event.get("attempts"),
        handoff_from=event.get("handoff_from"),
        handoff_to=event.get("handoff_to"),
        handoff_status=event.get("handoff_status"),
        selected_topology=event.get("selected_topology"),
    )
    execution_registry.emit_event(run_id, ev)
    return {"status": "ok", "run_id": run_id, "event_type": ev.event_type}
