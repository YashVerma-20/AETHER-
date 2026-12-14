"""AETHER Dynamic LangGraph Orchestration Pipeline.

Implements dynamically constructed LangGraph execution graphs tailored to
arbitrary valid selected team topologies (e.g. Group A fixed baseline,
Group B heuristic selection, Group C history-informed adaptive selection).

Features:
- Dynamic LangGraph construction based on supplied selected_topology.
- Strict sequential collaboration topology execution.
- Typed shared execution state (DynamicPipelineState).
- Predecessor context passing across variable team configurations.
- Sequential Writer Guarantee enforcement.
- Strict topology validation (rejects unknown agents, empty lists, duplicates, order violations).
- Fail-closed structured failure handling and comprehensive node telemetry.
"""

import json
import logging
import time
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Set

from langgraph.graph import StateGraph, START, END

from backend.agents.ollama_client import OllamaClient
from backend.agents.pipeline import safe_json_parse
from backend.agents.prompts import (
    RESEARCHER_SYSTEM_PROMPT,
    ANALYST_SYSTEM_PROMPT,
    WRITER_SYSTEM_PROMPT,
    REVIEWER_SYSTEM_PROMPT,
)
from backend.agents.schemas import (
    DynamicPipelineState,
    DynamicPipelineStateModel,
    RuntimeStateValidationError,
    validate_dynamic_pipeline_state,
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
    classify_failure,
    execute_agent_with_retry,
)
from backend.execution_registry import ExecutionEvent

logger = logging.getLogger(__name__)


# Canonical agent display names and aliases
CANONICAL_AGENT_NAMES: Dict[str, str] = {
    "researcher": "Researcher",
    "analyst": "Analyst",
    "writer": "Writer",
    "reviewer": "Reviewer",
}

VALID_AGENT_IDS: Set[str] = {"Researcher", "Analyst", "Writer", "Reviewer"}

CANONICAL_ORDER_RANK: Dict[str, int] = {
    "Researcher": 1,
    "Analyst": 2,
    "Writer": 3,
    "Reviewer": 4,
}


class InvalidTopologyError(ValueError):
    """Raised when an invalid, empty, or rule-violating collaboration topology is provided."""
    pass


def validate_topology(selected_topology: List[str]) -> List[str]:
    """Validate and normalize a collaboration topology.

    Enforces:
    1. Non-empty list of string agent identifiers.
    2. All agents belong to the approved capability catalog (Researcher, Analyst, Writer, Reviewer).
    3. No duplicate agents.
    4. Sequential Writer Guarantee: Writer must be present.
    5. Canonical sequential collaboration ordering: Researcher -> Analyst -> Writer -> Reviewer.
    """
    if not isinstance(selected_topology, list) or len(selected_topology) == 0:
        raise InvalidTopologyError(
            f"Invalid topology: selected_topology must be a non-empty list of agent identifiers (got {selected_topology!r})."
        )

    normalized: List[str] = []
    seen: Set[str] = set()

    for agent_raw in selected_topology:
        if not isinstance(agent_raw, str) or not agent_raw.strip():
            raise InvalidTopologyError(
                f"Invalid agent identifier: each agent identifier must be a non-empty string (got {agent_raw!r})."
            )
        clean = agent_raw.strip().lower()
        canonical = CANONICAL_AGENT_NAMES.get(clean)
        if not canonical or canonical not in VALID_AGENT_IDS:
            raise InvalidTopologyError(
                f"Unknown agent identifier '{agent_raw}'. Supported agents are: {sorted(list(VALID_AGENT_IDS))}."
            )
        if canonical in seen:
            raise InvalidTopologyError(
                f"Duplicate agent detected in topology: '{canonical}' appears multiple times in {selected_topology}."
            )
        seen.add(canonical)
        normalized.append(canonical)

    # Enforce Sequential Writer Guarantee
    if "Writer" not in normalized:
        raise InvalidTopologyError(
            f"Topology violates Writer Guarantee: 'Writer' must be included to generate task deliverable (got {normalized})."
        )

    # Enforce Canonical Sequential Collaboration Ordering
    for i in range(len(normalized) - 1):
        rank_curr = CANONICAL_ORDER_RANK[normalized[i]]
        rank_next = CANONICAL_ORDER_RANK[normalized[i + 1]]
        if rank_curr >= rank_next:
            raise InvalidTopologyError(
                f"Topology ordering violation: agents must preserve canonical sequential collaboration ordering "
                f"(Researcher -> Analyst -> Writer -> Reviewer). Found '{normalized[i]}' before '{normalized[i + 1]}'."
            )

    return normalized


class DynamicWorkflow:
    """Manages dynamic construction and invocation of LangGraph workflows from selected topologies."""

    def __init__(
        self,
        selected_topology: List[str],
        ollama_client: Optional[OllamaClient] = None,
        retry_policy: Optional[RetryPolicy] = None,
        progress_callback: Optional[Callable[[ExecutionEvent], None]] = None,
    ):
        self.selected_topology: List[str] = validate_topology(selected_topology)
        self.client = ollama_client or OllamaClient()
        self.retry_policy = retry_policy or RetryPolicy()
        self.progress_callback = progress_callback
        self.graph = self._build_graph()

    def _emit(self, event: ExecutionEvent) -> None:
        """Deliver progress event to callback if configured."""
        if self.progress_callback:
            try:
                self.progress_callback(event)
            except Exception as exc:
                logger.warning("Progress callback raised: %s", exc)

    @staticmethod
    def should_continue(state: DynamicPipelineState) -> str:
        """Evaluate conditional transition: continue to next agent or halt at END."""
        if state.get("execution_status") == "FAILED" or state.get("status") == "FAILED":
            return "halt"
        return "continue"

    def _build_graph(self):
        """Construct stateful LangGraph matching the exact selected topology sequence with conditional transitions."""
        workflow = StateGraph(DynamicPipelineState)

        # Register nodes dynamically
        for agent in self.selected_topology:
            node_name = agent.lower()
            handler = getattr(self, f"_{node_name}_node")
            workflow.add_node(node_name, handler)

        # Connect linear sequential edges: START -> agent_0
        workflow.add_edge(START, self.selected_topology[0].lower())

        # Connect intermediate nodes with conditional transitions: continue to next node, or halt to END
        for i in range(len(self.selected_topology) - 1):
            curr_node = self.selected_topology[i].lower()
            next_node = self.selected_topology[i + 1].lower()
            workflow.add_conditional_edges(
                curr_node,
                self.should_continue,
                {"continue": next_node, "halt": END},
            )
        workflow.add_edge(self.selected_topology[-1].lower(), END)

        return workflow.compile()

    def _get_execution_order(self, agent_name: str) -> int:
        """Return 1-indexed execution order of the agent within the selected topology."""
        return self.selected_topology.index(agent_name) + 1

    def _researcher_node(self, state: DynamicPipelineState) -> Dict[str, Any]:
        """Researcher: Extracts facts, assumptions, and gaps from prompt."""
        if state.get("execution_status") == "FAILED" or state.get("status") == "FAILED":
            return {}

        agent_name = "Researcher"
        exec_order = self._get_execution_order(agent_name)
        run_id = state.get("run_id") or ""

        self._emit(ExecutionEvent(
            event_type="agent_start",
            run_id=run_id,
            timestamp=datetime.now(timezone.utc).isoformat(),
            agent_name=agent_name,
            execution_order=exec_order,
        ))

        try:
            prompt = ContextBuilder.build_researcher_prompt(state)
        except Exception as exc:
            cat = classify_failure(exc=exc)
            trace = AgentNodeTrace(
                agent_name=agent_name,
                execution_order=exec_order,
                latency_ms=0,
                status="FAILED",
                failure_category=cat.value,
                error_message=str(exc),
            )
            node_dump = trace.model_dump()
            self._emit(ExecutionEvent(
                event_type="agent_failure",
                run_id=run_id,
                timestamp=datetime.now(timezone.utc).isoformat(),
                agent_name=agent_name,
                execution_order=exec_order,
                status="FAILED",
                error_message=str(exc),
                latency_ms=0,
            ))
            return {
                "status": "FAILED",
                "execution_status": "FAILED",
                "current_agent": agent_name,
                "error_message": f"Researcher context failure: {exc}",
                "error_details": f"Researcher context failure: {exc}",
                "node_traces": list(state.get("node_traces") or []) + [node_dump],
                "execution_trace": list(state.get("execution_trace") or []) + [node_dump],
            }

        parsed_data, trace = execute_agent_with_retry(
            agent_name=agent_name,
            exec_order=exec_order,
            client=self.client,
            prompt=prompt,
            system_prompt=RESEARCHER_SYSTEM_PROMPT,
            schema_cls=ResearcherOutput,
            policy=self.retry_policy,
        )
        node_dump = trace.model_dump()

        if trace.status in ("COMPLETED", "MALFORMED_OUTPUT"):
            completed = list(state.get("completed_agents") or []) + [agent_name]
            agent_outputs = dict(state.get("agent_outputs") or {})
            agent_outputs[agent_name] = parsed_data
            self._emit(ExecutionEvent(
                event_type="agent_complete",
                run_id=run_id,
                timestamp=datetime.now(timezone.utc).isoformat(),
                agent_name=agent_name,
                execution_order=exec_order,
                status="COMPLETED",
                latency_ms=trace.latency_ms,
                prompt_tokens=trace.prompt_tokens,
                completion_tokens=trace.completion_tokens,
                attempts=trace.attempts_count,
            ))
            return {
                "current_agent": agent_name,
                "completed_agents": completed,
                "agent_outputs": agent_outputs,
                "researcher_output": parsed_data,
                "node_traces": list(state.get("node_traces") or []) + [node_dump],
                "execution_trace": list(state.get("execution_trace") or []) + [node_dump],
            }
        else:
            self._emit(ExecutionEvent(
                event_type="agent_failure",
                run_id=run_id,
                timestamp=datetime.now(timezone.utc).isoformat(),
                agent_name=agent_name,
                execution_order=exec_order,
                status="FAILED",
                latency_ms=trace.latency_ms,
                prompt_tokens=trace.prompt_tokens,
                completion_tokens=trace.completion_tokens,
                attempts=trace.attempts_count,
                error_message=trace.error_message,
            ))
            return {
                "status": "FAILED",
                "execution_status": "FAILED",
                "current_agent": agent_name,
                "error_message": f"Researcher node failure: {trace.error_message}",
                "error_details": f"Researcher node failure: {trace.error_message}",
                "node_traces": list(state.get("node_traces") or []) + [node_dump],
                "execution_trace": list(state.get("execution_trace") or []) + [node_dump],
            }

    def _analyst_node(self, state: DynamicPipelineState) -> Dict[str, Any]:
        """Analyst: Evaluates findings, implications, and trade-offs."""
        if state.get("execution_status") == "FAILED" or state.get("status") == "FAILED":
            return {}

        agent_name = "Analyst"
        exec_order = self._get_execution_order(agent_name)
        run_id = state.get("run_id") or ""

        handoff_traces = list(state.get("handoff_traces") or [])
        if "Researcher" in self.selected_topology:
            r_handoff, r_trace = ContextBuilder.create_handoff(
                source_agent="Researcher",
                destination_agent=agent_name,
                state=state,
                selected_topology=self.selected_topology,
                handoff_order=len(handoff_traces) + 1,
            )
            handoff_traces.append(r_trace.model_dump())
            self._emit(ExecutionEvent(
                event_type="handoff",
                run_id=run_id,
                timestamp=datetime.now(timezone.utc).isoformat(),
                handoff_from="Researcher",
                handoff_to=agent_name,
                handoff_status=r_trace.status,
            ))
        else:
            r_handoff, r_trace = None, None

        self._emit(ExecutionEvent(
            event_type="agent_start",
            run_id=run_id,
            timestamp=datetime.now(timezone.utc).isoformat(),
            agent_name=agent_name,
            execution_order=exec_order,
        ))

        try:
            prompt = ContextBuilder.build_analyst_prompt(state, r_handoff, r_trace)
        except Exception as exc:
            cat = classify_failure(exc=exc)
            trace = AgentNodeTrace(
                agent_name=agent_name,
                execution_order=exec_order,
                latency_ms=0,
                status="FAILED",
                failure_category=cat.value,
                error_message=str(exc),
            )
            node_dump = trace.model_dump()
            self._emit(ExecutionEvent(
                event_type="agent_failure",
                run_id=run_id,
                timestamp=datetime.now(timezone.utc).isoformat(),
                agent_name=agent_name,
                execution_order=exec_order,
                status="FAILED",
                error_message=str(exc),
                latency_ms=0,
            ))
            return {
                "status": "FAILED",
                "execution_status": "FAILED",
                "current_agent": agent_name,
                "error_message": f"Analyst context failure: {exc}",
                "error_details": f"Analyst context failure: {exc}",
                "node_traces": list(state.get("node_traces") or []) + [node_dump],
                "execution_trace": list(state.get("execution_trace") or []) + [node_dump],
                "handoff_traces": handoff_traces,
            }

        parsed_data, trace = execute_agent_with_retry(
            agent_name=agent_name,
            exec_order=exec_order,
            client=self.client,
            prompt=prompt,
            system_prompt=ANALYST_SYSTEM_PROMPT,
            schema_cls=AnalystOutput,
            policy=self.retry_policy,
        )
        node_dump = trace.model_dump()

        if trace.status in ("COMPLETED", "MALFORMED_OUTPUT"):
            completed = list(state.get("completed_agents") or []) + [agent_name]
            agent_outputs = dict(state.get("agent_outputs") or {})
            agent_outputs[agent_name] = parsed_data
            self._emit(ExecutionEvent(
                event_type="agent_complete",
                run_id=run_id,
                timestamp=datetime.now(timezone.utc).isoformat(),
                agent_name=agent_name,
                execution_order=exec_order,
                status="COMPLETED",
                latency_ms=trace.latency_ms,
                prompt_tokens=trace.prompt_tokens,
                completion_tokens=trace.completion_tokens,
                attempts=trace.attempts_count,
            ))
            return {
                "current_agent": agent_name,
                "completed_agents": completed,
                "agent_outputs": agent_outputs,
                "analyst_output": parsed_data,
                "node_traces": list(state.get("node_traces") or []) + [node_dump],
                "execution_trace": list(state.get("execution_trace") or []) + [node_dump],
                "handoff_traces": handoff_traces,
            }
        else:
            self._emit(ExecutionEvent(
                event_type="agent_failure",
                run_id=run_id,
                timestamp=datetime.now(timezone.utc).isoformat(),
                agent_name=agent_name,
                execution_order=exec_order,
                status="FAILED",
                latency_ms=trace.latency_ms,
                prompt_tokens=trace.prompt_tokens,
                completion_tokens=trace.completion_tokens,
                attempts=trace.attempts_count,
                error_message=trace.error_message,
            ))
            return {
                "status": "FAILED",
                "execution_status": "FAILED",
                "current_agent": agent_name,
                "error_message": f"Analyst node failure: {trace.error_message}",
                "error_details": f"Analyst node failure: {trace.error_message}",
                "node_traces": list(state.get("node_traces") or []) + [node_dump],
                "execution_trace": list(state.get("execution_trace") or []) + [node_dump],
                "handoff_traces": handoff_traces,
            }

    def _writer_node(self, state: DynamicPipelineState) -> Dict[str, Any]:
        """Writer: Produces complete deliverable following research and analysis."""
        if state.get("execution_status") == "FAILED" or state.get("status") == "FAILED":
            return {}

        agent_name = "Writer"
        exec_order = self._get_execution_order(agent_name)
        run_id = state.get("run_id") or ""

        handoff_traces = list(state.get("handoff_traces") or [])
        if "Researcher" in self.selected_topology:
            r_handoff, r_trace = ContextBuilder.create_handoff(
                source_agent="Researcher",
                destination_agent=agent_name,
                state=state,
                selected_topology=self.selected_topology,
                handoff_order=len(handoff_traces) + 1,
            )
            handoff_traces.append(r_trace.model_dump())
            self._emit(ExecutionEvent(
                event_type="handoff",
                run_id=run_id,
                timestamp=datetime.now(timezone.utc).isoformat(),
                handoff_from="Researcher",
                handoff_to=agent_name,
                handoff_status=r_trace.status,
            ))
        else:
            r_handoff, r_trace = None, None

        if "Analyst" in self.selected_topology:
            a_handoff, a_trace = ContextBuilder.create_handoff(
                source_agent="Analyst",
                destination_agent=agent_name,
                state=state,
                selected_topology=self.selected_topology,
                handoff_order=len(handoff_traces) + 1,
            )
            handoff_traces.append(a_trace.model_dump())
            self._emit(ExecutionEvent(
                event_type="handoff",
                run_id=run_id,
                timestamp=datetime.now(timezone.utc).isoformat(),
                handoff_from="Analyst",
                handoff_to=agent_name,
                handoff_status=a_trace.status,
            ))
        else:
            a_handoff, a_trace = None, None

        self._emit(ExecutionEvent(
            event_type="agent_start",
            run_id=run_id,
            timestamp=datetime.now(timezone.utc).isoformat(),
            agent_name=agent_name,
            execution_order=exec_order,
        ))

        try:
            prompt = ContextBuilder.build_writer_prompt(state, r_handoff, a_handoff, r_trace, a_trace)
        except Exception as exc:
            cat = classify_failure(exc=exc)
            trace = AgentNodeTrace(
                agent_name=agent_name,
                execution_order=exec_order,
                latency_ms=0,
                status="FAILED",
                failure_category=cat.value,
                error_message=str(exc),
            )
            node_dump = trace.model_dump()
            self._emit(ExecutionEvent(
                event_type="agent_failure",
                run_id=run_id,
                timestamp=datetime.now(timezone.utc).isoformat(),
                agent_name=agent_name,
                execution_order=exec_order,
                status="FAILED",
                error_message=str(exc),
                latency_ms=0,
            ))
            return {
                "status": "FAILED",
                "execution_status": "FAILED",
                "current_agent": agent_name,
                "error_message": f"Writer context failure: {exc}",
                "error_details": f"Writer context failure: {exc}",
                "node_traces": list(state.get("node_traces") or []) + [node_dump],
                "execution_trace": list(state.get("execution_trace") or []) + [node_dump],
                "handoff_traces": handoff_traces,
            }

        parsed_data, trace = execute_agent_with_retry(
            agent_name=agent_name,
            exec_order=exec_order,
            client=self.client,
            prompt=prompt,
            system_prompt=WRITER_SYSTEM_PROMPT,
            schema_cls=WriterOutput,
            policy=self.retry_policy,
        )
        node_dump = trace.model_dump()

        if trace.status == "COMPLETED":
            completed = list(state.get("completed_agents") or []) + [agent_name]
            agent_outputs = dict(state.get("agent_outputs") or {})
            agent_outputs[agent_name] = parsed_data
            content = parsed_data.get("content") or ""
            self._emit(ExecutionEvent(
                event_type="agent_complete",
                run_id=run_id,
                timestamp=datetime.now(timezone.utc).isoformat(),
                agent_name=agent_name,
                execution_order=exec_order,
                status="COMPLETED",
                latency_ms=trace.latency_ms,
                prompt_tokens=trace.prompt_tokens,
                completion_tokens=trace.completion_tokens,
                attempts=trace.attempts_count,
            ))
            return {
                "current_agent": agent_name,
                "completed_agents": completed,
                "agent_outputs": agent_outputs,
                "writer_output": parsed_data,
                "final_output": content,
                "node_traces": list(state.get("node_traces") or []) + [node_dump],
                "execution_trace": list(state.get("execution_trace") or []) + [node_dump],
                "handoff_traces": handoff_traces,
            }
        elif trace.status == "MALFORMED_OUTPUT":
            completed = list(state.get("completed_agents") or []) + [agent_name]
            agent_outputs = dict(state.get("agent_outputs") or {})
            agent_outputs[agent_name] = parsed_data
            self._emit(ExecutionEvent(
                event_type="agent_failure",
                run_id=run_id,
                timestamp=datetime.now(timezone.utc).isoformat(),
                agent_name=agent_name,
                execution_order=exec_order,
                status="FAILED",
                latency_ms=trace.latency_ms,
                prompt_tokens=trace.prompt_tokens,
                completion_tokens=trace.completion_tokens,
                attempts=trace.attempts_count,
                error_message=trace.error_message,
            ))
            return {
                "status": "FAILED",
                "execution_status": "FAILED",
                "current_agent": agent_name,
                "completed_agents": completed,
                "agent_outputs": agent_outputs,
                "writer_output": parsed_data,
                "final_output": None,
                "error_message": f"Writer deliverable malformed: {trace.error_message}",
                "error_details": f"Writer deliverable malformed: {trace.error_message}",
                "node_traces": list(state.get("node_traces") or []) + [node_dump],
                "execution_trace": list(state.get("execution_trace") or []) + [node_dump],
                "handoff_traces": handoff_traces,
            }
        else:
            self._emit(ExecutionEvent(
                event_type="agent_failure",
                run_id=run_id,
                timestamp=datetime.now(timezone.utc).isoformat(),
                agent_name=agent_name,
                execution_order=exec_order,
                status="FAILED",
                latency_ms=trace.latency_ms,
                prompt_tokens=trace.prompt_tokens,
                completion_tokens=trace.completion_tokens,
                attempts=trace.attempts_count,
                error_message=trace.error_message,
            ))
            return {
                "status": "FAILED",
                "execution_status": "FAILED",
                "current_agent": agent_name,
                "final_output": None,
                "error_message": f"Writer node failure: {trace.error_message}",
                "error_details": f"Writer node failure: {trace.error_message}",
                "node_traces": list(state.get("node_traces") or []) + [node_dump],
                "execution_trace": list(state.get("execution_trace") or []) + [node_dump],
                "handoff_traces": handoff_traces,
            }

    def _reviewer_node(self, state: DynamicPipelineState) -> Dict[str, Any]:
        """Reviewer: Objectively evaluates deliverable against prompt and constraints."""
        if state.get("execution_status") == "FAILED" or state.get("status") == "FAILED":
            return {}

        agent_name = "Reviewer"
        exec_order = self._get_execution_order(agent_name)
        run_id = state.get("run_id") or ""

        handoff_traces = list(state.get("handoff_traces") or [])
        w_handoff, w_trace = ContextBuilder.create_handoff(
            source_agent="Writer",
            destination_agent=agent_name,
            state=state,
            selected_topology=self.selected_topology,
            handoff_order=len(handoff_traces) + 1,
        )
        handoff_traces.append(w_trace.model_dump())
        self._emit(ExecutionEvent(
            event_type="handoff",
            run_id=run_id,
            timestamp=datetime.now(timezone.utc).isoformat(),
            handoff_from="Writer",
            handoff_to=agent_name,
            handoff_status=w_trace.status,
        ))

        self._emit(ExecutionEvent(
            event_type="agent_start",
            run_id=run_id,
            timestamp=datetime.now(timezone.utc).isoformat(),
            agent_name=agent_name,
            execution_order=exec_order,
        ))

        if w_trace.status != "ACCEPTED" or not w_handoff or not w_handoff.is_valid:
            trace = AgentNodeTrace(
                agent_name=agent_name,
                execution_order=exec_order,
                latency_ms=0,
                status="FAILED",
                error_message=f"Writer deliverable rejected: {w_trace.exclusion_reason}",
            )
            node_dump = trace.model_dump()
            self._emit(ExecutionEvent(
                event_type="agent_failure",
                run_id=run_id,
                timestamp=datetime.now(timezone.utc).isoformat(),
                agent_name=agent_name,
                execution_order=exec_order,
                status="FAILED",
                error_message=f"Writer deliverable rejected: {w_trace.exclusion_reason}",
                latency_ms=0,
            ))
            return {
                "status": "FAILED",
                "execution_status": "FAILED",
                "current_agent": agent_name,
                "error_message": f"Reviewer execution blocked: {w_trace.exclusion_reason}",
                "error_details": f"Reviewer execution blocked: {w_trace.exclusion_reason}",
                "node_traces": list(state.get("node_traces") or []) + [node_dump],
                "execution_trace": list(state.get("execution_trace") or []) + [node_dump],
                "handoff_traces": handoff_traces,
            }

        try:
            prompt = ContextBuilder.build_reviewer_prompt(state, w_handoff, w_trace)
        except CommunicationError as c_err:
            trace = AgentNodeTrace(
                agent_name=agent_name,
                execution_order=exec_order,
                latency_ms=0,
                status="FAILED",
                failure_category=FailureCategory.COMMUNICATION_FAILURE.value,
                error_message=str(c_err),
            )
            node_dump = trace.model_dump()
            self._emit(ExecutionEvent(
                event_type="agent_failure",
                run_id=run_id,
                timestamp=datetime.now(timezone.utc).isoformat(),
                agent_name=agent_name,
                execution_order=exec_order,
                status="FAILED",
                error_message=str(c_err),
                latency_ms=0,
            ))
            return {
                "status": "FAILED",
                "execution_status": "FAILED",
                "current_agent": agent_name,
                "error_message": str(c_err),
                "error_details": str(c_err),
                "node_traces": list(state.get("node_traces") or []) + [node_dump],
                "execution_trace": list(state.get("execution_trace") or []) + [node_dump],
                "handoff_traces": handoff_traces,
            }
        except Exception as exc:
            cat = classify_failure(exc=exc)
            trace = AgentNodeTrace(
                agent_name=agent_name,
                execution_order=exec_order,
                latency_ms=0,
                status="FAILED",
                failure_category=cat.value,
                error_message=str(exc),
            )
            node_dump = trace.model_dump()
            self._emit(ExecutionEvent(
                event_type="agent_failure",
                run_id=run_id,
                timestamp=datetime.now(timezone.utc).isoformat(),
                agent_name=agent_name,
                execution_order=exec_order,
                status="FAILED",
                error_message=str(exc),
                latency_ms=0,
            ))
            return {
                "status": "FAILED",
                "execution_status": "FAILED",
                "current_agent": agent_name,
                "error_message": str(exc),
                "error_details": str(exc),
                "node_traces": list(state.get("node_traces") or []) + [node_dump],
                "execution_trace": list(state.get("execution_trace") or []) + [node_dump],
                "handoff_traces": handoff_traces,
            }

        parsed_data, trace = execute_agent_with_retry(
            agent_name=agent_name,
            exec_order=exec_order,
            client=self.client,
            prompt=prompt,
            system_prompt=REVIEWER_SYSTEM_PROMPT,
            schema_cls=ReviewerOutput,
            policy=self.retry_policy,
        )
        node_dump = trace.model_dump()

        if trace.status == "COMPLETED":
            completed = list(state.get("completed_agents") or []) + [agent_name]
            agent_outputs = dict(state.get("agent_outputs") or {})
            agent_outputs[agent_name] = parsed_data
            self._emit(ExecutionEvent(
                event_type="agent_complete",
                run_id=run_id,
                timestamp=datetime.now(timezone.utc).isoformat(),
                agent_name=agent_name,
                execution_order=exec_order,
                status="COMPLETED",
                latency_ms=trace.latency_ms,
                prompt_tokens=trace.prompt_tokens,
                completion_tokens=trace.completion_tokens,
                attempts=trace.attempts_count,
            ))
            return {
                "current_agent": agent_name,
                "completed_agents": completed,
                "agent_outputs": agent_outputs,
                "reviewer_output": parsed_data,
                "node_traces": list(state.get("node_traces") or []) + [node_dump],
                "execution_trace": list(state.get("execution_trace") or []) + [node_dump],
                "handoff_traces": handoff_traces,
            }
        elif trace.status == "MALFORMED_OUTPUT":
            parsed_data["passed"] = False
            completed = list(state.get("completed_agents") or []) + [agent_name]
            agent_outputs = dict(state.get("agent_outputs") or {})
            agent_outputs[agent_name] = parsed_data
            self._emit(ExecutionEvent(
                event_type="agent_failure",
                run_id=run_id,
                timestamp=datetime.now(timezone.utc).isoformat(),
                agent_name=agent_name,
                execution_order=exec_order,
                status="FAILED",
                latency_ms=trace.latency_ms,
                prompt_tokens=trace.prompt_tokens,
                completion_tokens=trace.completion_tokens,
                attempts=trace.attempts_count,
                error_message=f"Reviewer output malformed: {trace.error_message}",
            ))
            return {
                "status": "FAILED",
                "execution_status": "FAILED",
                "current_agent": agent_name,
                "completed_agents": completed,
                "agent_outputs": agent_outputs,
                "reviewer_output": parsed_data,
                "error_message": f"Reviewer output malformed: {trace.error_message}",
                "error_details": f"Reviewer output malformed: {trace.error_message}",
                "node_traces": list(state.get("node_traces") or []) + [node_dump],
                "execution_trace": list(state.get("execution_trace") or []) + [node_dump],
                "handoff_traces": handoff_traces,
            }
        else:
            self._emit(ExecutionEvent(
                event_type="agent_failure",
                run_id=run_id,
                timestamp=datetime.now(timezone.utc).isoformat(),
                agent_name=agent_name,
                execution_order=exec_order,
                status="FAILED",
                latency_ms=trace.latency_ms,
                prompt_tokens=trace.prompt_tokens,
                completion_tokens=trace.completion_tokens,
                attempts=trace.attempts_count,
                error_message=trace.error_message,
            ))
            return {
                "status": "FAILED",
                "execution_status": "FAILED",
                "current_agent": agent_name,
                "error_message": f"Reviewer node failure: {trace.error_message}",
                "error_details": f"Reviewer node failure: {trace.error_message}",
                "node_traces": list(state.get("node_traces") or []) + [node_dump],
                "execution_trace": list(state.get("execution_trace") or []) + [node_dump],
                "handoff_traces": handoff_traces,
            }

    def run(
        self,
        task_prompt: str,
        task_category: str = "GENERAL",
        complexity_level: int = 1,
        deterministic_constraints: Optional[Dict[str, Any]] = None,
        task_id: Optional[str] = None,
        run_id: Optional[str] = None,
        condition_id: Optional[str] = None,
        persisted_execution: bool = False,
        retry_policy: Optional[RetryPolicy] = None,
        progress_callback: Optional[Callable[[ExecutionEvent], None]] = None,
        **kwargs: Any,
    ) -> DynamicPipelineState:
        """Execute the dynamic sequential workflow from START to END."""
        if retry_policy is not None:
            self.retry_policy = retry_policy
        if progress_callback is not None:
            self.progress_callback = progress_callback

        wall_start = datetime.now(timezone.utc).isoformat()
        initial_state: DynamicPipelineState = {
            "task_id": task_id,
            "run_id": run_id,
            "condition_id": condition_id,
            "selected_topology": list(self.selected_topology),
            "current_agent": None,
            "completed_agents": [],
            "agent_outputs": {},
            "execution_trace": [],
            "execution_status": "RUNNING",
            "status": "RUNNING",
            "started_at": wall_start,
            "completed_at": None,
            "error_details": None,
            "error_message": None,
            "task_prompt": task_prompt,
            "task_category": task_category,
            "complexity_level": complexity_level,
            "deterministic_constraints": deterministic_constraints or {},
            "researcher_output": None,
            "analyst_output": None,
            "writer_output": None,
            "reviewer_output": None,
            "final_output": None,
            "node_traces": [],
            "handoff_traces": [],
        }

        # Runtime validation of initial shared execution state
        validate_dynamic_pipeline_state(initial_state, persisted=persisted_execution)

        self._emit(ExecutionEvent(
            event_type="execution_start",
            run_id=run_id or "",
            timestamp=wall_start,
            selected_topology=list(self.selected_topology),
        ))

        result: DynamicPipelineState = self.graph.invoke(initial_state)
        wall_end = datetime.now(timezone.utc).isoformat()
        result["completed_at"] = wall_end

        # Enforce state immutability of identity and topology
        if result.get("task_id") != task_id:
            raise RuntimeStateValidationError(
                f"State mutation detected: task_id was altered during execution from '{task_id}' to '{result.get('task_id')}'."
            )
        if result.get("run_id") != run_id:
            raise RuntimeStateValidationError(
                f"State mutation detected: run_id was altered during execution from '{run_id}' to '{result.get('run_id')}'."
            )
        if result.get("condition_id") != condition_id:
            raise RuntimeStateValidationError(
                f"State mutation detected: condition_id was altered during execution from '{condition_id}' to '{result.get('condition_id')}'."
            )
        if result.get("selected_topology") != list(self.selected_topology):
            raise RuntimeStateValidationError(
                f"State mutation detected: selected_topology was altered during execution from {self.selected_topology} to {result.get('selected_topology')}."
            )

        # Validate that agent_outputs only contains outputs for agents that actually completed
        completed_set = set(result.get("completed_agents") or [])
        output_agents = set((result.get("agent_outputs") or {}).keys())
        if not output_agents.issubset(completed_set):
            unexecuted = output_agents - completed_set
            raise RuntimeStateValidationError(
                f"State inconsistency: agent_outputs contains outputs for unexecuted agents: {unexecuted}."
            )

        # Enforce terminal execution status agreement with recorded traces
        traces = result.get("execution_trace") or []
        if any(t.get("status") == "FAILED" for t in traces):
            result["execution_status"] = "FAILED"
            result["status"] = "FAILED"

        # Verify that final_output is present ONLY when a valid Writer output exists
        w_out = result.get("writer_output") or {}
        if result.get("final_output"):
            if "Writer" not in completed_set or not w_out.get("is_valid", False):
                result["final_output"] = None
                result["execution_status"] = "FAILED"
                result["status"] = "FAILED"
                result["error_message"] = "Invalid deliverable: final_output present without valid Writer execution."

        # Validate complete execution of all planned topology agents
        if result.get("execution_status") != "FAILED" and result.get("status") != "FAILED":
            planned_set = set(self.selected_topology)
            if completed_set == planned_set and len(result.get("completed_agents") or []) == len(self.selected_topology):
                if result.get("final_output") and str(result.get("final_output")).strip():
                    result["execution_status"] = "COMPLETED"
                    result["status"] = "COMPLETED"
                else:
                    result["execution_status"] = "FAILED"
                    result["status"] = "FAILED"
                    err_msg = "Execution ended without valid non-empty final_output."
                    result["error_message"] = err_msg
                    result["error_details"] = err_msg
            else:
                result["execution_status"] = "INCOMPLETE"
                result["status"] = "FAILED"
                err_msg = (
                    f"Incomplete execution: planned topology {self.selected_topology} but only "
                    f"{result.get('completed_agents')} completed."
                )
                result["error_message"] = err_msg
                result["error_details"] = err_msg

        # Runtime validation of terminal shared execution state
        validate_dynamic_pipeline_state(result, persisted=persisted_execution)

        # Emit terminal execution event
        if result.get("status") == "COMPLETED" or result.get("execution_status") == "COMPLETED":
            final_out = result.get("final_output")
            self._emit(ExecutionEvent(
                event_type="execution_complete",
                run_id=run_id or "",
                timestamp=wall_end,
                status="COMPLETED",
                final_output=final_out,
                final_answer=final_out,
            ))
        else:
            self._emit(ExecutionEvent(
                event_type="execution_error",
                run_id=run_id or "",
                timestamp=wall_end,
                status="FAILED",
                error_message=result.get("error_message") or "Pipeline execution failed.",
            ))

        return result

