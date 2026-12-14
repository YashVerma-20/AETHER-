"""AETHER Execution History and Runs Routes.

Provides read-only access to technical replicate runs, telemetry,
agent trace handoffs, and multi-dimensional evaluation results.
"""

import uuid
from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from backend.database import get_db
from backend.execution_registry import execution_registry
from backend.models import ExperimentalRun, EvaluationResult
from backend.schemas import (
    ExecutionRunDetailResponse,
    RunTracesResponse,
    RunEvaluationDetailResponse,
    AgentStepSchema,
    LogEntrySchema,
)
from backend.routes.common import format_execution_run_response

router = APIRouter(prefix="/api/runs", tags=["Execution History & Replicate Runs"])


@router.get("", response_model=List[ExecutionRunDetailResponse])
def list_runs(
    limit: int = 50,
    offset: int = 0,
    condition_id: Optional[str] = None,
    task_id: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """List execution runs with joined telemetry, agent steps, and evaluations.
    
    Supports pagination and filtering by experimental condition or task.
    Ordered chronologically with newest executions first.
    """
    query = (
        db.query(ExperimentalRun)
        .options(
            joinedload(ExperimentalRun.task),
            joinedload(ExperimentalRun.condition),
            joinedload(ExperimentalRun.agent_executions),
            joinedload(ExperimentalRun.performance_measurement),
            joinedload(ExperimentalRun.decision),
            joinedload(ExperimentalRun.evaluations),
        )
        .order_by(ExperimentalRun.created_at.desc())
    )

    if condition_id:
        clean_cond = condition_id.upper()
        query = query.filter(ExperimentalRun.condition_id.ilike(f"%{clean_cond}%"))

    if task_id:
        try:
            val_uuid = uuid.UUID(task_id)
            query = query.filter(ExperimentalRun.task_id == val_uuid)
        except (ValueError, AttributeError):
            # Check by task_key on joined Task
            query = query.join(ExperimentalRun.task).filter(ExperimentalRun.task.has(task_key=task_id))

    runs = query.offset(offset).limit(limit).all()
    return [format_execution_run_response(r) for r in runs]


@router.get("/{run_id}", response_model=ExecutionRunDetailResponse)
def get_run(run_id: str, db: Session = Depends(get_db)):
    """Retrieve full execution record, node-level telemetry, and evaluation for a run."""
    try:
        val_uuid = uuid.UUID(run_id)
        run = (
            db.query(ExperimentalRun)
            .options(
                joinedload(ExperimentalRun.task),
                joinedload(ExperimentalRun.condition),
                joinedload(ExperimentalRun.agent_executions),
                joinedload(ExperimentalRun.performance_measurement),
                joinedload(ExperimentalRun.decision),
                joinedload(ExperimentalRun.evaluations),
            )
            .filter(ExperimentalRun.id == val_uuid)
            .first()
        )
    except (ValueError, AttributeError):
        run = None

    if not run:
        prog = execution_registry.get_progress(run_id)
        if prog:
            steps = []
            for idx, role in enumerate(prog.selected_topology or ["Researcher", "Analyst", "Writer", "Reviewer"]):
                r_lower = role.lower()
                is_completed = role in prog.completed_agents
                is_current = (role == prog.current_agent)
                step_status = "completed" if is_completed else ("running" if is_current else "pending")
                steps.append(AgentStepSchema(
                    role=r_lower,
                    order=idx + 1,
                    status=step_status,
                    latencyMs=None,
                    tokensIn=None,
                    tokensOut=None,
                    attempts=1,
                ))
            ans = prog.final_answer or prog.final_output
            return ExecutionRunDetailResponse(
                runId=run_id,
                taskTitle="Active Multi-Agent Execution",
                group="CUSTOM",
                status=prog.status.lower(),
                createdAt=datetime.now(timezone.utc).isoformat(),
                steps=steps,
                handoffs=[],
                deliverable=ans,
                final_answer=ans,
                final_output=ans,
                finalAnswer=ans,
                logs=[
                    LogEntrySchema(
                        at=e.timestamp,
                        level="INFO" if e.event_type != "execution_error" else "ERROR",
                        message=f"[{e.event_type.upper()}] {e.error_message or ''}".strip(),
                    )
                    for e in prog.events[-20:]
                ],
                run_id=run_id,
                condition_id="CUSTOM",
            )
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Execution run with ID '{run_id}' was not found in active executions or database.",
        )

    return format_execution_run_response(run)


@router.get("/{run_id}/traces", response_model=RunTracesResponse)
def get_run_traces(run_id: str, db: Session = Depends(get_db)):
    """Retrieve fine-grained agent execution traces, order, and handoff pairs for a run."""
    run_resp = get_run(run_id=run_id, db=db)
    return RunTracesResponse(
        run_id=run_resp.runId,
        steps=run_resp.steps,
        handoffs=run_resp.handoffs,
    )


@router.get("/{run_id}/evaluation", response_model=RunEvaluationDetailResponse)
def get_run_evaluation(run_id: str, db: Session = Depends(get_db)):
    """Retrieve multi-dimensional evaluation results, rubric breakdown, and constraint status."""
    try:
        val_uuid = uuid.UUID(run_id)
        run = (
            db.query(ExperimentalRun)
            .options(
                joinedload(ExperimentalRun.performance_measurement),
                joinedload(ExperimentalRun.evaluations),
            )
            .filter(ExperimentalRun.id == val_uuid)
            .first()
        )
    except (ValueError, AttributeError):
        run = None

    if not run:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Evaluation for run ID '{run_id}' was not found in database.",
        )

    run_resp = format_execution_run_response(run)
    raw_evals = []
    for ev in run.evaluations:
        raw_evals.append({
            "id": str(ev.id),
            "evaluator_type": ev.evaluator_type,
            "sequence": ev.evaluation_sequence,
            "rubric_quality_score": ev.rubric_quality_score,
            "rubric_correctness": ev.rubric_correctness,
            "rubric_completeness": ev.rubric_completeness,
            "rubric_coherence": ev.rubric_coherence,
            "rubric_relevance": ev.rubric_relevance,
            "constraint_success": ev.constraint_success,
            "task_success": ev.task_success,
            "status": ev.status,
            "created_at": ev.created_at.isoformat() if ev.created_at else None,
        })

    return RunEvaluationDetailResponse(
        run_id=str(run.id),
        evaluation=run_resp.evaluation,
        evaluations=raw_evals,
    )

