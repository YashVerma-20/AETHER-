"""AETHER LangGraph Orchestration Pipeline (Group A Baseline).

Implements the fixed sequential 4-agent workflow:
START -> Researcher -> Analyst -> Writer -> Reviewer -> END

Features:
- Typed state transitions via PipelineState.
- Each agent receives only its required context.
- Robust parsing and fallback on malformed structured JSON.
- Comprehensive node latency and token telemetry recording.
- Bounded linear execution with zero infinite loops.
"""

import json
import logging
import time
from typing import Any, Callable, Dict, Optional

from langgraph.graph import StateGraph, START, END

from backend.agents.ollama_client import OllamaClient
from backend.agents.prompts import (
    RESEARCHER_SYSTEM_PROMPT,
    ANALYST_SYSTEM_PROMPT,
    WRITER_SYSTEM_PROMPT,
    REVIEWER_SYSTEM_PROMPT,
)
from backend.agents.schemas import (
    PipelineState,
    ResearcherOutput,
    AnalystOutput,
    WriterOutput,
    ReviewerOutput,
    AgentNodeTrace,
)

logger = logging.getLogger(__name__)


def safe_json_parse(text: str, schema_cls: Any) -> tuple[Dict[str, Any], Optional[str]]:
    """Safely parse JSON response into Pydantic schema, handling Markdown blocks or malformed syntax.

    Returns:
        tuple[Dict[str, Any], Optional[str]]:
            - Valid output: dict containing schema fields, is_valid=True, parse_error=None, raw_fallback=None; error=None.
            - Malformed output: dict containing default schema fields, is_valid=False, parse_error=err_msg, raw_fallback=clean_text; error=err_msg.
    """
    clean_text = text.strip() if text else ""
    if clean_text.startswith("```json"):
        clean_text = clean_text[7:]
    elif clean_text.startswith("```"):
        clean_text = clean_text[3:]
    if clean_text.endswith("```"):
        clean_text = clean_text[:-3]
    clean_text = clean_text.strip()

    if not clean_text:
        err_msg = "Empty agent response text"
        logger.warning("Empty output for %s", schema_cls.__name__)
        fallback = schema_cls(is_valid=False, parse_error=err_msg, raw_fallback="")
        dumped = fallback.model_dump()
        dumped["is_valid"] = False
        dumped["parse_error"] = err_msg
        dumped["raw_fallback"] = ""
        return dumped, err_msg

    try:
        data = json.loads(clean_text)
        if not isinstance(data, dict):
            raise ValueError(f"Expected JSON object (dict), received {type(data).__name__}")
        validated = schema_cls.model_validate(data)
        dumped = validated.model_dump()
        dumped["is_valid"] = True
        dumped["parse_error"] = None
        dumped["raw_fallback"] = None
        return dumped, None
    except Exception as exc:
        err_msg = str(exc)
        logger.warning("Failed to parse output as %s: %s (Raw: %s)", schema_cls.__name__, err_msg, clean_text[:150])
        fallback = schema_cls(is_valid=False, parse_error=err_msg, raw_fallback=clean_text)
        dumped = fallback.model_dump()
        dumped["is_valid"] = False
        dumped["parse_error"] = err_msg
        dumped["raw_fallback"] = clean_text
        return dumped, err_msg


class BaselineWorkflow:
    """Manages construction and invocation of Group A fixed sequential pipeline."""

    def __init__(self, ollama_client: Optional[OllamaClient] = None):
        self.client = ollama_client or OllamaClient()
        self.graph = self._build_graph()

    def _build_graph(self):
        workflow = StateGraph(PipelineState)

        workflow.add_node("researcher", self.researcher_node)
        workflow.add_node("analyst", self.analyst_node)
        workflow.add_node("writer", self.writer_node)
        workflow.add_node("reviewer", self.reviewer_node)

        # Enforce strict sequential execution order: Researcher -> Analyst -> Writer -> Reviewer
        workflow.add_edge(START, "researcher")
        workflow.add_edge("researcher", "analyst")
        workflow.add_edge("analyst", "writer")
        workflow.add_edge("writer", "reviewer")
        workflow.add_edge("reviewer", END)

        return workflow.compile()

    def researcher_node(self, state: PipelineState) -> Dict[str, Any]:
        """Researcher: Extracts facts, assumptions, and gaps from prompt."""
        if state.get("status") == "FAILED":
            return {}

        prompt = f"""Task Category: {state.get('task_category', 'GENERAL')}
Complexity Level: {state.get('complexity_level', 1)}
Deterministic Constraints: {json.dumps(state.get('deterministic_constraints', {}))}

User Prompt:
{state['task_prompt']}
"""
        t0 = time.perf_counter()
        try:
            res = self.client.generate(prompt=prompt, system_prompt=RESEARCHER_SYSTEM_PROMPT)
            parsed_data, parse_err = safe_json_parse(res["response_text"], ResearcherOutput)
            latency = res["inference_latency_ms"]
            status = "COMPLETED" if not parse_err else "MALFORMED_OUTPUT"
            trace = AgentNodeTrace(
                agent_name="Researcher",
                execution_order=1,
                prompt_tokens=res["prompt_tokens"],
                completion_tokens=res["completion_tokens"],
                latency_ms=latency,
                status=status,
                error_message=parse_err,
                structured_output=parsed_data,
            )
            return {
                "researcher_output": parsed_data,
                "node_traces": state["node_traces"] + [trace.model_dump()],
            }
        except Exception as exc:
            logger.error("Researcher node execution failed: %s", exc)
            trace = AgentNodeTrace(
                agent_name="Researcher",
                execution_order=1,
                latency_ms=int((time.perf_counter() - t0) * 1000),
                status="FAILED",
                error_message=str(exc),
            )
            return {
                "status": "FAILED",
                "error_message": f"Researcher node failure: {exc}",
                "node_traces": state["node_traces"] + [trace.model_dump()],
            }

    def analyst_node(self, state: PipelineState) -> Dict[str, Any]:
        """Analyst: Evaluates findings, implications, and trade-offs."""
        if state.get("status") == "FAILED":
            return {}

        r_out = state.get("researcher_output") or {}
        prompt = f"""Task Category: {state.get('task_category', 'GENERAL')}
Original Task Prompt:
{state['task_prompt']}

Researcher Facts & Findings:
{json.dumps(r_out, indent=2)}
"""
        t0 = time.perf_counter()
        try:
            res = self.client.generate(prompt=prompt, system_prompt=ANALYST_SYSTEM_PROMPT)
            parsed_data, parse_err = safe_json_parse(res["response_text"], AnalystOutput)
            latency = res["inference_latency_ms"]
            status = "COMPLETED" if not parse_err else "MALFORMED_OUTPUT"
            trace = AgentNodeTrace(
                agent_name="Analyst",
                execution_order=2,
                prompt_tokens=res["prompt_tokens"],
                completion_tokens=res["completion_tokens"],
                latency_ms=latency,
                status=status,
                error_message=parse_err,
                structured_output=parsed_data,
            )
            return {
                "analyst_output": parsed_data,
                "node_traces": state["node_traces"] + [trace.model_dump()],
            }
        except Exception as exc:
            logger.error("Analyst node execution failed: %s", exc)
            trace = AgentNodeTrace(
                agent_name="Analyst",
                execution_order=2,
                latency_ms=int((time.perf_counter() - t0) * 1000),
                status="FAILED",
                error_message=str(exc),
            )
            return {
                "status": "FAILED",
                "error_message": f"Analyst node failure: {exc}",
                "node_traces": state["node_traces"] + [trace.model_dump()],
            }

    def writer_node(self, state: PipelineState) -> Dict[str, Any]:
        """Writer: Produces complete deliverable following research and analysis."""
        if state.get("status") == "FAILED":
            return {}

        r_out = state.get("researcher_output") or {}
        a_out = state.get("analyst_output") or {}
        prompt = f"""Original User Task:
{state['task_prompt']}

Deterministic Constraints to follow:
{json.dumps(state.get('deterministic_constraints', {}), indent=2)}

Researcher Verified Facts:
{json.dumps(r_out.get('facts', []), indent=2)}

Analyst Recommendations & Trade-offs:
{json.dumps(a_out, indent=2)}
"""
        t0 = time.perf_counter()
        try:
            res = self.client.generate(prompt=prompt, system_prompt=WRITER_SYSTEM_PROMPT)
            parsed_data, parse_err = safe_json_parse(res["response_text"], WriterOutput)
            latency = res["inference_latency_ms"]
            status = "COMPLETED" if not parse_err else "MALFORMED_OUTPUT"
            content = parsed_data.get("content") or parsed_data.get("raw_fallback") or ""
            trace = AgentNodeTrace(
                agent_name="Writer",
                execution_order=3,
                prompt_tokens=res["prompt_tokens"],
                completion_tokens=res["completion_tokens"],
                latency_ms=latency,
                status=status,
                error_message=parse_err,
                structured_output=parsed_data,
            )
            return {
                "writer_output": parsed_data,
                "final_output": content,
                "node_traces": state["node_traces"] + [trace.model_dump()],
            }
        except Exception as exc:
            logger.error("Writer node execution failed: %s", exc)
            trace = AgentNodeTrace(
                agent_name="Writer",
                execution_order=3,
                latency_ms=int((time.perf_counter() - t0) * 1000),
                status="FAILED",
                error_message=str(exc),
            )
            return {
                "status": "FAILED",
                "error_message": f"Writer node failure: {exc}",
                "node_traces": state["node_traces"] + [trace.model_dump()],
            }

    def reviewer_node(self, state: PipelineState) -> Dict[str, Any]:
        """Reviewer: Objectively evaluates deliverable against prompt and constraints."""
        if state.get("status") == "FAILED":
            return {}

        w_out = state.get("writer_output") or {}
        prompt = f"""Original User Task:
{state['task_prompt']}

Required Constraints:
{json.dumps(state.get('deterministic_constraints', {}), indent=2)}

Writer Generated Deliverable:
{json.dumps(w_out, indent=2)}
"""
        t0 = time.perf_counter()
        try:
            res = self.client.generate(prompt=prompt, system_prompt=REVIEWER_SYSTEM_PROMPT)
            parsed_data, parse_err = safe_json_parse(res["response_text"], ReviewerOutput)
            latency = res["inference_latency_ms"]
            status = "COMPLETED" if not parse_err else "MALFORMED_OUTPUT"
            trace = AgentNodeTrace(
                agent_name="Reviewer",
                execution_order=4,
                prompt_tokens=res["prompt_tokens"],
                completion_tokens=res["completion_tokens"],
                latency_ms=latency,
                status=status,
                error_message=parse_err,
                structured_output=parsed_data,
            )
            return {
                "reviewer_output": parsed_data,
                "status": "COMPLETED",
                "node_traces": state["node_traces"] + [trace.model_dump()],
            }
        except Exception as exc:
            logger.error("Reviewer node execution failed: %s", exc)
            trace = AgentNodeTrace(
                agent_name="Reviewer",
                execution_order=4,
                latency_ms=int((time.perf_counter() - t0) * 1000),
                status="FAILED",
                error_message=str(exc),
            )
            return {
                "status": "FAILED",
                "error_message": f"Reviewer node failure: {exc}",
                "node_traces": state["node_traces"] + [trace.model_dump()],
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
        **kwargs: Any,
    ) -> PipelineState:
        """Execute the fixed baseline workflow from START to END."""
        initial_state: PipelineState = {
            "task_prompt": task_prompt,
            "task_category": task_category,
            "complexity_level": complexity_level,
            "deterministic_constraints": deterministic_constraints or {},
            "researcher_output": None,
            "analyst_output": None,
            "writer_output": None,
            "reviewer_output": None,
            "node_traces": [],
            "status": "RUNNING",
            "error_message": None,
            "final_output": None,
        }
        return self.graph.invoke(initial_state)
