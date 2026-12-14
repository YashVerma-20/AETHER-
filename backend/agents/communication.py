"""AETHER Agent State Communication and Collaboration Layer (Phase 7.2).

Establishes topology-aware, validated communication contracts and context
construction across dynamic LangGraph workflows:
- Explicit AgentHandoffContract for structured inter-agent data transfers.
- CollaborationTrace telemetry recording handoff lifecycle (ACCEPTED, REJECTED, EXCLUDED).
- ContextBuilder generating topology-aware, validated context for each agent role.
- Fail-closed protections preventing unvalidated raw fallback promotion.
"""

import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set, Tuple

from backend.agents.schemas import (
    AgentHandoffContract,
    CollaborationTrace,
    DynamicPipelineState,
)

VALID_AGENT_IDS = {"Researcher", "Analyst", "Writer", "Reviewer"}


class CommunicationError(ValueError):
    """Raised when communication contract validation fails or an invalid handoff is detected."""
    pass


class ContextBuilder:
    """Topology-aware, validated context builder for dynamic agent collaboration."""

    @classmethod
    def create_handoff(
        cls,
        source_agent: str,
        destination_agent: str,
        state: DynamicPipelineState,
        selected_topology: List[str],
        handoff_order: int,
        seen_handoffs: Optional[Set[Tuple[str, str]]] = None,
        expected_task_id: Optional[str] = None,
        expected_run_id: Optional[str] = None,
        expected_condition_id: Optional[str] = None,
    ) -> Tuple[Optional[AgentHandoffContract], CollaborationTrace]:
        """Construct, validate, and record an agent-to-agent information handoff."""
        now_ts = datetime.now(timezone.utc).isoformat()

        # 1. Validate agent identifiers
        if source_agent not in VALID_AGENT_IDS:
            trace = CollaborationTrace(
                handoff_order=handoff_order,
                source_agent=source_agent,
                destination_agent=destination_agent,
                output_type="UNKNOWN",
                status="REJECTED",
                is_valid=False,
                exclusion_reason=f"Unknown source agent '{source_agent}'.",
                validation_warnings=[f"Invalid source agent identifier '{source_agent}'."],
                timestamp=now_ts,
            )
            return None, trace

        if destination_agent not in VALID_AGENT_IDS:
            trace = CollaborationTrace(
                handoff_order=handoff_order,
                source_agent=source_agent,
                destination_agent=destination_agent,
                output_type="UNKNOWN",
                status="REJECTED",
                is_valid=False,
                exclusion_reason=f"Unknown destination agent '{destination_agent}'.",
                validation_warnings=[f"Invalid destination agent identifier '{destination_agent}'."],
                timestamp=now_ts,
            )
            return None, trace

        # 2. Self-handoff prohibition
        if source_agent == destination_agent:
            trace = CollaborationTrace(
                handoff_order=handoff_order,
                source_agent=source_agent,
                destination_agent=destination_agent,
                output_type=f"{source_agent}Output",
                status="REJECTED",
                is_valid=False,
                exclusion_reason=f"Self-handoff prohibited for agent '{source_agent}'.",
                validation_warnings=["Self-handoff detected."],
                timestamp=now_ts,
            )
            return None, trace

        # 3. Duplicate handoff prevention
        pair = (source_agent, destination_agent)
        if seen_handoffs is not None and pair in seen_handoffs:
            trace = CollaborationTrace(
                handoff_order=handoff_order,
                source_agent=source_agent,
                destination_agent=destination_agent,
                output_type="DUPLICATE",
                status="REJECTED",
                is_valid=False,
                exclusion_reason=f"Duplicate handoff from '{source_agent}' to '{destination_agent}' is prohibited.",
                validation_warnings=["Duplicate handoff detected."],
                timestamp=now_ts,
            )
            return None, trace

        # 4. Topology membership verification
        if source_agent not in selected_topology:
            trace = CollaborationTrace(
                handoff_order=handoff_order,
                source_agent=source_agent,
                destination_agent=destination_agent,
                output_type=f"{source_agent}Output",
                status="EXCLUDED",
                is_valid=False,
                exclusion_reason=f"Source agent '{source_agent}' was not selected in topology {selected_topology}.",
                timestamp=now_ts,
            )
            return None, trace

        if destination_agent not in selected_topology:
            trace = CollaborationTrace(
                handoff_order=handoff_order,
                source_agent=source_agent,
                destination_agent=destination_agent,
                output_type=f"{source_agent}Output",
                status="EXCLUDED",
                is_valid=False,
                exclusion_reason=f"Destination agent '{destination_agent}' was not selected in topology {selected_topology}.",
                timestamp=now_ts,
            )
            return None, trace

        # 5. Topological ordering verification (source must strictly precede destination)
        s_idx = selected_topology.index(source_agent)
        d_idx = selected_topology.index(destination_agent)
        if s_idx >= d_idx:
            trace = CollaborationTrace(
                handoff_order=handoff_order,
                source_agent=source_agent,
                destination_agent=destination_agent,
                output_type=f"{source_agent}Output",
                status="REJECTED",
                is_valid=False,
                exclusion_reason=(
                    f"Topological ordering violation: source '{source_agent}' (position {s_idx}) "
                    f"must strictly precede destination '{destination_agent}' (position {d_idx})."
                ),
                validation_warnings=["Non-forward handoff attempted."],
                timestamp=now_ts,
            )
            return None, trace

        # 6. Source execution completion check
        completed_agents = state.get("completed_agents") or []
        if source_agent not in completed_agents:
            trace = CollaborationTrace(
                handoff_order=handoff_order,
                source_agent=source_agent,
                destination_agent=destination_agent,
                output_type=f"{source_agent}Output",
                status="EXCLUDED",
                is_valid=False,
                exclusion_reason=f"Source agent '{source_agent}' has not completed execution.",
                timestamp=now_ts,
            )
            return None, trace

        # 7. Identity and attribution verification
        task_id = state.get("task_id")
        run_id = state.get("run_id")
        condition_id = state.get("condition_id")

        if expected_task_id is not None and task_id != expected_task_id:
            trace = CollaborationTrace(
                handoff_order=handoff_order,
                source_agent=source_agent,
                destination_agent=destination_agent,
                output_type=f"{source_agent}Output",
                status="REJECTED",
                is_valid=False,
                exclusion_reason=f"Task identity mismatch: expected '{expected_task_id}' but state had '{task_id}'.",
                validation_warnings=["Task identity mismatch."],
                timestamp=now_ts,
            )
            return None, trace

        if expected_run_id is not None and run_id != expected_run_id:
            trace = CollaborationTrace(
                handoff_order=handoff_order,
                source_agent=source_agent,
                destination_agent=destination_agent,
                output_type=f"{source_agent}Output",
                status="REJECTED",
                is_valid=False,
                exclusion_reason=f"Run identity mismatch: expected '{expected_run_id}' but state had '{run_id}'.",
                validation_warnings=["Run identity mismatch."],
                timestamp=now_ts,
            )
            return None, trace

        if expected_condition_id is not None and condition_id != expected_condition_id:
            trace = CollaborationTrace(
                handoff_order=handoff_order,
                source_agent=source_agent,
                destination_agent=destination_agent,
                output_type=f"{source_agent}Output",
                status="REJECTED",
                is_valid=False,
                exclusion_reason=f"Condition attribution mismatch: expected '{expected_condition_id}' but state had '{condition_id}'.",
                validation_warnings=["Condition attribution mismatch."],
                timestamp=now_ts,
            )
            return None, trace

        # 8. Extract source output payload
        agent_outputs = state.get("agent_outputs") or {}
        raw_output = agent_outputs.get(source_agent)
        if raw_output is None:
            role_key = f"{source_agent.lower()}_output"
            raw_output = state.get(role_key)

        output_type = f"{source_agent}Output"
        source_order = s_idx + 1

        if not raw_output:
            trace = CollaborationTrace(
                handoff_order=handoff_order,
                source_agent=source_agent,
                destination_agent=destination_agent,
                output_type=output_type,
                status="REJECTED",
                is_valid=False,
                exclusion_reason=f"Missing output payload for completed source agent '{source_agent}'.",
                validation_warnings=["Missing source payload."],
                timestamp=now_ts,
            )
            return None, trace

        is_valid = raw_output.get("is_valid", False)
        parse_err = raw_output.get("parse_error")

        # 9. Handle malformed/invalid source output
        if not is_valid:
            warn_msg = f"Source output malformed: {parse_err}" if parse_err else "Source output failed schema validation."
            trace = CollaborationTrace(
                handoff_order=handoff_order,
                source_agent=source_agent,
                destination_agent=destination_agent,
                output_type=output_type,
                status="REJECTED",
                is_valid=False,
                exclusion_reason=warn_msg,
                validation_warnings=[warn_msg],
                timestamp=now_ts,
            )
            contract = AgentHandoffContract(
                source_agent=source_agent,
                destination_agent=destination_agent,
                source_execution_order=source_order,
                source_output_type=output_type,
                validated_content=None,  # Raw fallback is NEVER placed in validated_content
                is_valid=False,
                timestamp=now_ts,
                task_id=task_id,
                run_id=run_id,
                condition_id=condition_id,
                validation_warnings=[warn_msg],
                exclusion_reason=warn_msg,
            )
            if seen_handoffs is not None:
                seen_handoffs.add(pair)
            return contract, trace

        # 10. Valid Structured Output: Strip internal diagnostic metadata
        clean_content = {
            k: v for k, v in raw_output.items()
            if k not in ("raw_fallback", "parse_error", "is_valid")
        }
        trace = CollaborationTrace(
            handoff_order=handoff_order,
            source_agent=source_agent,
            destination_agent=destination_agent,
            output_type=output_type,
            status="ACCEPTED",
            is_valid=True,
            exclusion_reason=None,
            validation_warnings=[],
            timestamp=now_ts,
        )
        contract = AgentHandoffContract(
            source_agent=source_agent,
            destination_agent=destination_agent,
            source_execution_order=source_order,
            source_output_type=output_type,
            validated_content=clean_content,
            is_valid=True,
            timestamp=now_ts,
            task_id=task_id,
            run_id=run_id,
            condition_id=condition_id,
            validation_warnings=[],
            exclusion_reason=None,
        )
        if seen_handoffs is not None:
            seen_handoffs.add(pair)
        return contract, trace

    @classmethod
    def build_researcher_prompt(cls, state: DynamicPipelineState) -> str:
        """Researcher receives only the original user task prompt, category, and complexity."""
        return (
            f"Task Category: {state.get('task_category', 'GENERAL')}\n"
            f"Complexity Level: {state.get('complexity_level', 1)}\n\n"
            f"Original Task Prompt:\n{state['task_prompt']}\n"
        )

    @classmethod
    def build_analyst_prompt(
        cls,
        state: DynamicPipelineState,
        r_handoff: Optional[AgentHandoffContract] = None,
        r_trace: Optional[CollaborationTrace] = None,
    ) -> str:
        """Analyst receives validated Researcher facts or explicit missing/malformed indication."""
        if r_trace and r_trace.status == "ACCEPTED" and r_handoff and r_handoff.is_valid and r_handoff.validated_content:
            facts = r_handoff.validated_content.get("facts", [])
            facts_text = json.dumps(facts, indent=2, sort_keys=True)
            research_section = (
                f"Researcher Facts & Findings (Schema-Validated):\n"
                f"{facts_text}\n"
                f"(Note: These facts have passed schema validation; factual truth is subject to domain evaluation.)"
            )
        elif r_trace and r_trace.status == "REJECTED":
            research_section = (
                f"Researcher Facts & Findings:\n"
                f"(Upstream Researcher output was malformed: {r_trace.exclusion_reason}; no verified facts available)"
            )
        else:
            research_section = (
                f"Researcher Facts & Findings:\n"
                f"(Researcher agent was not included in selected topology; analyzing task directly from prompt requirements.)"
            )

        return (
            f"Task Category: {state.get('task_category', 'GENERAL')}\n"
            f"Original Task Prompt:\n{state['task_prompt']}\n\n"
            f"{research_section}\n"
        )

    @classmethod
    def build_writer_prompt(
        cls,
        state: DynamicPipelineState,
        r_handoff: Optional[AgentHandoffContract] = None,
        a_handoff: Optional[AgentHandoffContract] = None,
        r_trace: Optional[CollaborationTrace] = None,
        a_trace: Optional[CollaborationTrace] = None,
    ) -> str:
        """Writer receives validated research facts and analytical trade-offs, distinguishing verified from unverified."""
        # Researcher section
        if r_trace and r_trace.status == "ACCEPTED" and r_handoff and r_handoff.is_valid and r_handoff.validated_content:
            facts = r_handoff.validated_content.get("facts", [])
            r_text = json.dumps(facts, indent=2, sort_keys=True)
            r_section = f"Researcher Verified Facts (Schema-Validated):\n{r_text}"
        elif r_trace and r_trace.status == "REJECTED":
            r_section = (
                f"Researcher Verified Facts:\n"
                f"(Upstream Researcher output was malformed: {r_trace.exclusion_reason}; unverified.)"
            )
        else:
            r_section = "Researcher Verified Facts:\n(No upstream Researcher facts available in selected topology.)"

        # Analyst section
        if a_trace and a_trace.status == "ACCEPTED" and a_handoff and a_handoff.is_valid and a_handoff.validated_content:
            a_text = json.dumps(a_handoff.validated_content, indent=2, sort_keys=True)
            a_section = f"Analyst Recommendations & Trade-offs (Schema-Validated):\n{a_text}"
        elif a_trace and a_trace.status == "REJECTED":
            a_section = (
                f"Analyst Recommendations & Trade-offs:\n"
                f"(Upstream Analyst output was malformed: {a_trace.exclusion_reason}; unverified.)"
            )
        else:
            a_section = "Analyst Recommendations & Trade-offs:\n(No upstream Analyst findings available in selected topology.)"

        constraints_json = json.dumps(state.get("deterministic_constraints") or {}, indent=2, sort_keys=True)

        return (
            f"Original User Task:\n{state['task_prompt']}\n\n"
            f"Deterministic Constraints to follow:\n{constraints_json}\n\n"
            f"{r_section}\n\n"
            f"{a_section}\n"
        )

    @classmethod
    def build_reviewer_prompt(
        cls,
        state: DynamicPipelineState,
        w_handoff: Optional[AgentHandoffContract],
        w_trace: CollaborationTrace,
    ) -> str:
        """Reviewer receives Writer's validated deliverable against prompt and constraints."""
        if w_trace.status != "ACCEPTED" or not w_handoff or not w_handoff.is_valid or not w_handoff.validated_content:
            raise CommunicationError(
                f"Reviewer cannot execute: Writer deliverable is missing, malformed, or rejected ({w_trace.exclusion_reason})."
            )

        w_text = json.dumps(w_handoff.validated_content, indent=2, sort_keys=True)
        constraints_json = json.dumps(state.get("deterministic_constraints") or {}, indent=2, sort_keys=True)

        return (
            f"Original User Task:\n{state['task_prompt']}\n\n"
            f"Required Constraints:\n{constraints_json}\n\n"
            f"Writer Generated Deliverable (Schema-Validated):\n{w_text}\n"
        )
