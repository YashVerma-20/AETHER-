"""AETHER Phase 7.5: End-to-End Dynamic Orchestration Validation and Integration Testing.

Comprehensive validation of the complete AETHER multi-agent orchestration lifecycle:
Task Submission -> Task Analysis -> Team Selection -> Dynamic Graph Construction ->
Agent Execution -> Communication and Collaboration -> Conditional Transitions and Recovery ->
Evaluation -> Feedback Integration -> Historical Evidence Update -> Subsequent Adaptive Selection.

Exercises the 23 mandatory end-to-end integration scenarios using deterministic mock
components and isolated test database fixtures without live LLM calls.
"""

import json
import math
import uuid
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Optional, Tuple
from unittest.mock import MagicMock, patch

import numpy as np
import pytest
from sqlalchemy.orm import Session
from starlette.testclient import TestClient

from backend.agents.dynamic_pipeline import (
    DynamicWorkflow,
    InvalidTopologyError,
    validate_topology,
)
from backend.agents.schemas import (
    DynamicPipelineState,
    ResearcherOutput,
    AnalystOutput,
    WriterOutput,
    ReviewerOutput,
    AgentNodeTrace,
    AgentHandoffContract,
    CollaborationTrace,
)
from backend.agents.communication import (
    ContextBuilder,
    CommunicationError,
)
from backend.agents.recovery import (
    FailureCategory,
    RetryPolicy,
    AgentAttemptTrace,
    classify_failure,
    is_retryable_failure,
    execute_agent_with_retry,
)
from backend.evaluation.historical_worker import (
    EligibilityGate,
    HistoricalUpdateStatus,
    TIMEOUT_CEILING_MS,
    apply_historical_update,
    evaluate_run_eligibility,
    extract_run_latency,
    extract_run_tokens,
)
from backend.evaluation.feedback_integration import (
    ExecutionFeedback,
    FeedbackStatus,
    FeedbackValidationResult,
    FeedbackIntegrationResult,
    collect_execution_feedback,
    validate_execution_feedback,
    integrate_execution_feedback,
    ExecutionFeedbackIntegrator,
)
from backend.models import (
    AgentExecutionRecord,
    DecisionExplanation,
    EvaluationResult,
    ExperimentBatch,
    ExperimentalCondition,
    ExperimentalRun,
    HistoricalPerformanceRecord,
    PerformanceMeasurement,
    Task,
    TeamSelectionDecision,
)
from backend.routing.task_analyzer import TaskAnalyzer
from backend.routing.heuristic_selector import select_team_heuristically
from backend.routing.adaptive_selector import (
    GroupCAdaptiveSelector,
    select_team_adaptively,
    retrieve_authoritative_evidence_pool,
    sample_cost_posterior_mean,
    PRIOR_UNOBSERVED_TOKENS,
    PRIOR_UNOBSERVED_LATENCY_MS,
)
from backend.routing.schemas import TaskAnalysisResult


# ==============================================================================
# Helper Mock Ollama Client for Pure Dynamic Graph & Recovery Tests
# ==============================================================================

class DeterministicMockOllamaClient:
    """Mock OllamaClient generating valid structured responses and simulating controlled failure modes."""

    def __init__(
        self,
        fail_agent: Optional[str] = None,
        malform_agent: Optional[str] = None,
        transient_fail_agents: Optional[Dict[str, int]] = None,
        transient_exc: Optional[Exception] = None,
        omit_tokens_for_agents: Optional[List[str]] = None,
        custom_tokens_per_agent: Optional[Dict[str, Tuple[Optional[int], Optional[int]]]] = None,
    ):
        self.fail_agent = fail_agent
        self.malform_agent = malform_agent
        self.transient_fail_agents = {k.lower(): v for k, v in (transient_fail_agents or {}).items()}
        self.transient_exc = transient_exc
        self.omit_tokens_for_agents = [a.lower() for a in (omit_tokens_for_agents or [])]
        self.custom_tokens_per_agent = custom_tokens_per_agent or {}
        self.agent_call_counts: Dict[str, int] = {}

    def generate(self, prompt: str, system_prompt: str) -> Dict[str, Any]:
        sys_upper = system_prompt.upper()
        if "RESEARCHER AGENT" in sys_upper:
            role = "Researcher"
        elif "ANALYST AGENT" in sys_upper:
            role = "Analyst"
        elif "WRITER AGENT" in sys_upper:
            role = "Writer"
        elif "REVIEWER AGENT" in sys_upper:
            role = "Reviewer"
        else:
            role = "Unknown"

        role_lower = role.lower()
        self.agent_call_counts[role_lower] = self.agent_call_counts.get(role_lower, 0) + 1
        count = self.agent_call_counts[role_lower]

        # Simulate transient error
        if role_lower in self.transient_fail_agents and count <= self.transient_fail_agents[role_lower]:
            raise (self.transient_exc or TimeoutError(f"Transient model timeout on {role} attempt {count}"))

        # Simulate non-retryable / fatal error
        if self.fail_agent and self.fail_agent.lower() == role_lower:
            raise RuntimeError(f"Fatal unrecoverable error in {role}")

        # Simulate malformed output
        if self.malform_agent and self.malform_agent.lower() == role_lower:
            return {
                "response_text": "MALFORMED_OUTPUT: {invalid json unclosed string",
                "prompt_tokens": 100,
                "completion_tokens": 50,
                "inference_latency_ms": 20,
            }

        # Determine tokens
        if self.omit_tokens_for_agents and role_lower in self.omit_tokens_for_agents:
            p_tok, c_tok = None, None
        elif role in self.custom_tokens_per_agent:
            p_tok, c_tok = self.custom_tokens_per_agent[role]
        else:
            p_tok, c_tok = 200, 100

        # Structured payloads
        if role == "Researcher":
            payload = {
                "facts": ["Fact 1: Dynamic orchestration operational.", "Fact 2: Prequential barrier enforced."],
                "assumptions": ["Assumption: Deterministic mock environment."],
                "information_gaps": [],
                "research_summary": "Researcher findings verified.",
            }
        elif role == "Analyst":
            payload = {
                "implications": ["Linear workflow prevents cycle leaks."],
                "tradeoffs": ["Accuracy vs token footprint."],
                "supported_conclusions": ["Variable-sized teams conserve tokens."],
                "speculative_points": [],
                "analytical_recommendation": "Produce structured report.",
            }
        elif role == "Writer":
            payload = {
                "title": "AETHER Dynamic Multi-Agent Validation Report",
                "content": "Comprehensive end-to-end multi-agent evaluation deliverable.",
                "key_takeaways": ["Prequential isolation guaranteed.", "7 gates enforced."],
                "format_applied": "Markdown Report",
            }
        elif role == "Reviewer":
            payload = {
                "passed": True,
                "rubric_assessment": {
                    "correctness_score": 1.0,
                    "completeness_score": 1.0,
                    "coherence_score": 1.0,
                    "compliance_score": 1.0,
                },
                "issues_detected": [],
                "review_summary": "Deliverable satisfies all specifications.",
            }
        else:
            payload = {"status": "ok"}

        return {
            "response_text": json.dumps(payload),
            "prompt_tokens": p_tok,
            "completion_tokens": c_tok,
            "inference_latency_ms": 50,
        }


# ==============================================================================
# Database Helper Fixtures
# ==============================================================================

def _create_condition(db: Session, condition_id: str) -> ExperimentalCondition:
    cond = db.query(ExperimentalCondition).filter_by(id=condition_id).one_or_none()
    if not cond:
        cond = ExperimentalCondition(
            id=condition_id,
            name=f"Condition {condition_id}",
            description=f"Test condition {condition_id}",
            historical_memory_enabled=(condition_id == "GROUP_C"),
            selection_policy="HISTORY_INFORMED_ADAPTIVE" if condition_id == "GROUP_C" else "STATIC",
        )
        db.add(cond)
        db.flush()
    return cond


def _create_task(
    db: Session,
    task_key: str,
    category: str = "RESEARCH",
    complexity: int = 1,
    split: str = "CALIBRATION",
) -> Task:
    task = db.query(Task).filter_by(task_key=task_key).one_or_none()
    if not task:
        task = Task(
            id=uuid.uuid4(),
            task_key=task_key,
            title=f"Task {task_key}",
            prompt=f"Execute comprehensive research evaluation for {task_key}.",
            category=category,
            complexity_level=complexity,
            protocol_split=split,
            deterministic_constraints={"max_words": 1000},
        )
        db.add(task)
        db.flush()
    return task


def _create_batch(db: Session, condition_id: str, split: str = "CALIBRATION", domain: str = "RESEARCH") -> ExperimentBatch:
    batch = ExperimentBatch(
        id=uuid.uuid4(),
        name=f"Batch {condition_id} {split}",
        status="OPEN",
        audit_metadata={"condition_id": condition_id, "protocol_split": split, "domain": domain},
    )
    db.add(batch)
    db.flush()
    return batch


def _create_run(
    db: Session,
    task: Task,
    condition_id: str = "GROUP_C",
    run_number: int = 1,
    status: str = "COMPLETED",
    duration_ms: int = 15000,
) -> ExperimentalRun:
    _create_condition(db, condition_id)
    now = datetime.now(timezone.utc)
    started = now - timedelta(milliseconds=duration_ms)
    run = ExperimentalRun(
        id=uuid.uuid4(),
        task_id=task.id,
        condition_id=condition_id,
        run_number=run_number,
        status=status,
        model_id="qwen2.5:7b",
        model_quantization="Q4_K_M",
        context_window=4096,
        temperature=0.2,
        final_output="Comprehensive analysis deliverable verified by reviewer.",
        started_at=started,
        completed_at=now,
    )
    db.add(run)
    db.flush()
    return run


def _create_decision_and_agents(
    db: Session,
    run: ExperimentalRun,
    topology: List[str] = ["Researcher", "Writer"],
    prompt_tokens: Optional[int] = 400,
    completion_tokens: Optional[int] = 200,
) -> None:
    decision = TeamSelectionDecision(
        id=uuid.uuid4(),
        run_id=run.id,
        task_id=run.task_id,
        condition_id=run.condition_id,
        selected_topology=topology,
        candidate_topologies=[topology],
        confidence_score=0.95,
        created_at=datetime.now(timezone.utc),
    )
    db.add(decision)
    for idx, agent in enumerate(topology, 1):
        rec = AgentExecutionRecord(
            id=uuid.uuid4(),
            run_id=run.id,
            agent_name=agent,
            execution_order=idx,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            latency_ms=7500,
            status="COMPLETED",
            created_at=datetime.now(timezone.utc),
        )
        db.add(rec)
    db.flush()


def _create_evaluation(
    db: Session,
    run: ExperimentalRun,
    evaluator_type: str = "AUTOMATED",
    status: str = "SUCCESS",
    task_success: bool = True,
    quality_score: float = 0.90,
) -> EvaluationResult:
    eval_res = EvaluationResult(
        id=uuid.uuid4(),
        run_id=run.id,
        evaluator_type=evaluator_type,
        evaluation_sequence=1,
        rubric_version="v1.0",
        evaluator_id="REVIEWER_AGENT",
        rubric_quality_score=quality_score,
        rubric_correctness=quality_score,
        rubric_completeness=quality_score,
        rubric_coherence=quality_score,
        rubric_relevance=quality_score,
        constraint_success=True,
        constraint_score=1.0,
        pipeline_completion=True,
        task_success=task_success,
        task_success_reason="ALL_CRITERIA_SATISFIED" if task_success else "QUALITY_BELOW_THRESHOLD",
        status=status,
        telemetry_snapshot={
            "wall_clock_ms": 15000,
            "total_tokens": 600,
            "prompt_tokens": 400,
            "completion_tokens": 200,
        },
        created_at=datetime.now(timezone.utc),
    )
    db.add(eval_res)
    db.flush()
    return eval_res


# ==============================================================================
# Test Suite: Phase 7.5 End-to-End Dynamic Orchestration Validation
# ==============================================================================

class TestPhase75EndToEndIntegration:
    """End-to-End Dynamic Orchestration Integration Test Suite exercising all 23 scenarios."""

    # --------------------------------------------------------------------------
    # 1. Group A Complete Successful Execution
    # --------------------------------------------------------------------------
    def test_01_group_a_complete_successful_execution(self):
        """Scenario 1: Fixed 4-agent baseline executes canonical order without historical evidence."""
        client = DeterministicMockOllamaClient()
        topology = ["Researcher", "Analyst", "Writer", "Reviewer"]
        wf = DynamicWorkflow(selected_topology=topology, ollama_client=client)

        res = wf.run(
            task_prompt="Investigate multi-agent systems.",
            task_category="RESEARCH",
            complexity_level=2,
        )

        assert res["status"] == "COMPLETED"
        assert res["execution_status"] == "COMPLETED"
        assert res["completed_agents"] == ["Researcher", "Analyst", "Writer", "Reviewer"]
        assert res["final_output"] is not None
        assert res["reviewer_output"]["passed"] is True
        assert len(res["node_traces"]) == 4

    # --------------------------------------------------------------------------
    # 2. Group B Complete Successful Execution
    # --------------------------------------------------------------------------
    def test_02_group_b_complete_successful_execution(self):
        """Scenario 2: Group B deterministic heuristic selection executes selected topology."""
        analysis = TaskAnalyzer().analyze_task(
            task_prompt="Write a Python sorting script.",
            declared_category="CODING",
            declared_complexity=1,
        )
        sel = select_team_heuristically(analysis)
        assert "Writer" in sel.selected_topology

        client = DeterministicMockOllamaClient()
        wf = DynamicWorkflow(selected_topology=sel.selected_topology, ollama_client=client)
        res = wf.run(task_prompt="Write a Python sorting script.", task_category="CODING")

        assert res["status"] == "COMPLETED"
        assert res["completed_agents"] == sel.selected_topology

    # --------------------------------------------------------------------------
    # 3. Group C Cold-Start Execution
    # --------------------------------------------------------------------------
    def test_03_group_c_cold_start_execution(self, test_db_session: Session):
        """Scenario 3: Group C cold start (N_tasks < 3) delegates cleanly to Group B heuristic."""
        task = _create_task(test_db_session, "AETHER-TASK-001", "RESEARCH", 1, "CALIBRATION")
        analysis = TaskAnalyzer().analyze_task(task_prompt=task.prompt, db_task=task)

        # In cold-start (zero historical records), Group C delegates to Group B
        sel = select_team_adaptively(
            task_analysis=analysis,
            condition_id="GROUP_C",
            current_task_id=task.task_key,
            task_id=task.id,
            run_id=uuid.uuid4(),
            run_number=1,
            db_session=test_db_session,
        )

        assert sel.cold_start_fallback_triggered is True
        assert sel.delegated_to_condition == "GROUP_B"
        assert sel.fallback_type == "COLD_START_DELEGATION"
        assert "Group B" in (sel.justification_text or "")

    # --------------------------------------------------------------------------
    # 4. Group C Execution Using Eligible Historical Evidence
    # --------------------------------------------------------------------------
    def test_04_group_c_execution_using_eligible_historical_evidence(self, test_db_session: Session):
        """Scenario 4: Group C warm-start draws Thompson samples over prior historical snapshot."""
        integrator = ExecutionFeedbackIntegrator(test_db_session)
        # Seed 3 distinct calibration tasks with full valid execution and evaluation (2 runs per task => N_tasks=3, N_runs=6)
        for i in range(1, 4):
            t = _create_task(test_db_session, f"AETHER-TASK-00{i}", "Technical Reasoning", 1, "CALIBRATION")
            for r_num in [1, 2]:
                r = _create_run(test_db_session, t, "GROUP_C", r_num, "COMPLETED", 15000)
                _create_decision_and_agents(
                    test_db_session, r, ["Researcher", "Analyst", "Writer", "Reviewer"]
                )
                _create_evaluation(test_db_session, r, "AUTOMATED", "SUCCESS", True, 0.92)
                integrator.process_run_feedback(r.id, enforce_repetition_barrier=False)

        task4 = _create_task(test_db_session, "AETHER-TASK-004", "Technical Reasoning", 1, "CALIBRATION")
        analysis = TaskAnalyzer().analyze_task(task_prompt=task4.prompt, db_task=task4)

        sel = select_team_adaptively(
            task_analysis=analysis,
            condition_id="GROUP_C",
            current_task_id=task4.task_key,
            task_id=task4.id,
            run_id=uuid.uuid4(),
            run_number=1,
            db_session=test_db_session,
        )

        assert sel.cold_start_fallback_triggered is False
        assert sel.selected_topology is not None
        assert "posterior_parameters" in sel.model_dump()

    # --------------------------------------------------------------------------
    # 5. Variable-Size Dynamic Team Execution
    # --------------------------------------------------------------------------
    def test_05_variable_size_dynamic_team_execution(self):
        """Scenario 5: Dynamic LangGraph builds and executes 2, 3, and 4 agent topologies."""
        client = DeterministicMockOllamaClient()

        # 2-agent: Analyst -> Writer
        wf2 = DynamicWorkflow(selected_topology=["Analyst", "Writer"], ollama_client=client)
        res2 = wf2.run("Analyze metrics.", "ANALYSIS", 1)
        assert res2["completed_agents"] == ["Analyst", "Writer"]

        # 3-agent: Researcher -> Writer -> Reviewer
        wf3 = DynamicWorkflow(selected_topology=["Researcher", "Writer", "Reviewer"], ollama_client=client)
        res3 = wf3.run("Write brief.", "CREATIVE", 2)
        assert res3["completed_agents"] == ["Researcher", "Writer", "Reviewer"]

        # 4-agent: Full pipeline
        wf4 = DynamicWorkflow(selected_topology=["Researcher", "Analyst", "Writer", "Reviewer"], ollama_client=client)
        res4 = wf4.run("Comprehensive evaluation.", "RESEARCH", 3)
        assert len(res4["completed_agents"]) == 4

    # --------------------------------------------------------------------------
    # 6. Agent Handoff Integrity
    # --------------------------------------------------------------------------
    def test_06_agent_handoff_integrity(self):
        """Scenario 6: Inter-agent handoffs are validated, self-handoffs prohibited, and traces recorded."""
        state: DynamicPipelineState = {
            "task_id": "T1",
            "run_id": "R1",
            "condition_id": "GROUP_C",
            "task_prompt": "Investigate handoff integrity.",
            "category": "RESEARCH",
            "complexity_level": 1,
            "deterministic_constraints": {},
            "current_agent": "Researcher",
            "completed_agents": ["Researcher"],
            "agent_outputs": {
                "Researcher": {
                    "facts": ["Fact A", "Fact B"],
                    "assumptions": [],
                    "information_gaps": [],
                    "research_summary": "Summary verified.",
                    "is_valid": True,
                }
            },
            "researcher_output": {
                "facts": ["Fact A", "Fact B"],
                "assumptions": [],
                "information_gaps": [],
                "research_summary": "Summary verified.",
                "is_valid": True,
            },
            "status": "COMPLETED",
            "execution_status": "COMPLETED",
            "node_traces": [],
            "collaboration_traces": [],
            "error_message": None,
            "error_details": None,
            "final_output": None,
            "reviewer_output": None,
        }

        # Valid handoff: Researcher -> Writer
        contract, trace = ContextBuilder.create_handoff(
            source_agent="Researcher",
            destination_agent="Writer",
            state=state,
            selected_topology=["Researcher", "Writer"],
            handoff_order=1,
        )
        assert contract is not None
        assert trace.status == "ACCEPTED"
        assert trace.is_valid is True

        # Invalid self-handoff prohibited
        c_self, t_self = ContextBuilder.create_handoff(
            source_agent="Writer",
            destination_agent="Writer",
            state=state,
            selected_topology=["Researcher", "Writer"],
            handoff_order=2,
        )
        assert c_self is None
        assert t_self.status == "REJECTED"
        assert "Self-handoff" in t_self.exclusion_reason

    # --------------------------------------------------------------------------
    # 7. Conditional Transition After Successful Execution
    # --------------------------------------------------------------------------
    def test_07_conditional_transition_after_successful_execution(self):
        """Scenario 7: should_continue evaluates 'continue' for successful state and 'halt' for failure."""
        completed_state: DynamicPipelineState = {"execution_status": "COMPLETED", "status": "COMPLETED"}
        failed_state: DynamicPipelineState = {"execution_status": "FAILED", "status": "FAILED"}

        assert DynamicWorkflow.should_continue(completed_state) == "continue"
        assert DynamicWorkflow.should_continue(failed_state) == "halt"

    # --------------------------------------------------------------------------
    # 8. Recovery After Transient Failure
    # --------------------------------------------------------------------------
    def test_08_recovery_after_transient_failure(self):
        """Scenario 8: Agent recovers on attempt 2 after transient timeout, capturing attempt traces."""
        client = DeterministicMockOllamaClient(transient_fail_agents={"researcher": 1})
        wf = DynamicWorkflow(selected_topology=["Researcher", "Writer"], ollama_client=client)

        res = wf.run(task_prompt="Test transient recovery.", task_category="RESEARCH")
        assert res["status"] == "COMPLETED"

        r_trace = next(t for t in res["node_traces"] if t["agent_name"] == "Researcher")
        assert r_trace["attempts_count"] == 2
        assert r_trace["recovered"] is True
        assert len(r_trace["attempt_traces"]) == 2
        assert r_trace["attempt_traces"][0]["status"] == "FAILED"
        assert r_trace["attempt_traces"][1]["status"] == "COMPLETED"

    # --------------------------------------------------------------------------
    # 9. Retry Exhaustion and Safe Termination
    # --------------------------------------------------------------------------
    def test_09_retry_exhaustion_and_safe_termination(self):
        """Scenario 9: 3 consecutive transient failures exhaust retry policy (3 attempts), halting workflow."""
        client = DeterministicMockOllamaClient(transient_fail_agents={"researcher": 5})
        wf = DynamicWorkflow(selected_topology=["Researcher", "Writer"], ollama_client=client)

        res = wf.run(task_prompt="Test retry exhaustion.", task_category="RESEARCH")
        assert res["status"] == "FAILED"
        assert res["execution_status"] == "FAILED"
        assert "Writer" not in res["completed_agents"]  # Writer never executed due to conditional halt

        r_trace = next(t for t in res["node_traces"] if t["agent_name"] == "Researcher")
        assert r_trace["attempts_count"] == 3
        assert r_trace["status"] == "FAILED"
        assert r_trace["attempts_count"] == r_trace.get("max_attempts", 3)

    # --------------------------------------------------------------------------
    # 10. Malformed Writer Output
    # --------------------------------------------------------------------------
    def test_10_malformed_writer_output(self):
        """Scenario 10: Unparseable Writer deliverable is classified MALFORMED_OUTPUT and halts pipeline."""
        client = DeterministicMockOllamaClient(malform_agent="Writer")
        wf = DynamicWorkflow(selected_topology=["Researcher", "Writer", "Reviewer"], ollama_client=client)

        res = wf.run(task_prompt="Test malformed writer output.", task_category="RESEARCH")
        assert res["status"] == "FAILED"
        assert res["final_output"] is None
        assert "Reviewer" not in res["completed_agents"]

    # --------------------------------------------------------------------------
    # 11. Evaluation Failure and Rejection
    # --------------------------------------------------------------------------
    def test_11_evaluation_failure_and_rejection(self, test_db_session: Session):
        """Scenario 11: Evaluator crash sets evaluator_status='FAILED', rejected at Gate 4."""
        task = _create_task(test_db_session, "AETHER-TASK-011", "RESEARCH", 1, "CALIBRATION")
        run = _create_run(test_db_session, task, "GROUP_C", 1, "COMPLETED", 15000)

        feedback = ExecutionFeedback(
            task_id=task.id,
            run_id=run.id,
            condition_id="GROUP_C",
            run_number=1,
            execution_status="COMPLETED",
            total_wall_clock_ms=15000,
            total_tokens=600,
            rubric_quality_score=0.90,
            task_success=True,
            evaluator_status="FAILED",  # Evaluator failed!
            evaluator_type="AUTOMATED",
            protocol_split="CALIBRATION",
            selected_topology=["Researcher", "Writer"],
        )

        val = validate_execution_feedback(test_db_session, feedback)
        assert val.is_eligible_for_history is False
        assert val.failed_gate == EligibilityGate.GATE_4_EXECUTION_SUCCESS.value

    # --------------------------------------------------------------------------
    # 12. Complete Token Measurement
    # --------------------------------------------------------------------------
    def test_12_complete_token_measurement(self, test_db_session: Session):
        """Scenario 12: Complete prompt and completion tokens update Metric M-06."""
        task = _create_task(test_db_session, "AETHER-TASK-012", "RESEARCH", 1, "CALIBRATION")
        run = _create_run(test_db_session, task, "GROUP_C", 1, "COMPLETED", 12000)
        _create_decision_and_agents(test_db_session, run, ["Writer"], prompt_tokens=500, completion_tokens=250)
        _create_evaluation(test_db_session, run, "AUTOMATED", "SUCCESS", True, 0.90)

        tok = extract_run_tokens(run, db=test_db_session)
        assert tok == 750

    # --------------------------------------------------------------------------
    # 13. Partial Token Measurement
    # --------------------------------------------------------------------------
    def test_13_partial_token_measurement(self, test_db_session: Session):
        """Scenario 13: Partial tokens preserve valid latency and success but are excluded from M-06."""
        task = _create_task(test_db_session, "AETHER-TASK-013", "RESEARCH", 1, "CALIBRATION")
        run = _create_run(test_db_session, task, "GROUP_C", 1, "COMPLETED", 14000)
        _create_decision_and_agents(test_db_session, run, ["Writer"], prompt_tokens=500, completion_tokens=None)
        _create_evaluation(test_db_session, run, "AUTOMATED", "SUCCESS", True, 0.90)

        assert extract_run_tokens(run, db=test_db_session) is None

        # Evaluator run eligibility is True for overall run (latency & success admitted)
        outcome = evaluate_run_eligibility(test_db_session, run)
        assert outcome.is_eligible is True
        assert outcome.gate_details["total_tokens"] is None

    # --------------------------------------------------------------------------
    # 14. Unmeasured Token Telemetry
    # --------------------------------------------------------------------------
    def test_14_unmeasured_token_telemetry(self, test_db_session: Session):
        """Scenario 14: Unmeasured tokens are preserved as None, never fabricated as zero."""
        task = _create_task(test_db_session, "AETHER-TASK-014", "RESEARCH", 1, "CALIBRATION")
        run = _create_run(test_db_session, task, "GROUP_C", 1, "COMPLETED", 10000)
        _create_decision_and_agents(test_db_session, run, ["Writer"], prompt_tokens=None, completion_tokens=None)
        _create_evaluation(test_db_session, run, "AUTOMATED", "SUCCESS", True, 0.90)

        assert extract_run_tokens(run, db=test_db_session) is None
        outcome = evaluate_run_eligibility(test_db_session, run)
        assert outcome.is_eligible is True
        assert outcome.gate_details["total_tokens"] is None

    # --------------------------------------------------------------------------
    # 15. Group A and B Historical Update Rejection
    # --------------------------------------------------------------------------
    def test_15_group_a_and_b_historical_update_rejection(self, test_db_session: Session):
        """Scenario 15: Baseline groups A and B are strictly rejected at Gate 1."""
        task = _create_task(test_db_session, "AETHER-TASK-015", "RESEARCH", 1, "CALIBRATION")

        for cond_id in ["GROUP_A", "GROUP_B"]:
            fb = ExecutionFeedback(
                task_id=task.id,
                run_id=uuid.uuid4(),
                condition_id=cond_id,
                run_number=1,
                execution_status="COMPLETED",
                total_wall_clock_ms=12000,
                total_tokens=500,
                rubric_quality_score=0.90,
                task_success=True,
                evaluator_status="SUCCESS",
                evaluator_type="AUTOMATED",
                protocol_split="CALIBRATION",
            )
            val = validate_execution_feedback(test_db_session, fb)
            assert val.is_eligible_for_history is False
            assert val.failed_gate == EligibilityGate.GATE_1_CONDITION.value

    # --------------------------------------------------------------------------
    # 16. Group C Calibration Feedback Admission
    # --------------------------------------------------------------------------
    def test_16_group_c_calibration_feedback_admission(self, test_db_session: Session):
        """Scenario 16: Group C calibration run passing all 7 gates is admitted."""
        task = _create_task(test_db_session, "AETHER-TASK-016", "RESEARCH", 1, "CALIBRATION")
        run = _create_run(test_db_session, task, "GROUP_C", 1, "COMPLETED", 15000)
        _create_decision_and_agents(test_db_session, run, ["Researcher", "Writer"])
        _create_evaluation(test_db_session, run, "AUTOMATED", "SUCCESS", True, 0.92)

        fb = ExecutionFeedback(
            task_id=task.id,
            run_id=run.id,
            condition_id="GROUP_C",
            run_number=1,
            execution_status="COMPLETED",
            total_wall_clock_ms=15000,
            total_tokens=600,
            rubric_quality_score=0.92,
            task_success=True,
            evaluator_status="SUCCESS",
            evaluator_type="AUTOMATED",
            protocol_split="CALIBRATION",
            selected_topology=["Researcher", "Writer"],
        )
        val = validate_execution_feedback(test_db_session, fb)
        assert val.is_eligible_for_history is True

    # --------------------------------------------------------------------------
    # 17. Three-Repetition Completion Barrier
    # --------------------------------------------------------------------------
    def test_17_three_repetition_completion_barrier(self, test_db_session: Session):
        """Scenario 17: Rep 1 & 2 are PENDING_BARRIER; Rep 3 atomically commits all 3 runs."""
        task = _create_task(test_db_session, "AETHER-TASK-017", "RESEARCH", 1, "CALIBRATION")
        integrator = ExecutionFeedbackIntegrator(test_db_session)

        # Repetition 1
        r1 = _create_run(test_db_session, task, "GROUP_C", 1, "COMPLETED", 12000)
        _create_decision_and_agents(test_db_session, r1, ["Researcher", "Writer"])
        _create_evaluation(test_db_session, r1, "AUTOMATED", "SUCCESS", True, 0.90)
        res1 = integrator.process_run_feedback(r1.id, enforce_repetition_barrier=True)
        assert res1.status == FeedbackStatus.PENDING_BARRIER
        assert test_db_session.query(HistoricalPerformanceRecord).count() == 0

        # Repetition 2
        r2 = _create_run(test_db_session, task, "GROUP_C", 2, "COMPLETED", 12000)
        _create_decision_and_agents(test_db_session, r2, ["Researcher", "Writer"])
        _create_evaluation(test_db_session, r2, "AUTOMATED", "SUCCESS", True, 0.90)
        res2 = integrator.process_run_feedback(r2.id, enforce_repetition_barrier=True)
        assert res2.status == FeedbackStatus.PENDING_BARRIER
        assert test_db_session.query(HistoricalPerformanceRecord).count() == 0

        # Repetition 3 -> Barrier satisfied!
        r3 = _create_run(test_db_session, task, "GROUP_C", 3, "COMPLETED", 12000)
        _create_decision_and_agents(test_db_session, r3, ["Researcher", "Writer"])
        _create_evaluation(test_db_session, r3, "AUTOMATED", "SUCCESS", True, 0.90)
        res3 = integrator.process_run_feedback(r3.id, enforce_repetition_barrier=True)
        assert res3.status == FeedbackStatus.ACCEPTED
        assert res3.sample_count == 3
        rec = test_db_session.query(HistoricalPerformanceRecord).one()
        assert rec.sample_count == 3
        assert len(rec.source_run_ids) == 3

    # --------------------------------------------------------------------------
    # 18. Duplicate Feedback Submission
    # --------------------------------------------------------------------------
    def test_18_duplicate_feedback_submission(self, test_db_session: Session):
        """Scenario 18: Resubmission of an already-processed run ID returns ALREADY_PROCESSED."""
        task = _create_task(test_db_session, "AETHER-TASK-018", "RESEARCH", 1, "CALIBRATION")
        run = _create_run(test_db_session, task, "GROUP_C", 1, "COMPLETED", 12000)
        _create_decision_and_agents(test_db_session, run, ["Researcher", "Writer"])
        _create_evaluation(test_db_session, run, "AUTOMATED", "SUCCESS", True, 0.90)

        integrator = ExecutionFeedbackIntegrator(test_db_session)
        res1 = integrator.process_run_feedback(run.id, enforce_repetition_barrier=False)
        assert res1.status == FeedbackStatus.ACCEPTED

        # Resubmit identical run ID
        res2 = integrator.process_run_feedback(run.id, enforce_repetition_barrier=False)
        assert res2.status == FeedbackStatus.ALREADY_PROCESSED
        assert res2.failed_gate == EligibilityGate.GATE_7_DUPLICATE_PREVENTION.value

    # --------------------------------------------------------------------------
    # 19. Repetition Overflow Rejection
    # --------------------------------------------------------------------------
    def test_19_repetition_overflow_rejection(self, test_db_session: Session):
        """Scenario 19: An unauthorized 4th repetition is quarantined with REPETITION_BARRIER_OVERFLOW."""
        task = _create_task(test_db_session, "AETHER-TASK-019", "RESEARCH", 1, "CALIBRATION")
        integrator = ExecutionFeedbackIntegrator(test_db_session)

        runs = []
        for r_num in [1, 2, 3, 4]:
            r = _create_run(test_db_session, task, "GROUP_C", r_num, "COMPLETED", 12000)
            _create_decision_and_agents(test_db_session, r, ["Researcher", "Writer"])
            _create_evaluation(test_db_session, r, "AUTOMATED", "SUCCESS", True, 0.90)
            runs.append(r)

        # 4 completed runs present -> Barrier sees 4 runs, overflows
        res = integrator.process_run_feedback(runs[-1].id, enforce_repetition_barrier=True)
        assert res.status == FeedbackStatus.REJECTED
        assert res.failed_gate == "REPETITION_BARRIER_OVERFLOW"

    # --------------------------------------------------------------------------
    # 20. Database Transaction Rollback
    # --------------------------------------------------------------------------
    def test_20_database_transaction_rollback(self, test_db_session: Session):
        """Scenario 20: Database error during feedback integration triggers automatic rollback."""
        task = _create_task(test_db_session, "AETHER-TASK-020", "RESEARCH", 1, "CALIBRATION")
        run = _create_run(test_db_session, task, "GROUP_C", 1, "COMPLETED", 12000)

        feedback = ExecutionFeedback(
            task_id=task.id,
            run_id=run.id,
            condition_id="GROUP_C",
            run_number=1,
            execution_status="COMPLETED",
            total_wall_clock_ms=12000,
            total_tokens=500,
            rubric_quality_score=0.90,
            task_success=True,
            evaluator_status="SUCCESS",
            evaluator_type="AUTOMATED",
            protocol_split="CALIBRATION",
            selected_topology=["Researcher", "Writer"],
        )

        with patch("backend.evaluation.feedback_integration.apply_historical_update", side_effect=RuntimeError("Simulated DB Disk Full")):
            res = integrate_execution_feedback(test_db_session, feedback, enforce_repetition_barrier=False)
            assert res.status == FeedbackStatus.ERROR
            assert "Simulated DB Disk Full" in (res.reason or "")

    # --------------------------------------------------------------------------
    # 21. Subsequent Task Snapshot Retrieval
    # --------------------------------------------------------------------------
    def test_21_subsequent_task_snapshot_retrieval(self, test_db_session: Session):
        """Scenario 21: Evidence admitted from Task 1 is observable at Task 2 (S1 progression)."""
        selector = GroupCAdaptiveSelector(db_session=test_db_session)

        # Snapshot before Task 1: S0 empty
        snap_0 = selector.retrieve_calibration_snapshot(current_task_id="AETHER-TASK-001")
        assert len(snap_0.records) == 0

        # Commit historical record for Task 1 via valid run & feedback processing
        t1 = _create_task(test_db_session, "AETHER-TASK-001", "RESEARCH", 1, "CALIBRATION")
        r1 = _create_run(test_db_session, t1, "GROUP_C", 1, "COMPLETED", 14000)
        _create_decision_and_agents(test_db_session, r1, ["Researcher", "Writer"])
        _create_evaluation(test_db_session, r1, "AUTOMATED", "SUCCESS", True, 0.95)

        integrator = ExecutionFeedbackIntegrator(test_db_session)
        integrator.process_run_feedback(r1.id, enforce_repetition_barrier=False)

        # Snapshot at Task 2: S1 contains Task 1 record
        snap_1 = selector.retrieve_calibration_snapshot(current_task_id="AETHER-TASK-002")
        assert len(snap_1.records) == 1
        assert snap_1.records[0].topology_signature == "Researcher->Writer"

    # --------------------------------------------------------------------------
    # 22. Held-Out S40 Immutability
    # --------------------------------------------------------------------------
    def test_22_held_out_s40_immutability(self, test_db_session: Session):
        """Scenario 22: Held-out tasks 41-60 observe identical frozen S40 snapshot and cannot update history."""
        selector = GroupCAdaptiveSelector(db_session=test_db_session)
        task_h41 = _create_task(test_db_session, "AETHER-TASK-041", "RESEARCH", 2, "HELD_OUT")
        task_h50 = _create_task(test_db_session, "AETHER-TASK-050", "ANALYSIS", 3, "HELD_OUT")

        snap_41 = selector.retrieve_calibration_snapshot(current_task_id=task_h41.task_key)
        snap_50 = selector.retrieve_calibration_snapshot(current_task_id=task_h50.task_key)

        assert snap_41.is_frozen is True
        assert snap_50.is_frozen is True
        assert snap_41.fingerprint == snap_50.fingerprint

        # Verify held-out feedback is rejected at Gate 2
        run = _create_run(test_db_session, task_h41, "GROUP_C", 1, "COMPLETED", 15000)

        fb_held = ExecutionFeedback(
            task_id=task_h41.id,
            run_id=run.id,
            condition_id="GROUP_C",
            run_number=1,
            execution_status="COMPLETED",
            total_wall_clock_ms=15000,
            total_tokens=600,
            rubric_quality_score=0.90,
            task_success=True,
            evaluator_status="SUCCESS",
            evaluator_type="AUTOMATED",
            protocol_split="HELD_OUT",
            selected_topology=["Researcher", "Writer"],
        )
        val = validate_execution_feedback(test_db_session, fb_held)
        assert val.is_eligible_for_history is False
        assert val.failed_gate == EligibilityGate.GATE_2_SPLIT.value

    # --------------------------------------------------------------------------
    # 23. Full Task-to-Feedback-to-Next-Selection Integration (API Route Level)
    # --------------------------------------------------------------------------
    def test_23_full_task_to_feedback_to_next_selection_integration(
        self, test_client: TestClient, test_db_session: Session
    ):
        """Scenario 23: Complete API-to-historical-feedback path: Task 1 (3 reps) commits S1 -> Task 2 selects adaptively."""
        _create_condition(test_db_session, "GROUP_C")
        batch = _create_batch(test_db_session, "GROUP_C", "CALIBRATION", "RESEARCH")

        task1 = _create_task(test_db_session, "AETHER-TASK-001", "RESEARCH", 1, "CALIBRATION")
        task2 = _create_task(test_db_session, "AETHER-TASK-002", "RESEARCH", 1, "CALIBRATION")

        # Mock DynamicWorkflow to provide deterministic responses for API executions
        mock_pipeline_res = {
            "task_id": str(task1.id),
            "run_id": None,
            "condition_id": "GROUP_C",
            "selected_topology": ["Researcher", "Writer"],
            "completed_agents": ["Researcher", "Writer"],
            "status": "COMPLETED",
            "execution_status": "COMPLETED",
            "final_output": "Comprehensive research evaluation deliverable.",
            "reviewer_output": {
                "passed": True,
                "rubric_assessment": {
                    "correctness_score": 1.0,
                    "completeness_score": 1.0,
                    "coherence_score": 1.0,
                    "relevance_score": 1.0,
                },
            },
            "node_traces": [
                {
                    "agent_name": "Researcher",
                    "execution_order": 1,
                    "status": "COMPLETED",
                    "latency_ms": 7000,
                    "prompt_tokens": 400,
                    "completion_tokens": 200,
                    "prompt_tokens_status": "COMPLETE",
                    "completion_tokens_status": "COMPLETE",
                    "token_measurement_status": "COMPLETE",
                    "known_tokens_subtotal": 600,
                    "attempts_count": 1,
                },
                {
                    "agent_name": "Writer",
                    "execution_order": 2,
                    "status": "COMPLETED",
                    "latency_ms": 8000,
                    "prompt_tokens": 500,
                    "completion_tokens": 250,
                    "prompt_tokens_status": "COMPLETE",
                    "completion_tokens_status": "COMPLETE",
                    "token_measurement_status": "COMPLETE",
                    "known_tokens_subtotal": 750,
                    "attempts_count": 1,
                },
            ],
            "collaboration_traces": [
                {
                    "handoff_order": 1,
                    "source_agent": "Researcher",
                    "destination_agent": "Writer",
                    "status": "ACCEPTED",
                    "is_valid": True,
                }
            ],
        }

        with patch("backend.routes.tasks.DynamicWorkflow") as mock_dw_cls:
            mock_dw = MagicMock()
            def mock_run_fn(**kwargs):
                out = dict(mock_pipeline_res)
                out["run_id"] = kwargs.get("run_id")
                out["task_id"] = kwargs.get("task_id")
                return out
            mock_dw.run.side_effect = mock_run_fn
            mock_dw_cls.return_value = mock_dw

            # Execute Task 1 Repetition 1
            payload1 = {
                "task_key": task1.task_key,
                "condition_id": "GROUP_C",
                "execution_mode": "CONTROLLED",
                "batch_id": str(batch.id),
                "persist_to_db": True,
            }
            resp1 = test_client.post("/api/tasks/execute", json=payload1)
            assert resp1.status_code == 200
            assert resp1.json()["historical_update"]["status"] == "PENDING_BARRIER"

            # Execute Task 1 Repetition 2
            resp2 = test_client.post("/api/tasks/execute", json=payload1)
            assert resp2.status_code == 200
            assert resp2.json()["historical_update"]["status"] == "PENDING_BARRIER"

            # Execute Task 1 Repetition 3 -> Barrier finalized!
            resp3 = test_client.post("/api/tasks/execute", json=payload1)
            assert resp3.status_code == 200
            data3 = resp3.json()
            assert data3["historical_update"]["status"] == "ACCEPTED"
            assert data3["historical_update"]["sample_count"] == 3

            # Verify Task 1 historical record exists in DB
            rec = test_db_session.query(HistoricalPerformanceRecord).filter_by(task_category="RESEARCH", complexity_level=1).one()
            assert rec.sample_count == 3
            assert rec.mean_tokens == 1350.0  # (600 + 750)

            # Now execute Task 2 Repetition 1: Should retrieve snapshot S1 containing Task 1 evidence
            payload2 = {
                "task_key": task2.task_key,
                "condition_id": "GROUP_C",
                "execution_mode": "CONTROLLED",
                "batch_id": str(batch.id),
                "persist_to_db": True,
            }
            resp_t2 = test_client.post("/api/tasks/execute", json=payload2)
            assert resp_t2.status_code == 200
            data_t2 = resp_t2.json()
            assert data_t2["status"] == "COMPLETED"
            assert data_t2["historical_update"]["status"] == "PENDING_BARRIER"
