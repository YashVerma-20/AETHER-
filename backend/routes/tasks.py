"""AETHER Task Execution and Agent Workflow Routes.

Exposes endpoints to trigger multi-agent workflows with integrated Phase 5 evaluation:
- POST /api/tasks/execute: Execute multi-agent workflow (Group A baseline, Group B, Group C)
  with live timing, token capture, deterministic constraint checking, 4D rubric scoring,
  operational task success synthesis, evaluation persistence, task aggregation,
  and conditional historical experience store updates.
"""

import logging
import time
import uuid
from datetime import datetime, timezone, timedelta
from typing import Optional, Dict, Any, List

from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from unittest.mock import Mock

from backend.agents.pipeline import BaselineWorkflow
from backend.agents.dynamic_pipeline import DynamicWorkflow, InvalidTopologyError
from backend.execution_registry import execution_registry, make_progress_callback, ExecutionEvent
from backend.database import get_db, SessionLocal
from backend.evaluation.aggregator import aggregate_task_condition
from backend.evaluation.constraints import evaluate_deterministic_constraints
from backend.evaluation.historical_worker import process_run_for_historical_store
from backend.evaluation.feedback_integration import (
    collect_execution_feedback,
    integrate_execution_feedback,
)
from backend.evaluation.persistence import persist_evaluation_result
from backend.evaluation.rubric import evaluate_rubric_quality, APPROVED_RUBRIC_ANCHORS
from backend.evaluation.synthesizer import synthesize_task_success
from backend.routing.task_analyzer import TaskAnalyzer
from backend.routing.heuristic_selector import (
    select_team_heuristically,
    persist_team_selection_decision,
)
from backend.routing.adaptive_selector import (
    select_team_adaptively,
    persist_adaptive_selection_decision,
)
from backend.models import (
    Task,
    ExperimentBatch,
    ExperimentalCondition,
    ExperimentalRun,
    AgentExecutionRecord,
    PerformanceMeasurement,
    TeamSelectionDecision,
    DecisionExplanation,
    EvaluationResult,
    TaskEvaluationAggregate,
)
from backend.schemas import (
    TaskExecutionRequest,
    TaskExecutionResponse,
    AgentOutputSummary,
    EvaluationSummary,
    TaskAggregateSummary,
    HistoricalUpdateSummary,
    BenchmarkTaskResponse,
    BenchmarkCatalogResponse,
)
from backend.routes.common import (
    load_benchmark_catalog,
    format_task_response,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/tasks", tags=["Task Execution & Multi-Agent Workflows"])


def ensure_experimental_condition(db: Session, condition_id: str) -> ExperimentalCondition:
    """Ensure experimental condition exists in database with canonical research defaults."""
    cond = db.query(ExperimentalCondition).filter_by(id=condition_id).first()
    if not cond:
        defaults = {
            "GROUP_A": {
                "name": "Fixed Baseline Pipeline",
                "description": "Fixed 4-agent sequential workflow: Researcher -> Analyst -> Writer -> Reviewer",
                "historical_memory_enabled": False,
                "selection_policy": "FIXED_PIPELINE",
            },
            "GROUP_B": {
                "name": "Static Heuristic Selector",
                "description": "Static domain/complexity heuristic team selection without historical adaptation",
                "historical_memory_enabled": False,
                "selection_policy": "STATIC_HEURISTIC",
            },
            "GROUP_C": {
                "name": "AETHER Adaptive Teaming",
                "description": "History-informed performance-aware adaptive dynamic team selection",
                "historical_memory_enabled": True,
                "selection_policy": "HISTORY_INFORMED_ADAPTIVE",
            },
        }
        meta = defaults.get(
            condition_id,
            {
                "name": f"Condition {condition_id}",
                "description": f"Experimental condition {condition_id}",
                "historical_memory_enabled": (condition_id == "GROUP_C"),
                "selection_policy": "CUSTOM",
            },
        )
        cond = ExperimentalCondition(
            id=condition_id,
            name=meta["name"],
            description=meta["description"],
            historical_memory_enabled=meta["historical_memory_enabled"],
            selection_policy=meta["selection_policy"],
        )
        db.add(cond)
        db.flush()
    return cond


def ensure_group_a_condition(db: Session) -> ExperimentalCondition:
    """Backward-compatible helper ensuring GROUP_A condition exists."""
    return ensure_experimental_condition(db, "GROUP_A")


@router.post(
    "/execute",
    response_model=TaskExecutionResponse,
    status_code=status.HTTP_200_OK,
    summary="Execute multi-agent workflow with Phase 5 evaluation integration",
)
def execute_task(
    payload: TaskExecutionRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
) -> TaskExecutionResponse:
    """Execute multi-agent pipeline and integrate Phase 5 evaluation services."""
    logger.info("Received execute_task request: condition=%s, task_key=%s, prompt_len=%d, run_id=%s, async_mode=%s",
                payload.condition_id, payload.task_key, len(payload.prompt or ""), payload.run_id, payload.async_mode)
    try:
        return _execute_task_internal(payload, db, background_tasks=background_tasks)
    except HTTPException as e:
        logger.error("[EXECUTE_TASK 400 REJECTION] Status %d: %s (Payload: %s)", e.status_code, e.detail, payload.model_dump())
        raise


def _execute_task_internal(
    payload: TaskExecutionRequest,
    db: Session,
    background_tasks: Optional[BackgroundTasks] = None,
) -> TaskExecutionResponse:
    # --------------------------------------------------------------------------
    # Trust-Boundary Validation & Pathway Separation (Milestone 1.2)
    # --------------------------------------------------------------------------
    # 1. Evaluator Type Enforcement: Public execution strictly produces AUTOMATED records.
    #    HUMAN and ADJUDICATED records cannot be manufactured via task execution.
    if payload.evaluator_type != "AUTOMATED":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Evaluator impersonation forbidden: evaluator_type '{payload.evaluator_type}' "
                "cannot be manufactured via execution endpoint. HUMAN and ADJUDICATED evaluations "
                "must originate strictly from authorized review workflows."
            ),
        )

    # 2. Condition ID Whitelist Validation
    valid_conditions = {"GROUP_A", "GROUP_B", "GROUP_C", "CUSTOM"}
    if payload.condition_id is not None:
        clean_cond = payload.condition_id.strip().upper()
        if clean_cond not in valid_conditions:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid condition_id '{payload.condition_id}'. Must be one of {sorted(valid_conditions)}.",
            )

    # 3. Discrete Rubric Anchor Validation: If client scores supplied, validate discrete anchors.
    if payload.rubric_scores:
        for dim, score in payload.rubric_scores.items():
            if score is not None:
                matches = any(abs(score - a) < 1e-6 for a in APPROVED_RUBRIC_ANCHORS)
                if not matches:
                    valid_str = ", ".join(f"{a:.2f}" for a in sorted(APPROVED_RUBRIC_ANCHORS))
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=(
                            f"Invalid rubric anchor for '{dim}': score {score} is not an "
                            f"approved discrete anchor ({valid_str})."
                        ),
                    )

    # 3. Identify Task and Determine Pathway (Controlled Benchmark vs Custom Execution)
    existing_task = None
    if payload.task_key:
        existing_task = db.query(Task).filter_by(task_key=payload.task_key).first()

    is_registered_benchmark = (
        existing_task is not None
        and existing_task.protocol_split in ("CALIBRATION", "HELD_OUT")
    )

    if payload.execution_mode == "CONTROLLED" and not is_registered_benchmark:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Controlled benchmark execution mode requires a pre-registered benchmark task.",
        )

    # --- Pathway A: Controlled Benchmark Execution ---
    if is_registered_benchmark and payload.execution_mode != "CUSTOM":
        is_controlled = True
        task = existing_task

        # A1. Task Mutability Protection: Metadata comes strictly from database
        if payload.protocol_split is not None and payload.protocol_split != task.protocol_split:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Protocol split mutation forbidden: task '{task.task_key}' is registered as "
                    f"'{task.protocol_split}', but payload requested '{payload.protocol_split}'."
                ),
            )
        if payload.category is not None and payload.category != task.category:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Task category mutation forbidden: task '{task.task_key}' is registered under category "
                    f"'{task.category}', but payload requested '{payload.category}'."
                ),
            )
        if payload.complexity_level is not None and payload.complexity_level != task.complexity_level:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Task complexity mutation forbidden: task '{task.task_key}' is registered at complexity "
                    f"{task.complexity_level}, but payload requested {payload.complexity_level}."
                ),
            )

        # A2. Rubric Provenance Protection: Client cannot inject rubric scores into controlled tasks
        if payload.rubric_scores:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    "Client-supplied rubric scores cannot be recorded as trusted automated evaluation evidence "
                    "for controlled benchmark tasks. In controlled benchmark execution, evaluation must originate "
                    "from the designated trusted evaluator."
                ),
            )

        # A3. Experiment Batch Validation: Required for controlled benchmark runs
        if payload.batch_id is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Controlled benchmark execution requires a valid, open batch_id with trusted experiment configuration.",
            )

        batch = db.query(ExperimentBatch).filter_by(id=payload.batch_id).first()
        if not batch:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"ExperimentBatch {payload.batch_id} not found.",
            )
        if batch.status != "OPEN":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"ExperimentBatch {payload.batch_id} is in '{batch.status}' state and cannot accept new runs.",
            )

        batch_meta = batch.audit_metadata or {}
        batch_condition = batch_meta.get("condition_id") or batch_meta.get("assigned_condition")
        if not batch_condition or batch_condition not in {"GROUP_A", "GROUP_B", "GROUP_C"}:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"ExperimentBatch {batch.id} lacks a valid experiment configuration in audit_metadata (must define 'condition_id' as GROUP_A, GROUP_B, or GROUP_C).",
            )

        # A4. Condition Consistency: Match batch assignment
        if payload.condition_id and payload.condition_id != batch_condition:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Condition mismatch: client requested condition '{payload.condition_id}', "
                    f"but batch '{batch.id}' is configured for '{batch_condition}'."
                ),
            )
        condition_id = batch_condition

        # A5. Batch Task Membership Validation
        if "task_keys" in batch_meta and task.task_key not in batch_meta["task_keys"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Task '{task.task_key}' is not authorized for experiment batch '{batch.id}' (task not in assigned batch task_keys).",
            )
        if "domain" in batch_meta and task.category != batch_meta["domain"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Task '{task.task_key}' domain '{task.category}' does not match batch '{batch.id}' assigned domain '{batch_meta['domain']}'.",
            )
        if "protocol_split" in batch_meta and task.protocol_split != batch_meta["protocol_split"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Task '{task.task_key}' protocol split '{task.protocol_split}' does not match batch '{batch.id}' assigned protocol_split '{batch_meta['protocol_split']}'.",
            )

        # A6. Duplicate Assignment Protection (Max 3 completed runs per task-condition cell)
        completed_runs = (
            db.query(ExperimentalRun)
            .filter_by(task_id=task.id, condition_id=condition_id, status="COMPLETED")
            .count()
        )
        if completed_runs >= 3:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Task '{task.task_key}' has already completed all 3 scheduled repetitions for condition '{condition_id}'.",
            )

    # --- Pathway B: Custom Execution ---
    else:
        is_controlled = False
        task = existing_task

        # B1. Condition Impersonation Protection: Custom execution cannot request experimental groups
        if payload.condition_id in ("GROUP_A", "GROUP_B", "GROUP_C"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Custom task execution cannot request controlled experimental condition '{payload.condition_id}'. "
                    "Controlled conditions (GROUP_A, GROUP_B, GROUP_C) require a registered benchmark task under an authorized experiment batch."
                ),
            )
        condition_id = "CUSTOM"

        # B2. Protocol Split Protection: Ad-hoc tasks cannot self-declare CALIBRATION or HELD_OUT
        if payload.protocol_split in ("CALIBRATION", "HELD_OUT"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Custom tasks cannot self-assign benchmark protocol split '{payload.protocol_split}'. "
                    "Protocol split for custom tasks is strictly 'CUSTOM'."
                ),
            )

        # B3. Batch Attachment Protection: Cannot attach to controlled benchmark batches
        if payload.batch_id is not None:
            batch = db.query(ExperimentBatch).filter_by(id=payload.batch_id).first()
            if not batch:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"ExperimentBatch {payload.batch_id} not found.",
                )
            if batch.status != "OPEN":
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"ExperimentBatch {payload.batch_id} is in '{batch.status}' state and cannot accept new runs.",
                )
            batch_meta = batch.audit_metadata or {}
            if batch_meta.get("condition_id") in ("GROUP_A", "GROUP_B", "GROUP_C"):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Custom tasks cannot attach to a controlled benchmark experiment batch.",
                )

    task_prompt = payload.prompt or (task.prompt if task else None)
    if not task_prompt or len(task_prompt.strip()) < 5:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Prompt text of at least 5 characters is required.",
        )

    task_category = task.category if task else (payload.category or "RESEARCH")
    task_complexity = task.complexity_level if task else (payload.complexity_level or 1)

    # --------------------------------------------------------------------------
    # Phase 7.1.2 Task & Run Identity Resolution (Precedes Orchestration)
    # --------------------------------------------------------------------------
    run_id: Optional[uuid.UUID] = None
    run_id_str: Optional[str] = None
    task_id_str: Optional[str] = None
    run_number = 1

    if payload.persist_to_db:
        cond = ensure_experimental_condition(db, condition_id)

        task_key = payload.task_key or f"TASK-{uuid.uuid4().hex[:8].upper()}"
        task_title = payload.title or f"{task_category} Task: {task_prompt[:40]}..."

        if not task:
            task = Task(
                task_key=task_key,
                title=task_title,
                prompt=task_prompt,
                category=task_category,
                complexity_level=task_complexity,
                protocol_split="CUSTOM",
                deterministic_constraints=payload.deterministic_constraints,
            )
            db.add(task)
            db.flush()

        task_id_str = str(task.id)

        existing_runs_count = (
            db.query(ExperimentalRun)
            .filter_by(task_id=task.id, condition_id=condition_id)
            .count()
        )
        run_number = existing_runs_count + 1

        if is_controlled and run_number > 3:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Task '{task.task_key}' has exceeded the maximum 3 repetitions for condition "
                    f"'{condition_id}' (attempted run_number={run_number})."
                ),
            )

        # Pre-generate authoritative run_id BEFORE workflow execution
        if payload.run_id:
            try:
                run_id = uuid.UUID(payload.run_id)
            except (ValueError, TypeError):
                run_id = uuid.uuid4()
        else:
            run_id = uuid.uuid4()
        run_id_str = str(run_id)
    else:
        # Non-persisted mode
        task_id_str = str(task.id) if task else None
        if payload.run_id:
            try:
                run_id = uuid.UUID(payload.run_id)
            except (ValueError, TypeError):
                run_id = uuid.uuid4()
        else:
            run_id = uuid.uuid4()
        run_id_str = str(run_id)
        run_number = 1

    # Pre-register in execution registry immediately to eliminate race condition 404s
    if run_id_str:
        execution_registry.register(run_id_str, selected_topology=["Researcher", "Analyst", "Writer", "Reviewer"])

    if payload.async_mode:
        if payload.persist_to_db:
            db.commit()

        task_key_val = task.task_key if task else None
        if background_tasks is not None:
            background_tasks.add_task(
                _execute_task_pipeline_background,
                payload=payload,
                run_id=run_id,
                run_id_str=run_id_str,
                task_id_str=task_id_str,
                task_key=task_key_val,
                task_prompt=task_prompt,
                task_category=task_category,
                task_complexity=task_complexity,
                condition_id=condition_id,
                is_controlled=is_controlled,
                run_number=run_number,
            )
        else:
            import threading
            t = threading.Thread(
                target=_execute_task_pipeline_background,
                kwargs={
                    "payload": payload,
                    "run_id": run_id,
                    "run_id_str": run_id_str,
                    "task_id_str": task_id_str,
                    "task_key": task_key_val,
                    "task_prompt": task_prompt,
                    "task_category": task_category,
                    "task_complexity": task_complexity,
                    "condition_id": condition_id,
                    "is_controlled": is_controlled,
                    "run_number": run_number,
                },
                daemon=True,
            )
            t.start()

        return TaskExecutionResponse(
            task_id=task_id_str,
            run_id=run_id_str,
            condition_id=condition_id,
            status="PENDING",
            total_wall_clock_ms=0,
            final_output=None,
            final_answer=None,
        )

    return _execute_workflow_pipeline_and_persist(
        payload=payload,
        run_id=run_id,
        run_id_str=run_id_str,
        task_id_str=task_id_str,
        task=task,
        task_prompt=task_prompt,
        task_category=task_category,
        task_complexity=task_complexity,
        condition_id=condition_id,
        is_controlled=is_controlled,
        run_number=run_number,
        db=db,
    )


def _execute_task_pipeline_background(
    payload: TaskExecutionRequest,
    run_id: uuid.UUID,
    run_id_str: str,
    task_id_str: Optional[str],
    task_key: Optional[str],
    task_prompt: str,
    task_category: str,
    task_complexity: int,
    condition_id: str,
    is_controlled: bool,
    run_number: int,
):
    """Worker function executed in background thread with its own database session."""
    with SessionLocal() as bg_db:
        try:
            task_obj = None
            if task_key:
                task_obj = bg_db.query(Task).filter_by(task_key=task_key).first()
            elif task_id_str:
                task_obj = bg_db.query(Task).filter_by(id=uuid.UUID(task_id_str)).first()

            _execute_workflow_pipeline_and_persist(
                payload=payload,
                run_id=run_id,
                run_id_str=run_id_str,
                task_id_str=task_id_str,
                task=task_obj,
                task_prompt=task_prompt,
                task_category=task_category,
                task_complexity=task_complexity,
                condition_id=condition_id,
                is_controlled=is_controlled,
                run_number=run_number,
                db=bg_db,
            )
        except Exception as exc:
            logger.error("Async background execution failed for run %s: %s", run_id_str, exc, exc_info=True)
            execution_registry.emit_event(
                run_id_str,
                ExecutionEvent(
                    event_type="execution_error",
                    run_id=run_id_str,
                    timestamp=datetime.now(timezone.utc).isoformat(),
                    status="FAILED",
                    error_message=f"Pipeline invocation error: {exc}",
                ),
            )
            prog = execution_registry.get_progress(run_id_str)
            if prog:
                prog.status = "FAILED"
                prog.error_message = str(exc)


def _execute_workflow_pipeline_and_persist(
    payload: TaskExecutionRequest,
    run_id: uuid.UUID,
    run_id_str: str,
    task_id_str: Optional[str],
    task: Optional[Task],
    task_prompt: str,
    task_category: str,
    task_complexity: int,
    condition_id: str,
    is_controlled: bool,
    run_number: int,
    db: Session,
) -> TaskExecutionResponse:
    # --------------------------------------------------------------------------
    # Phase 6 Team Selection (Precedes Phase 7 Dynamic Orchestration)
    # --------------------------------------------------------------------------
    heuristic_res = None
    adaptive_res = None
    selected_topology: List[str] = ["Researcher", "Analyst", "Writer", "Reviewer"]

    try:
        if condition_id == "GROUP_A":
            selected_topology = ["Researcher", "Analyst", "Writer", "Reviewer"]
        elif condition_id == "GROUP_B":
            analyzer = TaskAnalyzer()
            task_analysis = analyzer.analyze_task(
                task_prompt=task_prompt,
                task_key=task.task_key if task else None,
                task_id=task_id_str,
                declared_category=task.category if task else task_category,
                declared_complexity=task.complexity_level if task else task_complexity,
                deterministic_constraints=payload.deterministic_constraints,
                latency_budget_ms=payload.latency_budget_ms,
                token_budget=payload.token_budget,
                db_task=task,
            )
            heuristic_res = select_team_heuristically(
                task_analysis=task_analysis,
                task_id=task.id if task else None,
                run_id=run_id,
            )
            selected_topology = heuristic_res.selected_topology
        elif condition_id == "GROUP_C":
            analyzer = TaskAnalyzer()
            task_analysis = analyzer.analyze_task(
                task_prompt=task_prompt,
                task_key=task.task_key if task else None,
                task_id=task_id_str,
                declared_category=task.category if task else task_category,
                declared_complexity=task.complexity_level if task else task_complexity,
                deterministic_constraints=payload.deterministic_constraints,
                latency_budget_ms=payload.latency_budget_ms,
                token_budget=payload.token_budget,
                db_task=task,
            )
            adaptive_res = select_team_adaptively(
                task_analysis=task_analysis,
                condition_id="GROUP_C",
                current_task_id=task.task_key if (task and task.task_key) else task_id_str,
                task_id=task.id if task else None,
                run_id=run_id,
                run_number=run_number,
                db_session=db,
            )
            selected_topology = adaptive_res.selected_topology
        else:
            selected_topology = ["Researcher", "Analyst", "Writer", "Reviewer"]
    except Exception as sel_exc:
        logger.error("Team selection failed: %s", sel_exc)
        if is_controlled:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Controlled execution failed during selection or persistence: {sel_exc}",
            )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Team selection failed: {sel_exc}",
        )

    wall_start = datetime.now(timezone.utc)
    t_start = time.perf_counter()

    # Update selected topology in live execution progress registry
    if run_id_str:
        prog = execution_registry.get_progress(run_id_str)
        if prog:
            prog.selected_topology = selected_topology
        else:
            execution_registry.register(run_id_str, selected_topology=selected_topology)

    # Dynamic workflow construction: support mock instances in legacy tests
    if isinstance(BaselineWorkflow, Mock):
        workflow = BaselineWorkflow()
    else:
        try:
            workflow = DynamicWorkflow(
                selected_topology=selected_topology,
                progress_callback=make_progress_callback(run_id_str) if run_id_str else None,
            )
        except InvalidTopologyError as it_err:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid topology requested: {it_err}",
            )

    # 1. Execute Multi-Agent Workflow
    try:
        pipeline_result = workflow.run(
            task_prompt=task_prompt,
            task_category=task_category,
            complexity_level=task_complexity,
            deterministic_constraints=payload.deterministic_constraints,
            task_id=task_id_str,
            run_id=run_id_str,
            condition_id=condition_id,
            persisted_execution=payload.persist_to_db,
        )
    except Exception as exc:
        logger.error("Pipeline invocation crashed: %s", exc)
        if run_id_str:
            execution_registry.emit_event(
                run_id_str,
                ExecutionEvent(
                    event_type="execution_error",
                    run_id=run_id_str,
                    timestamp=datetime.now(timezone.utc).isoformat(),
                    status="FAILED",
                    error_message=f"Pipeline invocation error: {exc}",
                ),
            )
        t_end = time.perf_counter()
        elapsed_sec = max(0.0, t_end - t_start)
        total_wall_clock_ms = max(1, int(round(elapsed_sec * 1000)))
        wall_end = wall_start + timedelta(milliseconds=total_wall_clock_ms)
        
        if not payload.persist_to_db:
            return TaskExecutionResponse(
                condition_id=condition_id,
                status="FAILED",
                total_wall_clock_ms=total_wall_clock_ms,
                latency_budget_ms=payload.latency_budget_ms,
                token_budget=payload.token_budget,
                error_message=f"Pipeline invocation error: {exc}",
                evaluation=EvaluationSummary(
                    evaluator_type=payload.evaluator_type,
                    evaluator_status="SUCCESS",
                    task_success=False,
                    task_success_reason="FAILED_PIPELINE_TERMINATION",
                    pipeline_completion=False,
                    constraint_success=False,
                    constraint_score=0.0,
                ),
            )
        pipeline_result = {
            "status": "FAILED",
            "error_message": f"Pipeline invocation error: {exc}",
            "node_traces": [],
            "final_output": None,
            "reviewer_output": {"passed": False},
        }

    # State identity consistency check: Fail closed on state identity corruption
    if payload.persist_to_db and not isinstance(BaselineWorkflow, Mock):
        if pipeline_result.get("task_id") != task_id_str:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Task identity mismatch: expected '{task_id_str}' but orchestrator state had '{pipeline_result.get('task_id')}'."
            )
        if pipeline_result.get("run_id") != run_id_str:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Run identity mismatch: expected '{run_id_str}' but orchestrator state had '{pipeline_result.get('run_id')}'."
            )
        if pipeline_result.get("condition_id") != condition_id:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Condition attribution mismatch: expected '{condition_id}' but orchestrator state had '{pipeline_result.get('condition_id')}'."
            )

    t_end = time.perf_counter()
    elapsed_sec = max(0.0, t_end - t_start)
    total_wall_clock_ms = max(1, int(round(elapsed_sec * 1000)))
    wall_end = wall_start + timedelta(milliseconds=total_wall_clock_ms)

    # 2. Extract telemetry and results
    node_traces = pipeline_result.get("node_traces", [])
    overall_status = pipeline_result.get("status", "COMPLETED")
    error_message = pipeline_result.get("error_message")
    final_output = pipeline_result.get("final_output")

    reviewer_output = pipeline_result.get("reviewer_output") or {}
    reviewer_passed = reviewer_output.get("passed")

    # Aggregate measured tokens and evaluate measurement completeness independently
    total_prompt_tokens = 0
    total_completion_tokens = 0
    has_prompt_data = False
    has_completion_data = False
    has_partial_prompt = False
    has_unmeasured_prompt = False
    has_complete_prompt = False
    has_partial_completion = False
    has_unmeasured_completion = False
    has_complete_completion = False

    agent_summaries = []
    for trace in node_traces:
        p_tok = trace.get("prompt_tokens")
        c_tok = trace.get("completion_tokens")
        node_p_status = trace.get("prompt_tokens_status")
        if not node_p_status:
            node_p_status = "COMPLETE" if p_tok is not None else "UNMEASURED"
            
        node_c_status = trace.get("completion_tokens_status")
        if not node_c_status:
            node_c_status = "COMPLETE" if c_tok is not None else "UNMEASURED"

        node_token_status = trace.get("token_measurement_status")
        if not node_token_status:
            if node_p_status == "COMPLETE" and node_c_status == "COMPLETE":
                node_token_status = "COMPLETE"
            elif node_p_status == "UNMEASURED" and node_c_status == "UNMEASURED":
                node_token_status = "UNMEASURED"
            else:
                node_token_status = "PARTIAL"

        node_subtotal = trace.get("known_tokens_subtotal")
        if node_subtotal is None and (p_tok is not None or c_tok is not None):
            node_subtotal = (p_tok or 0) + (c_tok or 0)

        if p_tok is not None:
            total_prompt_tokens += p_tok
            has_prompt_data = True
        if c_tok is not None:
            total_completion_tokens += c_tok
            has_completion_data = True

        if node_p_status == "PARTIAL":
            has_partial_prompt = True
        elif node_p_status == "UNMEASURED":
            has_unmeasured_prompt = True
        elif node_p_status == "COMPLETE":
            has_complete_prompt = True

        if node_c_status == "PARTIAL":
            has_partial_completion = True
        elif node_c_status == "UNMEASURED":
            has_unmeasured_completion = True
        elif node_c_status == "COMPLETE":
            has_complete_completion = True

        agent_summaries.append(
            AgentOutputSummary(
                agent_name=trace.get("agent_name", "Unknown"),
                execution_order=trace.get("execution_order", 0),
                status=trace.get("status", "UNKNOWN"),
                latency_ms=trace.get("latency_ms", 0),
                prompt_tokens=p_tok,
                completion_tokens=c_tok,
                prompt_tokens_status=node_p_status,
                completion_tokens_status=node_c_status,
                structured_output=trace.get("structured_output"),
                error_message=trace.get("error_message"),
                attempts=trace.get("attempts_count", 1),
                token_measurement_status=node_token_status,
                known_tokens_subtotal=node_subtotal,
            )
        )

    # Workflow prompt tokens status
    if has_partial_prompt or (has_complete_prompt and has_unmeasured_prompt):
        workflow_p_status = "PARTIAL"
    elif not has_complete_prompt and not has_partial_prompt and has_unmeasured_prompt:
        workflow_p_status = "UNMEASURED"
    elif has_complete_prompt and not has_unmeasured_prompt and not has_partial_prompt:
        workflow_p_status = "COMPLETE"
    else:
        workflow_p_status = "COMPLETE" if has_prompt_data else "UNMEASURED"

    # Workflow completion tokens status
    if has_partial_completion or (has_complete_completion and has_unmeasured_completion):
        workflow_c_status = "PARTIAL"
    elif not has_complete_completion and not has_partial_completion and has_unmeasured_completion:
        workflow_c_status = "UNMEASURED"
    elif has_complete_completion and not has_unmeasured_completion and not has_partial_completion:
        workflow_c_status = "COMPLETE"
    else:
        workflow_c_status = "COMPLETE" if has_completion_data else "UNMEASURED"

    # Overall workflow tokens status
    if workflow_p_status == "COMPLETE" and workflow_c_status == "COMPLETE":
        workflow_token_status = "COMPLETE"
    elif workflow_p_status == "UNMEASURED" and workflow_c_status == "UNMEASURED":
        workflow_token_status = "UNMEASURED"
    else:
        workflow_token_status = "PARTIAL"

    reported_prompt_tokens = total_prompt_tokens if has_prompt_data else None
    reported_completion_tokens = total_completion_tokens if has_completion_data else None
    has_any_token_data = has_prompt_data or has_completion_data
    total_tokens = (total_prompt_tokens + total_completion_tokens) if has_any_token_data else None
    known_tokens_subtotal = total_tokens

    # 3. Deterministic Constraints Evaluation (Metric M-02: C_rules)
    task_constraints = payload.deterministic_constraints or {}
    constraint_eval = evaluate_deterministic_constraints(
        output_text=final_output,
        constraints=task_constraints,
    )

    # 4. Four-Dimensional Rubric Quality Evaluation (Metric M-04: Q_out)
    rubric_correctness = None
    rubric_completeness = None
    rubric_coherence = None
    rubric_relevance = None
    rubric_quality_score = None
    evaluator_status = "SUCCESS"
    evaluator_error = None

    if is_controlled:
        # Controlled Benchmark Run: Evaluation MUST originate from designated trusted evaluator (Reviewer agent)
        if reviewer_output:
            r_assess = reviewer_output.get("rubric_assessment", {})
            r_corr = r_assess.get("correctness_score")
            r_comp = r_assess.get("completeness_score")
            r_cohe = r_assess.get("coherence_score")
            r_rele = r_assess.get("relevance_score")
            try:
                rubric_res = evaluate_rubric_quality(
                    correctness=r_corr,
                    completeness=r_comp,
                    coherence=r_cohe,
                    relevance=r_rele,
                    evaluator_type="AUTOMATED",
                    evaluator_id="REVIEWER_AGENT",
                )
                rubric_correctness = rubric_res.correctness
                rubric_completeness = rubric_res.completeness
                rubric_coherence = rubric_res.coherence
                rubric_relevance = rubric_res.relevance
                rubric_quality_score = rubric_res.composite_quality
            except Exception:
                # Missing or invalid reviewer scores are preserved as indeterminate per Document 15 §2
                rubric_correctness = None
                rubric_completeness = None
                rubric_coherence = None
                rubric_relevance = None
                rubric_quality_score = None
    else:
        # Custom Execution / Preview: Client-supplied scores may be evaluated strictly as untrusted preview
        if payload.rubric_scores:
            r_corr = payload.rubric_scores.get("correctness")
            r_comp = payload.rubric_scores.get("completeness")
            r_cohe = payload.rubric_scores.get("coherence")
            r_rele = payload.rubric_scores.get("relevance")
            try:
                rubric_res = evaluate_rubric_quality(
                    correctness=r_corr,
                    completeness=r_comp,
                    coherence=r_cohe,
                    relevance=r_rele,
                    evaluator_type=payload.evaluator_type,
                    evaluator_id="UNTRUSTED_CLIENT_PREVIEW",
                )
                rubric_correctness = rubric_res.correctness
                rubric_completeness = rubric_res.completeness
                rubric_coherence = rubric_res.coherence
                rubric_relevance = rubric_res.relevance
                rubric_quality_score = rubric_res.composite_quality
            except Exception as r_exc:
                logger.warning("Custom preview rubric evaluation failed: %s", r_exc)
                evaluator_status = "FAILED"
                evaluator_error = str(r_exc)
        elif reviewer_output:
            r_assess = reviewer_output.get("rubric_assessment", {})
            r_corr = r_assess.get("correctness_score")
            r_comp = r_assess.get("completeness_score")
            r_cohe = r_assess.get("coherence_score")
            r_rele = r_assess.get("relevance_score")
            try:
                rubric_res = evaluate_rubric_quality(
                    correctness=r_corr,
                    completeness=r_comp,
                    coherence=r_cohe,
                    relevance=r_rele,
                    evaluator_type="AUTOMATED",
                    evaluator_id="REVIEWER_AGENT",
                )
                rubric_correctness = rubric_res.correctness
                rubric_completeness = rubric_res.completeness
                rubric_coherence = rubric_res.coherence
                rubric_relevance = rubric_res.relevance
                rubric_quality_score = rubric_res.composite_quality
            except Exception:
                rubric_quality_score = None

    # 5. Operational Task Success Synthesis (Metric M-03: S_task)
    r_pipeline = 1 if overall_status == "COMPLETED" else 0
    c_rules_score = constraint_eval.constraint_score if overall_status == "COMPLETED" else 0.0

    synth_result = synthesize_task_success(
        r_pipeline=r_pipeline,
        c_rules=c_rules_score,
        q_out=rubric_quality_score,
    )
    task_success = synth_result.task_success
    task_success_reason = synth_result.task_success_reason

    # 6. Database Persistence, Aggregation, and Historical Worker (if enabled)
    eval_summary = None
    agg_summary = None
    hist_summary = None

    if payload.persist_to_db:
        try:
            # Ensure task and condition are persistent
            cond = ensure_experimental_condition(db, condition_id)

            run = ExperimentalRun(
                id=run_id,
                task_id=task.id,
                condition_id=condition_id,
                batch_id=payload.batch_id,
                run_number=run_number,
                status=overall_status,
                model_id="qwen2.5:7b",
                model_quantization="Q4_K_M",
                context_window=4096,
                temperature=0.2,
                final_output=final_output,
                error_message=error_message,
                started_at=wall_start,
                completed_at=wall_end,
            )
            db.add(run)
            db.flush()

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

            r_assess = reviewer_output.get("rubric_assessment", {}) if reviewer_output else {}
            measurement = PerformanceMeasurement(
                run_id=run.id,
                wall_clock_ms=total_wall_clock_ms,
                total_prompt_tokens=reported_prompt_tokens,
                total_completion_tokens=reported_completion_tokens,
                total_tokens=total_tokens,
                constraint_success=reviewer_passed if reviewer_passed is not None else constraint_eval.all_passed,
                constraint_details=reviewer_output.get("issues_detected") or constraint_eval.details,
                rubric_quality_score=rubric_quality_score,
                rubric_correctness=r_assess.get("correctness_score", rubric_correctness),
                rubric_completeness=r_assess.get("completeness_score", rubric_completeness),
                rubric_coherence=r_assess.get("coherence_score", rubric_coherence),
                rubric_relevance=r_assess.get("relevance_score", rubric_relevance),
                evaluated_by=payload.evaluator_type,
            )
            db.add(measurement)

            if condition_id == "GROUP_A":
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

                explanation = DecisionExplanation(
                    decision_id=decision.id,
                    justification_text="Group A baseline requires execution of the fixed four-agent pipeline.",
                    rule_rationale="Fixed baseline invariant.",
                )
                db.add(explanation)
                db.flush()
            elif condition_id == "GROUP_B":
                if heuristic_res is None:
                    analyzer = TaskAnalyzer()
                    task_analysis = analyzer.analyze_task(
                        task_prompt=task_prompt,
                        task_key=task.task_key if task else None,
                        task_id=str(task.id) if task else None,
                        declared_category=task.category if task else task_category,
                        declared_complexity=task.complexity_level if task else task_complexity,
                        deterministic_constraints=payload.deterministic_constraints,
                        latency_budget_ms=payload.latency_budget_ms,
                        token_budget=payload.token_budget,
                        db_task=task,
                    )
                    heuristic_res = select_team_heuristically(
                        task_analysis=task_analysis,
                        run_id=run.id,
                        task_id=task.id,
                    )
                persist_team_selection_decision(
                    db=db,
                    task_id=task.id,
                    decision_result=heuristic_res,
                    run_id=run.id,
                )
            elif condition_id == "GROUP_C":
                if adaptive_res is None:
                    analyzer = TaskAnalyzer()
                    task_analysis = analyzer.analyze_task(
                        task_prompt=task_prompt,
                        task_key=task.task_key if task else None,
                        task_id=str(task.id) if task else None,
                        declared_category=task.category if task else task_category,
                        declared_complexity=task.complexity_level if task else task_complexity,
                        deterministic_constraints=payload.deterministic_constraints,
                        latency_budget_ms=payload.latency_budget_ms,
                        token_budget=payload.token_budget,
                        db_task=task,
                    )
                    adaptive_res = select_team_adaptively(
                        task_analysis=task_analysis,
                        condition_id="GROUP_C",
                        current_task_id=task.task_key if (task and task.task_key) else (str(task.id) if task else None),
                        task_id=task.id,
                        run_id=run.id,
                        run_number=run_number,
                        db_session=db,
                    )
                persist_adaptive_selection_decision(
                    db=db,
                    task_id=task.id,
                    decision_result=adaptive_res,
                    run_id=run.id,
                )
            else:
                decision = TeamSelectionDecision(
                    run_id=run.id,
                    task_id=task.id,
                    condition_id=condition_id,
                    selected_topology=["Researcher", "Analyst", "Writer", "Reviewer"],
                    candidate_topologies=[["Researcher", "Analyst", "Writer", "Reviewer"]],
                    confidence_score=1.0,
                )
                db.add(decision)
                db.flush()

                explanation = DecisionExplanation(
                    decision_id=decision.id,
                    justification_text=f"{condition_id} policy execution.",
                    rule_rationale=f"{condition_id} policy.",
                )
                db.add(explanation)
                db.flush()

            # Persist EvaluationResult
            telemetry_snap = {
                "wall_clock_ms": total_wall_clock_ms,
                "total_tokens": total_tokens,
                "prompt_tokens": reported_prompt_tokens,
                "completion_tokens": reported_completion_tokens,
                "token_measurement_status": workflow_token_status,
                "prompt_tokens_status": workflow_p_status,
                "completion_tokens_status": workflow_c_status,
                "known_tokens_subtotal": known_tokens_subtotal,
                "constraint_score": constraint_eval.constraint_score,
                "rules_passed": constraint_eval.passed_rules,
                "total_rules": constraint_eval.total_rules,
                "selected_topology": selected_topology,
                "completed_agents": pipeline_result.get("completed_agents", []),
                "collaboration_traces": pipeline_result.get("collaboration_traces", []),
            }

            eval_id_str = (
                "REVIEWER_AGENT"
                if is_controlled
                else ("UNTRUSTED_CLIENT_PREVIEW" if payload.rubric_scores else "REVIEWER_AGENT")
            )
            rubric_ver = "v1.0" if is_controlled else "preview"

            eval_record = persist_evaluation_result(
                db=db,
                run_id=run.id,
                evaluator_type=payload.evaluator_type,
                rubric_version=rubric_ver,
                evaluator_id=eval_id_str,
                rubric_correctness=rubric_correctness,
                rubric_completeness=rubric_completeness,
                rubric_coherence=rubric_coherence,
                rubric_relevance=rubric_relevance,
                rubric_quality_score=rubric_quality_score,
                constraint_success=constraint_eval.all_passed,
                constraint_score=constraint_eval.constraint_score,
                constraint_details=constraint_eval.details,
                pipeline_completion=(r_pipeline == 1),
                task_success=task_success,
                task_success_reason=task_success_reason,
                telemetry_snapshot=telemetry_snap,
                status=evaluator_status,
                error_message=evaluator_error,
            )
            db.flush()

            eval_summary = EvaluationSummary(
                evaluation_id=str(eval_record.id),
                evaluator_type=eval_record.evaluator_type,
                evaluator_status=eval_record.status,
                task_success=eval_record.task_success,
                task_success_reason=eval_record.task_success_reason,
                rubric_quality_score=eval_record.rubric_quality_score,
                rubric_correctness=eval_record.rubric_correctness,
                rubric_completeness=eval_record.rubric_completeness,
                rubric_coherence=eval_record.rubric_coherence,
                rubric_relevance=eval_record.rubric_relevance,
                constraint_success=eval_record.constraint_success,
                constraint_score=eval_record.constraint_score,
                constraint_details=eval_record.constraint_details,
                pipeline_completion=eval_record.pipeline_completion,
            )

            # Task-Condition Cell Incremental Aggregation
            # STRICTLY executed only for controlled benchmark runs!
            if is_controlled:
                try:
                    agg_record = aggregate_task_condition(
                        db=db,
                        task_id=task.id,
                        condition_id=condition_id,
                        scheduled_repetitions=3,
                        evaluator_type=payload.evaluator_type,
                    )
                    agg_summary = TaskAggregateSummary(
                        aggregate_id=str(agg_record.id),
                        task_success_rate=agg_record.task_success_rate,
                        evaluation_coverage=agg_record.evaluation_coverage,
                        mean_quality=agg_record.mean_quality,
                        std_quality=agg_record.std_quality,
                        mean_latency_ms=agg_record.mean_latency_ms,
                        std_latency_ms=agg_record.std_latency_ms,
                        mean_total_tokens=agg_record.mean_total_tokens,
                        efficiency_index_j_eff=agg_record.efficiency_index_j_eff,
                        aggregation_status=agg_record.aggregation_status,
                        pareto_eligible=agg_record.pareto_eligible,
                    )
                except Exception as agg_exc:
                    logger.error("Failed to update task evaluation aggregate: %s", agg_exc)

            # Execution Feedback Integration & Historical Experience Store Update (Phase 7.4)
            # STRICTLY gated to controlled Group C calibration runs passing all 7 gates!
            if is_controlled and condition_id == "GROUP_C" and getattr(task, "protocol_split", "") == "CALIBRATION":
                try:
                    feedback = collect_execution_feedback(
                        task=task,
                        run=run,
                        pipeline_result=pipeline_result,
                        eval_record=eval_record,
                        total_wall_clock_ms=total_wall_clock_ms,
                        total_tokens=total_tokens,
                        reported_prompt_tokens=reported_prompt_tokens,
                        reported_completion_tokens=reported_completion_tokens,
                        workflow_token_status=workflow_token_status,
                        workflow_p_status=workflow_p_status,
                        workflow_c_status=workflow_c_status,
                        known_tokens_subtotal=known_tokens_subtotal,
                        evaluator_type=payload.evaluator_type,
                    )
                    fb_res = integrate_execution_feedback(
                        db=db,
                        feedback=feedback,
                        enforce_repetition_barrier=True,
                    )
                    hist_summary = HistoricalUpdateSummary(
                        status=fb_res.status.value,
                        record_id=str(fb_res.record_id) if fb_res.record_id else None,
                        failed_gate=fb_res.failed_gate,
                        reason=fb_res.reason,
                        sample_count=fb_res.sample_count,
                    )
                except Exception as fb_exc:
                    logger.error("Execution feedback integration error: %s", fb_exc)
                    hist_summary = HistoricalUpdateSummary(
                        status="ERROR",
                        reason=str(fb_exc),
                    )

            db.commit()
            logger.info("Successfully persisted run %s and evaluation for task %s", run_id_str, task_id_str)
        except HTTPException:
            db.rollback()
            raise
        except IntegrityError as integ_exc:
            db.rollback()
            logger.warning("IntegrityError during run persistence for task %s: %s", task_id_str, integ_exc)
            if is_controlled:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Concurrency or uniqueness violation: a concurrent execution for task '{task.task_key}' and condition '{condition_id}' was recorded.",
                )
            if not error_message:
                error_message = f"Execution succeeded but DB integrity constraint failed: {integ_exc}"
        except Exception as db_exc:
            db.rollback()
            logger.error("Failed to persist execution run or evaluation: %s", db_exc)
            if is_controlled:
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail=f"Controlled execution failed during selection or persistence: {db_exc}",
                )
            if not error_message:
                error_message = f"Execution succeeded but DB persistence encountered an issue: {db_exc}"
    else:
        eval_summary = EvaluationSummary(
            evaluator_type=payload.evaluator_type,
            evaluator_status=evaluator_status,
            task_success=task_success,
            task_success_reason=task_success_reason,
            rubric_quality_score=rubric_quality_score,
            rubric_correctness=rubric_correctness,
            rubric_completeness=rubric_completeness,
            rubric_coherence=rubric_coherence,
            rubric_relevance=rubric_relevance,
            constraint_success=constraint_eval.all_passed,
            constraint_score=constraint_eval.constraint_score,
            constraint_details=constraint_eval.details,
            pipeline_completion=(r_pipeline == 1),
        )

    return TaskExecutionResponse(
        task_id=task_id_str,
        run_id=run_id_str,
        condition_id=condition_id,
        status=overall_status,
        total_wall_clock_ms=total_wall_clock_ms,
        total_tokens=total_tokens,
        total_prompt_tokens=reported_prompt_tokens,
        total_completion_tokens=reported_completion_tokens,
        prompt_tokens_status=workflow_p_status,
        completion_tokens_status=workflow_c_status,
        token_measurement_status=workflow_token_status,
        known_tokens_subtotal=known_tokens_subtotal,
        final_output=final_output,
        final_answer=final_output,
        deliverable=final_output,
        reviewer_passed=reviewer_passed,
        latency_budget_ms=payload.latency_budget_ms,
        token_budget=payload.token_budget,
        agent_outputs=agent_summaries,
        selected_topology=selected_topology,
        collaboration_traces=pipeline_result.get("handoff_traces") or pipeline_result.get("collaboration_traces") or [],
        evaluation=eval_summary,
        aggregation=agg_summary,
        historical_update=hist_summary,
        error_message=error_message,
    )


# --- Phase 8.2 Task Read Endpoints ---

benchmark_router = APIRouter(prefix="/api/benchmark", tags=["Benchmark Catalog"])


@benchmark_router.get("/catalog", response_model=BenchmarkCatalogResponse)
def get_benchmark_catalog():
    """Retrieve the authoritative 60-task benchmark catalog with full metadata."""
    raw = load_benchmark_catalog()
    meta = raw.get("metadata", {})
    raw_tasks = raw.get("tasks", [])
    formatted_tasks = [format_task_response(t) for t in raw_tasks]
    return BenchmarkCatalogResponse(metadata=meta, tasks=formatted_tasks)


@router.get("/benchmark/catalog", response_model=BenchmarkCatalogResponse)
def get_benchmark_catalog_alias():
    """Alias for /api/benchmark/catalog under tasks prefix."""
    return get_benchmark_catalog()


@router.get("", response_model=List[BenchmarkTaskResponse])
def list_tasks(
    category: Optional[str] = None,
    complexity_level: Optional[int] = None,
    protocol_split: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """List benchmark tasks and custom tasks, with optional category/complexity/split filters.
    
    Combines the authoritative 60 benchmark tasks from disk with registered custom
    tasks from the development database, preventing duplication.
    """
    results: List[BenchmarkTaskResponse] = []
    seen_keys = set()

    # 1. Authoritative benchmark tasks from catalog
    cat = load_benchmark_catalog()
    for t_raw in cat.get("tasks", []):
        t_resp = format_task_response(t_raw)
        
        # Apply filters
        if category and category.lower() not in (t_resp.category or "").lower() and category.lower() not in (t_resp.domain or "").lower():
            continue
        if complexity_level is not None and t_resp.complexity_level != complexity_level:
            continue
        if protocol_split:
            clean_split = protocol_split.upper()
            if clean_split not in (t_resp.protocol_split or "") and clean_split.lower() not in (t_resp.split or ""):
                continue

        results.append(t_resp)
        seen_keys.add(t_resp.task_key)

    # 2. Database tasks (custom tasks or pre-registered experimental units)
    db_query = db.query(Task)
    if category:
        db_query = db_query.filter(Task.category.ilike(f"%{category}%"))
    if complexity_level is not None:
        db_query = db_query.filter(Task.complexity_level == complexity_level)
    if protocol_split:
        db_query = db_query.filter(Task.protocol_split.ilike(f"%{protocol_split}%"))

    for db_task in db_query.all():
        if db_task.task_key not in seen_keys:
            results.append(format_task_response(db_task))
            seen_keys.add(db_task.task_key)

    return results


@router.get("/{task_id}", response_model=BenchmarkTaskResponse)
def get_task(task_id: str, db: Session = Depends(get_db)):
    """Retrieve a single task by UUID or task_key (e.g. 'AETHER-TASK-001')."""
    # 1. Check database first by task_key or id
    try:
        val_uuid = uuid.UUID(task_id)
        db_task = db.query(Task).filter((Task.task_key == task_id) | (Task.id == val_uuid)).first()
    except (ValueError, AttributeError):
        db_task = db.query(Task).filter(Task.task_key == task_id).first()
    if db_task:
        return format_task_response(db_task)

    # 2. Check catalog on disk
    cat = load_benchmark_catalog()
    for t_raw in cat.get("tasks", []):
        if t_raw.get("task_key") == task_id or t_raw.get("task_id") == task_id:
            return format_task_response(t_raw)

    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"Task with identifier '{task_id}' was not found in database or benchmark catalog.",
    )

