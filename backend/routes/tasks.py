"""AETHER Task Execution and Agent Workflow Routes.

Exposes endpoints to trigger the baseline Group A multi-agent workflow:
- POST /api/tasks/execute: Execute the fixed 4-agent workflow (Researcher -> Analyst -> Writer -> Reviewer)
  with live timing, token capture, safe error handling, and PostgreSQL persistence.
"""

import logging
import time
import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.agents.pipeline import BaselineWorkflow
from backend.database import get_db
from backend.models import (
    Task,
    ExperimentalCondition,
    ExperimentalRun,
    AgentExecutionRecord,
    PerformanceMeasurement,
    TeamSelectionDecision,
    DecisionExplanation,
)
from backend.schemas import (
    TaskExecutionRequest,
    TaskExecutionResponse,
    AgentOutputSummary,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/tasks", tags=["Task Execution & Multi-Agent Workflows"])


def ensure_group_a_condition(db: Session) -> ExperimentalCondition:
    """Ensure GROUP_A condition exists in database."""
    cond = db.query(ExperimentalCondition).filter_by(id="GROUP_A").first()
    if not cond:
        cond = ExperimentalCondition(
            id="GROUP_A",
            name="Fixed Baseline Pipeline",
            description="Fixed 4-agent sequential workflow: Researcher -> Analyst -> Writer -> Reviewer",
            historical_memory_enabled=False,
            selection_policy="FIXED_PIPELINE",
        )
        db.add(cond)
        db.commit()
        db.refresh(cond)
    return cond


@router.post(
    "/execute",
    response_model=TaskExecutionResponse,
    status_code=status.HTTP_200_OK,
    summary="Execute baseline multi-agent workflow (Group A)",
)
def execute_task(
    payload: TaskExecutionRequest,
    db: Session = Depends(get_db),
) -> TaskExecutionResponse:
    """Execute the fixed 4-agent pipeline for a submitted task prompt.

    Orchestrates:
      Researcher -> Analyst -> Writer -> Reviewer
    Captures node-level latencies, measured tokens, and reviewer pass/fail verdict.
    Persists run records to PostgreSQL under Group A if persist_to_db is True.
    """
    t_start = time.perf_counter()
    workflow = BaselineWorkflow()

    # 1. Execute LangGraph Workflow
    try:
        pipeline_result = workflow.run(
            task_prompt=payload.prompt,
            task_category=payload.category,
            complexity_level=payload.complexity_level,
            deterministic_constraints=payload.deterministic_constraints,
        )
    except Exception as exc:
        logger.error("Pipeline invocation crashed: %s", exc)
        total_time_ms = int((time.perf_counter() - t_start) * 1000)
        return TaskExecutionResponse(
            condition_id="GROUP_A",
            status="FAILED",
            total_wall_clock_ms=total_time_ms,
            error_message=f"Pipeline invocation error: {exc}",
        )

    t_end = time.perf_counter()
    total_wall_clock_ms = int((t_end - t_start) * 1000)

    # 2. Extract telemetry and results
    node_traces = pipeline_result.get("node_traces", [])
    overall_status = pipeline_result.get("status", "COMPLETED")
    error_message = pipeline_result.get("error_message")
    final_output = pipeline_result.get("final_output")

    reviewer_output = pipeline_result.get("reviewer_output") or {}
    reviewer_passed = reviewer_output.get("passed")

    # Aggregate measured tokens (remain None if unrecorded)
    total_prompt_tokens = 0
    total_completion_tokens = 0
    has_token_data = False

    agent_summaries = []
    for trace in node_traces:
        p_tok = trace.get("prompt_tokens")
        c_tok = trace.get("completion_tokens")
        if p_tok is not None:
            total_prompt_tokens += p_tok
            has_token_data = True
        if c_tok is not None:
            total_completion_tokens += c_tok
            has_token_data = True

        agent_summaries.append(
            AgentOutputSummary(
                agent_name=trace.get("agent_name", "Unknown"),
                execution_order=trace.get("execution_order", 0),
                status=trace.get("status", "UNKNOWN"),
                latency_ms=trace.get("latency_ms", 0),
                prompt_tokens=p_tok,
                completion_tokens=c_tok,
                structured_output=trace.get("structured_output"),
                error_message=trace.get("error_message"),
            )
        )

    total_tokens = (total_prompt_tokens + total_completion_tokens) if has_token_data else None
    reported_prompt_tokens = total_prompt_tokens if has_token_data else None
    reported_completion_tokens = total_completion_tokens if has_token_data else None

    # 3. Database Persistence (if enabled)
    task_id_str = None
    run_id_str = None

    if payload.persist_to_db:
        try:
            cond = ensure_group_a_condition(db)

            # Check or create Task record
            task_key = payload.task_key or f"TASK-{uuid.uuid4().hex[:8].upper()}"
            task_title = payload.title or f"{payload.category} Task: {payload.prompt[:40]}..."
            
            task = db.query(Task).filter_by(task_key=task_key).first()
            if not task:
                task = Task(
                    task_key=task_key,
                    title=task_title,
                    prompt=payload.prompt,
                    category=payload.category,
                    complexity_level=payload.complexity_level,
                    protocol_split=payload.protocol_split,
                    deterministic_constraints=payload.deterministic_constraints,
                )
                db.add(task)
                db.flush()

            task_id_str = str(task.id)

            # Calculate next run_number for (task_id, condition_id)
            existing_runs_count = (
                db.query(ExperimentalRun)
                .filter_by(task_id=task.id, condition_id="GROUP_A")
                .count()
            )
            run_number = existing_runs_count + 1

            # Create ExperimentalRun record
            run = ExperimentalRun(
                task_id=task.id,
                condition_id="GROUP_A",
                run_number=run_number,
                status=overall_status,
                model_id="qwen2.5:7b",
                model_quantization="Q4_K_M",
                context_window=4096,
                temperature=0.2,
                final_output=final_output,
                error_message=error_message,
                started_at=datetime.fromtimestamp(t_start, timezone.utc),
                completed_at=datetime.fromtimestamp(t_end, timezone.utc),
            )
            db.add(run)
            db.flush()
            run_id_str = str(run.id)

            # Insert AgentExecutionRecords
            for trace in node_traces:
                agent_rec = AgentExecutionRecord(
                    run_id=run.id,
                    agent_name=trace.get("agent_name", "Unknown"),
                    execution_order=trace.get("execution_order", 0),
                    prompt_tokens=trace.get("prompt_tokens"),
                    completion_tokens=trace.get("completion_tokens"),
                    latency_ms=trace.get("latency_ms"),
                    status=trace.get("status", "COMPLETED"),
                    output_payload=trace.get("structured_output"),
                )
                db.add(agent_rec)

            # Insert PerformanceMeasurement
            rubric_data = reviewer_output.get("rubric_assessment", {})
            measurement = PerformanceMeasurement(
                run_id=run.id,
                wall_clock_ms=total_wall_clock_ms,
                total_prompt_tokens=reported_prompt_tokens,
                total_completion_tokens=reported_completion_tokens,
                total_tokens=total_tokens,
                constraint_success=reviewer_passed,
                constraint_details=reviewer_output.get("issues_detected"),
                rubric_correctness=rubric_data.get("correctness_score"),
                rubric_completeness=rubric_data.get("completeness_score"),
                rubric_coherence=rubric_data.get("coherence_score"),
                evaluated_by="REVIEWER_AGENT",
            )
            db.add(measurement)

            # Insert Baseline TeamSelectionDecision (Fixed Group A policy)
            decision = TeamSelectionDecision(
                run_id=run.id,
                task_id=task.id,
                condition_id="GROUP_A",
                selected_topology=["Researcher", "Analyst", "Writer", "Reviewer"],
                candidate_topologies=[["Researcher", "Analyst", "Writer", "Reviewer"]],
                confidence_score=1.0,
            )
            db.add(decision)
            db.flush()

            # Insert DecisionExplanation for traceability
            explanation = DecisionExplanation(
                decision_id=decision.id,
                justification_text="Group A baseline requires execution of the fixed four-agent pipeline.",
                rule_rationale="Fixed baseline invariant.",
            )
            db.add(explanation)

            db.commit()
            logger.info("Successfully persisted run %s for task %s to PostgreSQL", run_id_str, task_id_str)
        except Exception as db_exc:
            db.rollback()
            logger.error("Failed to persist execution run to database: %s", db_exc)
            # Do not crash the API response; report the persistence error
            if not error_message:
                error_message = f"Execution succeeded but DB persistence encountered an issue: {db_exc}"

    return TaskExecutionResponse(
        task_id=task_id_str,
        run_id=run_id_str,
        condition_id="GROUP_A",
        status=overall_status,
        total_wall_clock_ms=total_wall_clock_ms,
        total_tokens=total_tokens,
        total_prompt_tokens=reported_prompt_tokens,
        total_completion_tokens=reported_completion_tokens,
        final_output=final_output,
        reviewer_passed=reviewer_passed,
        agent_outputs=agent_summaries,
        error_message=error_message,
    )

