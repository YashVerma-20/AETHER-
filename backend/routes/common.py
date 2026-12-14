"""Shared serialization helpers for AETHER Read API routes.

Formats SQLAlchemy ORM entities and metadata catalog entries into
standard Pydantic schemas compatible with both the React frontend domain
model and research audit requirements.
"""

import json
from pathlib import Path
from typing import Dict, Any, List, Optional
from datetime import datetime

from backend.models import (
    Task,
    ExperimentalRun,
    AgentExecutionRecord,
    PerformanceMeasurement,
    TeamSelectionDecision,
    EvaluationResult,
)
from backend.schemas import (
    BenchmarkTaskResponse,
    TaskConstraints,
    AgentStepSchema,
    HandoffSchema,
    SelectionCandidateSchema,
    SelectionRationaleSchema,
    RubricScoresSchema,
    EvaluationDetailSchema,
    LogEntrySchema,
    ExecutionRunDetailResponse,
)

BENCHMARK_CATALOG_PATH = Path("metadata/benchmark_catalog_v1.0.json")


def load_benchmark_catalog() -> Dict[str, Any]:
    """Load the authoritative 60-task benchmark catalog from disk."""
    if not BENCHMARK_CATALOG_PATH.exists():
        return {"metadata": {}, "tasks": []}
    with open(BENCHMARK_CATALOG_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def complexity_int_to_str(c: Optional[int]) -> str:
    """Map integer complexity level to frontend domain complexity."""
    if c == 1:
        return "low"
    elif c == 2:
        return "medium"
    elif c == 3:
        return "high"
    return "medium"


def format_task_response(task: Any) -> BenchmarkTaskResponse:
    """Format either a Task model or catalog dictionary into BenchmarkTaskResponse."""
    if isinstance(task, dict):
        task_id = str(task.get("task_id", task.get("task_key", "")))
        task_key = task.get("task_key", task_id)
        title = task.get("title", "")
        domain = task.get("domain", task.get("category", "General"))
        category = task.get("category", domain)
        complexity_int = task.get("complexity_level", 2)
        complexity = complexity_int_to_str(complexity_int)
        raw_split = str(task.get("protocol_split", "CALIBRATION")).upper()
        split = "calibration" if "CALIB" in raw_split else ("held_out" if "HELD" in raw_split else "custom")
        desc = task.get("prompt", "")
        # Truncate description for catalog card preview if needed, or keep full
        short_desc = desc if len(desc) <= 300 else desc[:297] + "..."
        constraints_dict = task.get("deterministic_constraints", {})
        
        return BenchmarkTaskResponse(
            taskId=task_key,
            task_key=task_key,
            title=title,
            domain=domain,
            category=category,
            complexity=complexity,
            complexity_level=complexity_int,
            split=split,
            protocol_split=raw_split,
            status="ready",
            description=short_desc,
            prompt=desc,
            constraints=TaskConstraints(
                maxTokens=constraints_dict.get("max_tokens") or constraints_dict.get("token_budget"),
                maxLatencyMs=constraints_dict.get("max_latency_ms") or constraints_dict.get("latency_budget_ms"),
            ),
            deterministic_constraints=constraints_dict,
        )
    else:
        # Task ORM instance
        task_key = task.task_key
        complexity_int = task.complexity_level
        complexity = complexity_int_to_str(complexity_int)
        raw_split = str(task.protocol_split or "CALIBRATION").upper()
        split = "calibration" if "CALIB" in raw_split else ("held_out" if "HELD" in raw_split else "custom")
        desc = task.prompt or ""
        short_desc = desc if len(desc) <= 300 else desc[:297] + "..."
        constraints_dict = task.deterministic_constraints or {}
        
        return BenchmarkTaskResponse(
            taskId=task_key,
            task_key=task_key,
            title=task.title,
            domain=task.category,
            category=task.category,
            complexity=complexity,
            complexity_level=complexity_int,
            split=split,
            protocol_split=raw_split,
            status="ready",
            description=short_desc,
            prompt=desc,
            constraints=TaskConstraints(
                maxTokens=constraints_dict.get("max_tokens") or constraints_dict.get("token_budget"),
                maxLatencyMs=constraints_dict.get("max_latency_ms") or constraints_dict.get("latency_budget_ms"),
            ),
            deterministic_constraints=constraints_dict,
        )


def condition_to_group(condition_id: Optional[str]) -> str:
    """Normalize condition_id to group A, B, C, or CUSTOM."""
    clean = (condition_id or "A").upper().replace("GROUP_", "").replace("GROUP ", "").strip()
    if clean in ("A", "B", "C"):
        return clean
    return "CUSTOM"


def format_execution_run_response(run: ExperimentalRun) -> ExecutionRunDetailResponse:
    """Format an ExperimentalRun ORM instance into full ExecutionRunDetailResponse."""
    run_id_str = str(run.id)
    task_id_str = run.task.task_key if run.task else (str(run.task_id) if run.task_id else None)
    task_title_str = run.task.title if run.task else "Task Execution"
    group = condition_to_group(run.condition_id)
    status_str = run.status.lower() if run.status else "queued"
    
    created_at_iso = run.created_at.isoformat() if run.created_at else datetime.utcnow().isoformat()
    completed_at_iso = run.completed_at.isoformat() if run.completed_at else None
    
    # Telemetry
    total_latency_ms = None
    total_tokens = None
    if run.performance_measurement:
        total_latency_ms = run.performance_measurement.wall_clock_ms
        total_tokens = run.performance_measurement.total_tokens

    # Agent steps
    steps: List[AgentStepSchema] = []
    executions = sorted(run.agent_executions, key=lambda a: a.execution_order)
    for record in executions:
        role = record.agent_name.lower()
        if "research" in role:
            role = "researcher"
        elif "analys" in role:
            role = "analyst"
        elif "writ" in role:
            role = "writer"
        elif "review" in role:
            role = "reviewer"
            
        out_str = None
        if record.output_payload is not None:
            if isinstance(record.output_payload, str):
                out_str = record.output_payload
            else:
                out_str = json.dumps(record.output_payload, indent=2)

        steps.append(
            AgentStepSchema(
                role=role,
                order=record.execution_order,
                status=record.status.lower() if record.status else "completed",
                attempts=1,
                latencyMs=record.latency_ms,
                tokensIn=record.prompt_tokens,
                tokensOut=record.completion_tokens,
                startedAt=record.created_at.isoformat() if record.created_at else None,
                finishedAt=None,
                error=None,
                output=out_str,
            )
        )

    # Handoffs
    handoffs: List[HandoffSchema] = []
    for i in range(len(steps) - 1):
        s_prev = steps[i]
        s_next = steps[i + 1]
        is_rejected = s_next.status == "failed"
        handoffs.append(
            HandoffSchema(
                from_role=s_prev.role,
                to=s_next.role,
                status="rejected" if is_rejected else "accepted",
                validated=True,
                payloadSummary=None,
            )
        )

    # Rationale
    rationale = None
    if run.decision:
        dec = run.decision
        summary_text = (
            dec.explanation.justification_text
            if dec.explanation and dec.explanation.justification_text
            else f"Team selected by {run.condition_id} policy"
        )
        selected_top = dec.selected_topology or []
        selected_lower = [str(x).lower() for x in selected_top]
        
        candidates = []
        for r in ["researcher", "analyst", "writer", "reviewer"]:
            is_sel = any(r in x for x in selected_lower)
            candidates.append(
                SelectionCandidateSchema(
                    role=r,
                    selected=is_sel,
                    reason="Selected by controller policy" if is_sel else "Omitted by controller policy",
                )
            )

        rationale = SelectionRationaleSchema(
            group=group,
            summary=summary_text,
            coldStart=None,
            evidenceCount=len(dec.historical_case_ids or []) if dec.historical_case_ids else None,
            snapshotId=None,
            candidates=candidates,
        )

    # Evaluation
    evaluation = None
    if run.evaluations:
        ev = run.evaluations[-1]
        ev_status = "evaluated" if ev.status == "SUCCESS" else ("missing" if ev.status == "FAILED" else "pending")
        evaluation = EvaluationDetailSchema(
            status=ev_status,
            taskSuccess=ev.task_success,
            scores=RubricScoresSchema(
                correctness=ev.rubric_correctness,
                completeness=ev.rubric_completeness,
                coherence=ev.rubric_coherence,
                relevance=ev.rubric_relevance,
            ),
            constraintsMet=ev.constraint_success,
            tokenCompleteness="complete" if ev.status == "SUCCESS" else "missing",
            notes=ev.task_success_reason,
        )
    elif run.performance_measurement:
        pm = run.performance_measurement
        ev_status = "evaluated" if pm.rubric_quality_score is not None else "pending"
        evaluation = EvaluationDetailSchema(
            status=ev_status,
            taskSuccess=None,
            scores=RubricScoresSchema(
                correctness=pm.rubric_correctness,
                completeness=pm.rubric_completeness,
                coherence=pm.rubric_coherence,
                relevance=pm.rubric_relevance,
            ),
            constraintsMet=pm.constraint_success,
            tokenCompleteness="complete" if pm.total_tokens is not None else "missing",
            notes=None,
        )

    # Logs
    logs: List[LogEntrySchema] = [
        LogEntrySchema(
            at=created_at_iso,
            level="info",
            agent=None,
            message=f"Run {run_id_str[:8]} initiated for condition {run.condition_id}.",
        )
    ]
    for s in steps:
        logs.append(
            LogEntrySchema(
                at=s.startedAt or created_at_iso,
                level="info" if s.status == "completed" else "error",
                agent=s.role,
                message=f"Agent {s.role.capitalize()} execution {s.status}.",
            )
        )
    if completed_at_iso:
        logs.append(
            LogEntrySchema(
                at=completed_at_iso,
                level="info" if status_str == "completed" else "error",
                agent=None,
                message=f"Run {run_id_str[:8]} finished with status {status_str.upper()}.",
            )
        )
    if run.error_message:
        logs.append(
            LogEntrySchema(
                at=completed_at_iso or created_at_iso,
                level="error",
                agent=None,
                message=run.error_message,
            )
        )

    return ExecutionRunDetailResponse(
        runId=run_id_str,
        taskId=task_id_str,
        taskTitle=task_title_str,
        group=group,
        status=status_str,
        createdAt=created_at_iso,
        completedAt=completed_at_iso,
        totalLatencyMs=total_latency_ms,
        totalTokens=total_tokens,
        steps=steps,
        handoffs=handoffs,
        rationale=rationale,
        evaluation=evaluation,
        deliverable=run.final_output,
        final_answer=run.final_output,
        final_output=run.final_output,
        finalAnswer=run.final_output,
        logs=logs,
        run_id=run_id_str,
        task_id=task_id_str,
        condition_id=run.condition_id,
        total_wall_clock_ms=total_latency_ms,
    )

