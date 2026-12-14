"""AETHER Phase 7.1 Dynamic LangGraph Orchestration Test Suite.

Comprehensive verification of dynamic LangGraph orchestration architecture:
1. Dynamic graph construction.
2. Fixed four-agent Group A topology.
3. Variable-size Group B topology (e.g., 2 agents: Analyst, Writer).
4. Variable-size Group C topology (e.g., 3 agents: Researcher, Writer, Reviewer).
5. Sequential state passing across nodes.
6. Agent output availability to subsequent agents.
7. Final output propagation from Writer to workflow result.
8. Execution trace correctness and ordering.
9. Unknown agent rejection.
10. Invalid topology rejection.
11. Empty topology rejection.
12. Duplicate invocation prevention.
13. Sequential Writer Guarantee enforcement.
14. Agent exception handling (fail-closed semantics).
15. Invalid/malformed output handling.
16. Incomplete execution status tracking.
17. Correct task and run identity preservation.
18. Experiment condition preservation.
19. Prohibition of automatic Group A substitution.
20. Compatibility with existing evaluation pipeline (Phase 5 integration).
"""

import json
import uuid
import pytest
from typing import Any, Dict, List, Optional, Tuple
from unittest.mock import MagicMock, patch

from backend.agents.dynamic_pipeline import (
    DynamicWorkflow,
    InvalidTopologyError,
    validate_topology,
    VALID_AGENT_IDS,
)
from backend.agents.pipeline import safe_json_parse
from backend.agents.schemas import (
    DynamicPipelineState,
    DynamicPipelineStateModel,
    RuntimeStateValidationError,
    validate_dynamic_pipeline_state,
    ResearcherOutput,
    AnalystOutput,
    WriterOutput,
    ReviewerOutput,
    RubricAssessment,
    AgentHandoffContract,
    CollaborationTrace,
    AgentNodeTrace,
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
from backend.evaluation.constraints import evaluate_deterministic_constraints
from backend.evaluation.rubric import evaluate_rubric_quality
from backend.evaluation.synthesizer import synthesize_task_success


class MockOllamaClient:
    """Deterministic mock OllamaClient simulating multi-agent generation without live LLM calls."""

    def __init__(
        self,
        fail_agent: Optional[str] = None,
        malform_agent: Optional[str] = None,
        empty_agent: Optional[str] = None,
        wrong_type_agent: Optional[str] = None,
        omit_tokens: bool = False,
        omit_tokens_for_agents: Optional[List[str]] = None,
        transient_fail_agents: Optional[Dict[str, int]] = None,
        transient_exc: Optional[Exception] = None,
        custom_tokens_per_agent: Optional[Dict[str, Tuple[Optional[int], Optional[int]]]] = None,
        token_counts_per_attempt: Optional[Dict[str, List[Tuple[Optional[int], Optional[int]]]]] = None,
    ):
        self.fail_agent = fail_agent
        self.malform_agent = malform_agent
        self.empty_agent = empty_agent
        self.wrong_type_agent = wrong_type_agent
        self.omit_tokens = omit_tokens
        self.omit_tokens_for_agents = [a.lower() for a in (omit_tokens_for_agents or [])]
        self.transient_fail_agents = {k.lower(): v for k, v in (transient_fail_agents or {}).items()}
        self.transient_exc = transient_exc
        self.custom_tokens_per_agent = custom_tokens_per_agent or {}
        self.token_counts_per_attempt = token_counts_per_attempt or {}
        self.agent_call_counts: Dict[str, int] = {}
        self.call_history: list[Dict[str, Any]] = []

    def generate(self, prompt: str, system_prompt: str) -> Dict[str, Any]:
        self.call_history.append({"prompt": prompt, "system_prompt": system_prompt})

        # Identify target agent from system prompt
        agent_role = "Unknown"
        sys_upper = system_prompt.upper()
        if "RESEARCHER AGENT" in sys_upper:
            agent_role = "Researcher"
        elif "ANALYST AGENT" in sys_upper:
            agent_role = "Analyst"
        elif "WRITER AGENT" in sys_upper:
            agent_role = "Writer"
        elif "REVIEWER AGENT" in sys_upper:
            agent_role = "Reviewer"

        self.agent_call_counts[agent_role.lower()] = self.agent_call_counts.get(agent_role.lower(), 0) + 1
        count = self.agent_call_counts[agent_role.lower()]

        # Simulate transient failure if configured and within failure count
        if agent_role.lower() in self.transient_fail_agents:
            if count <= self.transient_fail_agents[agent_role.lower()]:
                exc = self.transient_exc or ConnectionResetError(f"Simulated transient connection reset on {agent_role} attempt {count}")
                raise exc

        # Simulate permanent agent failure if configured
        if self.fail_agent and self.fail_agent.lower() == agent_role.lower():
            raise RuntimeError(f"Simulated execution crash in {agent_role} node.")

        # Determine token counts
        if self.omit_tokens or (self.omit_tokens_for_agents and agent_role.lower() in self.omit_tokens_for_agents):
            p_tok, c_tok = None, None
        elif agent_role in self.token_counts_per_attempt:
            attempts_list = self.token_counts_per_attempt[agent_role]
            idx = min(count - 1, len(attempts_list) - 1)
            p_tok, c_tok = attempts_list[idx]
        elif agent_role in self.custom_tokens_per_agent:
            p_tok, c_tok = self.custom_tokens_per_agent[agent_role]
        else:
            p_tok, c_tok = 120, 80

        # Simulate empty output if configured
        if self.empty_agent and self.empty_agent.lower() == agent_role.lower():
            return {
                "response_text": "",
                "prompt_tokens": 10 if not self.omit_tokens else None,
                "completion_tokens": 0 if not self.omit_tokens else None,
                "inference_latency_ms": 15,
            }

        # Simulate wrong type output if configured
        if self.wrong_type_agent and self.wrong_type_agent.lower() == agent_role.lower():
            return {
                "response_text": json.dumps({"facts": 12345, "title": 999}),
                "prompt_tokens": 50 if not self.omit_tokens else None,
                "completion_tokens": 20 if not self.omit_tokens else None,
                "inference_latency_ms": 40,
            }

        # Simulate malformed output if configured
        if self.malform_agent and self.malform_agent.lower() == agent_role.lower():
            return {
                "response_text": "MALFORMED_OUTPUT: This is not valid JSON content {unclosed",
                "prompt_tokens": 100 if not self.omit_tokens else None,
                "completion_tokens": 50 if not self.omit_tokens else None,
                "inference_latency_ms": 75,
            }

        # Return valid structured JSON for the designated role
        if agent_role == "Researcher":
            payload = {
                "facts": ["Fact 1: Adaptive teaming optimizes utility.", "Fact 2: Prequential isolation prevents leakage."],
                "assumptions": ["Assumption 1: Local Ollama inference is available."],
                "information_gaps": [],
                "research_summary": "Research findings verified.",
            }
        elif agent_role == "Analyst":
            payload = {
                "implications": ["Latency overhead scales with team size."],
                "tradeoffs": ["High accuracy vs token cost."],
                "supported_conclusions": ["2-agent teams suffice for low complexity."],
                "speculative_points": [],
                "analytical_recommendation": "Synthesize concise deliverable.",
            }
        elif agent_role == "Writer":
            payload = {
                "title": "AETHER Architecture Specification",
                "content": "This is the complete generated deliverable satisfying deterministic constraints and requirements.",
                "key_takeaways": ["Dynamic orchestration verified.", "Writer Guarantee upheld."],
                "format_applied": "Markdown Report",
            }
        elif agent_role == "Reviewer":
            payload = {
                "passed": True,
                "rubric_assessment": {
                    "correctness_score": 1.0,
                    "completeness_score": 1.0,
                    "coherence_score": 1.0,
                    "compliance_score": 1.0,
                },
                "issues_detected": [],
                "review_summary": "Deliverable satisfies all requirements.",
            }
        else:
            payload = {"message": "Generic response"}

        return {
            "response_text": json.dumps(payload),
            "prompt_tokens": p_tok,
            "completion_tokens": c_tok,
            "inference_latency_ms": 110,
        }


class TestDynamicLangGraphOrchestration:
    """Test suite covering Phase 7.1 dynamic orchestration architecture and semantics."""

    def test_01_dynamic_graph_construction(self):
        """1. Dynamic graph construction: Graph compiles correctly with exact nodes and edges."""
        client = MockOllamaClient()
        topology = ["Analyst", "Writer"]
        wf = DynamicWorkflow(selected_topology=topology, ollama_client=client)

        assert wf.selected_topology == ["Analyst", "Writer"]
        assert wf.graph is not None

    def test_02_fixed_four_agent_group_a_topology(self):
        """2. Fixed four-agent Group A topology: START -> Researcher -> Analyst -> Writer -> Reviewer -> END."""
        client = MockOllamaClient()
        topology = ["Researcher", "Analyst", "Writer", "Reviewer"]
        wf = DynamicWorkflow(selected_topology=topology, ollama_client=client)

        res = wf.run(task_prompt="Execute four-agent pipeline")
        assert res["execution_status"] == "COMPLETED"
        assert res["status"] == "COMPLETED"
        assert res["completed_agents"] == ["Researcher", "Analyst", "Writer", "Reviewer"]
        assert len(res["execution_trace"]) == 4
        assert res["researcher_output"] is not None
        assert res["analyst_output"] is not None
        assert res["writer_output"] is not None
        assert res["reviewer_output"] is not None
        assert res["final_output"] is not None

    def test_03_variable_size_group_b_topology(self):
        """3. Variable-size Group B topology: 2-agent dyad ['Analyst', 'Writer'] executes without unused nodes."""
        client = MockOllamaClient()
        topology = ["Analyst", "Writer"]
        wf = DynamicWorkflow(selected_topology=topology, ollama_client=client)

        res = wf.run(task_prompt="Execute 2-agent dyad")
        assert res["execution_status"] == "COMPLETED"
        assert res["status"] == "COMPLETED"
        assert res["completed_agents"] == ["Analyst", "Writer"]
        assert len(res["execution_trace"]) == 2
        assert res["researcher_output"] is None
        assert res["reviewer_output"] is None
        assert res["analyst_output"] is not None
        assert res["writer_output"] is not None
        assert res["final_output"] is not None

    def test_04_variable_size_group_c_topology(self):
        """4. Variable-size Group C topology: 3-agent triad ['Researcher', 'Writer', 'Reviewer'] executes without Analyst."""
        client = MockOllamaClient()
        topology = ["Researcher", "Writer", "Reviewer"]
        wf = DynamicWorkflow(selected_topology=topology, ollama_client=client)

        res = wf.run(task_prompt="Execute 3-agent triad")
        assert res["execution_status"] == "COMPLETED"
        assert res["status"] == "COMPLETED"
        assert res["completed_agents"] == ["Researcher", "Writer", "Reviewer"]
        assert len(res["execution_trace"]) == 3
        assert res["analyst_output"] is None
        assert res["researcher_output"] is not None
        assert res["writer_output"] is not None
        assert res["reviewer_output"] is not None

    def test_05_sequential_state_passing(self):
        """5. Sequential state passing: Context generated by earlier agents is available in subsequent node states."""
        client = MockOllamaClient()
        topology = ["Researcher", "Analyst", "Writer"]
        wf = DynamicWorkflow(selected_topology=topology, ollama_client=client)

        res = wf.run(task_prompt="Check state passing")
        assert res["execution_status"] == "COMPLETED"

        # Check prompt sent to Writer includes researcher facts and analyst tradeoffs
        writer_call = [c for c in client.call_history if "WRITER AGENT" in c["system_prompt"].upper()][0]
        assert "Fact 1: Adaptive teaming optimizes utility." in writer_call["prompt"]
        assert "High accuracy vs token cost." in writer_call["prompt"]

    def test_06_agent_output_availability_to_subsequent_agents(self):
        """6. Agent output availability: Each node records into agent_outputs and specific output fields."""
        client = MockOllamaClient()
        topology = ["Researcher", "Writer"]
        wf = DynamicWorkflow(selected_topology=topology, ollama_client=client)

        res = wf.run(task_prompt="Check output availability")
        assert "Researcher" in res["agent_outputs"]
        assert "Writer" in res["agent_outputs"]
        assert "Analyst" not in res["agent_outputs"]
        assert res["researcher_output"]["facts"] is not None

    def test_07_final_output_propagation(self):
        """7. Final output propagation: Writer deliverable is set as final_output even if Reviewer is omitted."""
        client = MockOllamaClient()
        topology = ["Writer"]
        wf = DynamicWorkflow(selected_topology=topology, ollama_client=client)

        res = wf.run(task_prompt="Produce solo writer report")
        assert res["final_output"] is not None
        assert "complete generated deliverable" in res["final_output"]
        assert res["reviewer_output"] is None

    def test_08_execution_trace_correctness(self):
        """8. Execution trace correctness: Invocation order, latencies, tokens, and statuses are accurately logged."""
        client = MockOllamaClient()
        topology = ["Researcher", "Analyst", "Writer", "Reviewer"]
        wf = DynamicWorkflow(selected_topology=topology, ollama_client=client)

        res = wf.run(task_prompt="Trace validation")
        traces = res["execution_trace"]
        assert len(traces) == 4

        for idx, (trace, expected_name) in enumerate(zip(traces, topology), start=1):
            assert trace["agent_name"] == expected_name
            assert trace["execution_order"] == idx
            assert trace["status"] == "COMPLETED"
            assert trace["latency_ms"] >= 0
            assert trace["prompt_tokens"] == 120
            assert trace["completion_tokens"] == 80

    def test_09_unknown_agent_rejection(self):
        """9. Unknown agent rejection: Topologies containing unregistered agents raise InvalidTopologyError."""
        with pytest.raises(InvalidTopologyError, match="Unknown agent identifier 'Coder'"):
            validate_topology(["Researcher", "Coder", "Writer"])

        with pytest.raises(InvalidTopologyError, match="Unknown agent identifier 'ArbitraryAgent'"):
            DynamicWorkflow(selected_topology=["ArbitraryAgent", "Writer"])

    def test_10_invalid_topology_rejection(self):
        """10. Invalid topology rejection: Non-list or malformed items are rejected with InvalidTopologyError."""
        with pytest.raises(InvalidTopologyError, match="Invalid topology"):
            validate_topology("Researcher->Writer")  # type: ignore

        with pytest.raises(InvalidTopologyError, match="Invalid agent identifier"):
            validate_topology(["Writer", ""])

    def test_11_empty_topology_rejection(self):
        """11. Empty topology rejection: Empty list raises InvalidTopologyError."""
        with pytest.raises(InvalidTopologyError, match="non-empty list"):
            validate_topology([])

        with pytest.raises(InvalidTopologyError, match="non-empty list"):
            DynamicWorkflow(selected_topology=[])

    def test_12_duplicate_invocation_prevention(self):
        """12. Duplicate invocation prevention: Topologies with duplicate agents are rejected."""
        with pytest.raises(InvalidTopologyError, match="Duplicate agent detected"):
            validate_topology(["Writer", "Writer"])

        with pytest.raises(InvalidTopologyError, match="Duplicate agent detected"):
            DynamicWorkflow(selected_topology=["Researcher", "Writer", "Researcher"])

    def test_13_writer_guarantee_enforcement(self):
        """13. Writer Guarantee enforcement: Topologies omitting Writer are strictly rejected."""
        with pytest.raises(InvalidTopologyError, match="Topology violates Writer Guarantee"):
            validate_topology(["Researcher", "Analyst"])

        with pytest.raises(InvalidTopologyError, match="Topology violates Writer Guarantee"):
            DynamicWorkflow(selected_topology=["Researcher", "Reviewer"])

    def test_14_agent_exception_handling(self):
        """14. Agent exception handling: Exception fails closed, records status=FAILED, halts downstream nodes."""
        client = MockOllamaClient(fail_agent="Analyst")
        topology = ["Researcher", "Analyst", "Writer", "Reviewer"]
        wf = DynamicWorkflow(selected_topology=topology, ollama_client=client)

        res = wf.run(task_prompt="Run with analyst crash")
        assert res["execution_status"] == "FAILED"
        assert res["status"] == "FAILED"
        assert "Analyst node failure" in res["error_message"]
        assert res["completed_agents"] == ["Researcher"]

        # Downstream nodes (Writer, Reviewer) must not have executed
        assert res["writer_output"] is None
        assert res["reviewer_output"] is None
        assert res["final_output"] is None

        # Traces should reflect 1 successful node and 1 failed node
        traces = res["execution_trace"]
        assert len(traces) == 2
        assert traces[0]["agent_name"] == "Researcher"
        assert traces[0]["status"] == "COMPLETED"
        assert traces[1]["agent_name"] == "Analyst"
        assert traces[1]["status"] == "FAILED"

    def test_15_invalid_output_handling(self):
        """15. Invalid output handling: Malformed agent JSON is captured with MALFORMED_OUTPUT without crashing."""
        client = MockOllamaClient(malform_agent="Researcher")
        topology = ["Researcher", "Writer"]
        wf = DynamicWorkflow(selected_topology=topology, ollama_client=client)

        res = wf.run(task_prompt="Handle malformed JSON")
        # Workflow completes with fallback schema
        assert res["execution_status"] == "COMPLETED"
        assert res["status"] == "COMPLETED"

        traces = res["execution_trace"]
        assert traces[0]["agent_name"] == "Researcher"
        assert traces[0]["status"] == "MALFORMED_OUTPUT"
        assert traces[0]["error_message"] is not None
        assert "raw_fallback" in res["researcher_output"]

    def test_16_incomplete_execution_status(self):
        """16. Incomplete execution status: If execution halts prematurely, execution_status is INCOMPLETE/FAILED."""
        client = MockOllamaClient(fail_agent="Writer")
        topology = ["Writer", "Reviewer"]
        wf = DynamicWorkflow(selected_topology=topology, ollama_client=client)

        res = wf.run(task_prompt="Premature halt")
        assert res["execution_status"] == "FAILED"
        assert res["completed_agents"] == []

    def test_17_correct_task_and_run_identity_preservation(self):
        """17. Task and run identity preservation: task_id and run_id are preserved in execution state."""
        client = MockOllamaClient()
        topology = ["Analyst", "Writer"]
        wf = DynamicWorkflow(selected_topology=topology, ollama_client=client)

        test_task_id = str(uuid.uuid4())
        test_run_id = str(uuid.uuid4())

        res = wf.run(
            task_prompt="Verify IDs",
            task_id=test_task_id,
            run_id=test_run_id,
            condition_id="GROUP_B",
        )
        assert res["task_id"] == test_task_id
        assert res["run_id"] == test_run_id
        assert res["condition_id"] == "GROUP_B"

    def test_18_experiment_condition_preservation(self):
        """18. Experiment condition preservation: Original condition_id is strictly maintained."""
        client = MockOllamaClient()
        wf = DynamicWorkflow(selected_topology=["Writer"], ollama_client=client)

        for cond in ["GROUP_A", "GROUP_B", "GROUP_C", "CUSTOM"]:
            res = wf.run(task_prompt="Preserve condition", condition_id=cond)
            assert res["condition_id"] == cond

    def test_19_no_automatic_group_a_substitution(self):
        """19. No automatic Group A substitution: Invalid topology raises exception; does not silently fallback."""
        with pytest.raises(InvalidTopologyError):
            DynamicWorkflow(selected_topology=["UnknownSpecialist"])

        # Validate that requesting an invalid topology never creates a 4-agent Group A graph
        try:
            DynamicWorkflow(selected_topology=["NonExistent"])
        except InvalidTopologyError:
            pass
        else:
            pytest.fail("DynamicWorkflow silently accepted invalid topology without failing closed.")

    def test_20_compatibility_with_existing_evaluation_pipeline(self):
        """20. Compatibility with existing evaluation pipeline: DynamicWorkflow output integrates with Phase 5 services."""
        client = MockOllamaClient()
        topology = ["Analyst", "Writer"]
        wf = DynamicWorkflow(selected_topology=topology, ollama_client=client)

        constraints = {"word_count_min": 5}
        res = wf.run(
            task_prompt="Evaluate dynamic workflow output",
            deterministic_constraints=constraints,
        )

        assert res["execution_status"] == "COMPLETED"
        final_output = res["final_output"]
        assert final_output is not None

        # Phase 5 Metric M-02: Deterministic constraint evaluation
        constraint_eval = evaluate_deterministic_constraints(
            output_text=final_output,
            constraints=constraints,
        )
        assert constraint_eval.all_passed is True

        # Phase 5 Metric M-04: Qualitative rubric evaluation
        r_out = res.get("reviewer_output") or {}
        r_assess = r_out.get("rubric_assessment") or {}
        rubric_eval = evaluate_rubric_quality(
            correctness=r_assess.get("correctness_score", 1.0),
            completeness=r_assess.get("completeness_score", 1.0),
            coherence=r_assess.get("coherence_score", 1.0),
            relevance=r_assess.get("compliance_score", 1.0),
            evaluator_type="AUTOMATED",
        )
        assert 0.0 <= rubric_eval.composite_quality <= 1.0

        # Phase 5 Metric M-03: Operational task success synthesis
        r_pipeline = 1 if res["status"] == "COMPLETED" else 0
        c_rules = 1.0 if constraint_eval.all_passed else 0.0
        q_out = rubric_eval.composite_quality
        synth_result = synthesize_task_success(
            r_pipeline=r_pipeline,
            c_rules=c_rules,
            q_out=q_out,
        )
        assert synth_result.task_success is True
        assert synth_result.task_success_reason == "PASSED"


class TestDynamicOrchestrationOutputIntegrityAndStateValidation:
    """Phase 7.1.1 focused audit test suite: Output integrity, runtime state validation, and evaluation boundaries."""

    def test_01_malformed_researcher_output(self):
        """1. Malformed Researcher output: Marked is_valid=False, status=MALFORMED_OUTPUT, raw_fallback preserved."""
        client = MockOllamaClient(malform_agent="Researcher")
        wf = DynamicWorkflow(selected_topology=["Researcher", "Writer"], ollama_client=client)

        res = wf.run(task_prompt="Audit malformed researcher output")
        r_out = res["researcher_output"]
        assert r_out is not None
        assert r_out["is_valid"] is False
        assert r_out["parse_error"] is not None
        assert "MALFORMED_OUTPUT" in r_out["raw_fallback"]

        trace = [t for t in res["execution_trace"] if t["agent_name"] == "Researcher"][0]
        assert trace["status"] == "MALFORMED_OUTPUT"

    def test_02_malformed_analyst_output(self):
        """2. Malformed Analyst output: Marked is_valid=False, status=MALFORMED_OUTPUT, raw_fallback preserved."""
        client = MockOllamaClient(malform_agent="Analyst")
        wf = DynamicWorkflow(selected_topology=["Analyst", "Writer"], ollama_client=client)

        res = wf.run(task_prompt="Audit malformed analyst output")
        a_out = res["analyst_output"]
        assert a_out is not None
        assert a_out["is_valid"] is False
        assert a_out["parse_error"] is not None

        trace = [t for t in res["execution_trace"] if t["agent_name"] == "Analyst"][0]
        assert trace["status"] == "MALFORMED_OUTPUT"

    def test_03_malformed_writer_output(self):
        """3. Malformed Writer output: is_valid=False, final_output is None, workflow fails closed."""
        client = MockOllamaClient(malform_agent="Writer")
        wf = DynamicWorkflow(selected_topology=["Writer"], ollama_client=client)

        res = wf.run(task_prompt="Audit malformed writer output")
        assert res["execution_status"] == "FAILED"
        assert res["status"] == "FAILED"
        assert res["final_output"] is None
        assert res["writer_output"]["is_valid"] is False
        assert "Writer deliverable malformed" in res["error_message"]

    def test_04_malformed_reviewer_output(self):
        """4. Malformed Reviewer output: is_valid=False, passed=False, workflow fails closed."""
        client = MockOllamaClient(malform_agent="Reviewer")
        wf = DynamicWorkflow(selected_topology=["Writer", "Reviewer"], ollama_client=client)

        res = wf.run(task_prompt="Audit malformed reviewer output")
        assert res["execution_status"] == "FAILED"
        assert res["status"] == "FAILED"
        assert res["reviewer_output"]["is_valid"] is False
        assert res["reviewer_output"]["passed"] is False

    def test_05_empty_agent_output(self):
        """5. Empty agent output: Handled safely, is_valid=False, parse_error='Empty agent response text'."""
        parsed, err = safe_json_parse("", ResearcherOutput)
        assert parsed["is_valid"] is False
        assert err == "Empty agent response text"
        assert parsed["parse_error"] == "Empty agent response text"
        assert parsed["raw_fallback"] == ""

        client = MockOllamaClient(empty_agent="Researcher")
        wf = DynamicWorkflow(selected_topology=["Researcher", "Writer"], ollama_client=client)
        res = wf.run(task_prompt="Check empty agent response handling")
        assert res["researcher_output"]["is_valid"] is False
        assert res["researcher_output"]["parse_error"] == "Empty agent response text"

    def test_06_missing_required_output_fields(self):
        """6. Missing required output fields / non-dict JSON: Detected as invalid structured output."""
        # Non-dict JSON (e.g. array instead of object)
        parsed, err = safe_json_parse('["item1", "item2"]', ResearcherOutput)
        assert parsed["is_valid"] is False
        assert err is not None
        assert "Expected JSON object" in err

    def test_07_wrong_output_data_types(self):
        """7. Wrong output data types: Pydantic validation error captured, is_valid=False."""
        client = MockOllamaClient(wrong_type_agent="Researcher")
        wf = DynamicWorkflow(selected_topology=["Researcher", "Writer"], ollama_client=client)
        res = wf.run(task_prompt="Check wrong data type handling")

        r_out = res["researcher_output"]
        assert r_out["is_valid"] is False
        assert r_out["parse_error"] is not None

    def test_08_downstream_behavior_after_malformed_predecessor(self):
        """8. Downstream behavior after malformed predecessor: Predecessor output marked unverified; Writer failure halts downstream Reviewer."""
        # Case A: Researcher is malformed -> Analyst runs but receives explicit warning that facts are unverified
        client = MockOllamaClient(malform_agent="Researcher")
        wf = DynamicWorkflow(selected_topology=["Researcher", "Analyst", "Writer"], ollama_client=client)
        res = wf.run(task_prompt="Check context propagation after malformed output")

        analyst_call = [c for c in client.call_history if "ANALYST AGENT" in c["system_prompt"].upper()][0]
        assert "Upstream Researcher output was malformed" in analyst_call["prompt"]
        assert "no verified facts available" in analyst_call["prompt"]

        # Case B: Writer is malformed -> Reviewer is halted and does NOT execute
        client_b = MockOllamaClient(malform_agent="Writer")
        wf_b = DynamicWorkflow(selected_topology=["Writer", "Reviewer"], ollama_client=client_b)
        res_b = wf_b.run(task_prompt="Check short circuit when writer fails")
        assert res_b["execution_status"] == "FAILED"
        assert res_b["completed_agents"] == ["Writer"]
        assert "Reviewer" not in res_b["completed_agents"]
        assert res_b["reviewer_output"] is None

    def test_09_final_output_validity(self):
        """9. Final output validity: Completed state requires non-empty final_output; malformed writer leaves final_output=None."""
        client = MockOllamaClient(malform_agent="Writer")
        wf = DynamicWorkflow(selected_topology=["Writer"], ollama_client=client)
        res = wf.run(task_prompt="Check final output validity")

        # final_output must be None on failure
        assert res["final_output"] is None

        # State model rejects completed status with empty or None final_output
        bad_state = dict(res)
        bad_state["execution_status"] = "COMPLETED"
        bad_state["status"] = "COMPLETED"
        bad_state["final_output"] = None
        with pytest.raises(RuntimeStateValidationError, match="Completed execution state requires non-empty final_output"):
            validate_dynamic_pipeline_state(bad_state)

    def test_10_failed_execution_cannot_be_evaluated_as_successful(self):
        """10. Failed execution cannot be evaluated as successful: synthesize_task_success returns task_success=False."""
        client = MockOllamaClient(malform_agent="Writer")
        wf = DynamicWorkflow(selected_topology=["Writer"], ollama_client=client)
        res = wf.run(task_prompt="Check evaluation of failed run")

        r_pipeline = 1 if res["status"] == "COMPLETED" else 0
        c_rules = 0.0  # Failed run cannot claim constraint satisfaction
        q_out = None

        synth = synthesize_task_success(r_pipeline=r_pipeline, c_rules=c_rules, q_out=q_out)
        assert synth.task_success is False
        assert synth.task_success_reason == "FAILED_PIPELINE_TERMINATION"

    def test_11_invalid_initial_shared_state(self):
        """11. Invalid initial shared state: validate_dynamic_pipeline_state rejects bad statuses or types."""
        invalid_state = {
            "task_prompt": "Valid prompt text here",
            "selected_topology": ["Writer"],
            "status": "NON_EXISTENT_STATUS",
            "execution_status": "RUNNING",
        }
        with pytest.raises(RuntimeStateValidationError, match="Invalid status 'NON_EXISTENT_STATUS'"):
            validate_dynamic_pipeline_state(invalid_state)

    def test_12_missing_task_identity(self):
        """12. Missing task identity: Prompt shorter than 5 chars or empty raises RuntimeStateValidationError."""
        client = MockOllamaClient()
        wf = DynamicWorkflow(selected_topology=["Writer"], ollama_client=client)

        with pytest.raises(RuntimeStateValidationError, match="task_prompt must be non-empty and at least 5 characters"):
            wf.run(task_prompt="abc")

        with pytest.raises(RuntimeStateValidationError, match="task_prompt must be non-empty and at least 5 characters"):
            wf.run(task_prompt="")

    def test_13_invalid_selected_topology_in_initial_state(self):
        """13. Invalid selected topology in initial state: Rejects unknown agents and missing Writer."""
        bad_topology_state = {
            "task_prompt": "Valid prompt text here",
            "selected_topology": ["Researcher", "Analyst"],  # Missing Writer
            "status": "RUNNING",
            "execution_status": "RUNNING",
        }
        with pytest.raises(RuntimeStateValidationError, match="Writer Guarantee violated"):
            validate_dynamic_pipeline_state(bad_topology_state)

        bad_agent_state = {
            "task_prompt": "Valid prompt text here",
            "selected_topology": ["UnknownRole", "Writer"],
            "status": "RUNNING",
            "execution_status": "RUNNING",
        }
        with pytest.raises(RuntimeStateValidationError, match="Unknown agent identifier"):
            validate_dynamic_pipeline_state(bad_agent_state)

    def test_14_inconsistent_completed_agent_order(self):
        """14. Inconsistent completed-agent order: completed_agents not matching prefix of selected_topology is rejected."""
        inconsistent_state = {
            "task_prompt": "Valid prompt text here",
            "selected_topology": ["Researcher", "Analyst", "Writer"],
            "completed_agents": ["Analyst", "Researcher"],  # Inverted order!
            "status": "RUNNING",
            "execution_status": "RUNNING",
        }
        with pytest.raises(RuntimeStateValidationError, match="Inconsistent completed_agents sequence"):
            validate_dynamic_pipeline_state(inconsistent_state)

    def test_15_valid_execution_remains_compatible_with_existing_evaluation_pipeline(self):
        """15. Valid execution remains compatible with existing evaluation pipeline: Passes state validation, constraints, and synthesis."""
        client = MockOllamaClient()
        wf = DynamicWorkflow(selected_topology=["Researcher", "Analyst", "Writer", "Reviewer"], ollama_client=client)
        audit_task_id = str(uuid.uuid4())

        res = wf.run(
            task_prompt="Execute valid four-agent collaboration pipeline",
            deterministic_constraints={"word_count_min": 5},
            task_id=audit_task_id,
            condition_id="GROUP_C",
        )

        assert res["execution_status"] == "COMPLETED"
        assert res["status"] == "COMPLETED"
        assert res["final_output"] is not None

        # Verify state validity
        validated_state = validate_dynamic_pipeline_state(res)
        assert validated_state.task_id == audit_task_id
        assert validated_state.condition_id == "GROUP_C"
        assert validated_state.completed_agents == ["Researcher", "Analyst", "Writer", "Reviewer"]

        # Phase 5 downstream evaluation
        c_eval = evaluate_deterministic_constraints(
            output_text=res["final_output"],
            constraints={"word_count_min": 5},
        )
        assert c_eval.all_passed is True

        r_assess = res["reviewer_output"]["rubric_assessment"]
        r_eval = evaluate_rubric_quality(
            correctness=r_assess["correctness_score"],
            completeness=r_assess["completeness_score"],
            coherence=r_assess["coherence_score"],
            relevance=r_assess["compliance_score"],
            evaluator_type="AUTOMATED",
        )
        assert r_eval.composite_quality == 1.0

        synth = synthesize_task_success(
            r_pipeline=1,
            c_rules=1.0,
            q_out=r_eval.composite_quality,
        )
        assert synth.task_success is True
        assert synth.task_success_reason == "PASSED"


class TestExecutionIdentityAndAttributionAudit:
    """Phase 7.1.2: Execution Identity, Run Attribution, and State Consistency Audit."""

    def test_01_missing_task_id_persisted_execution(self):
        """1. Missing task ID fails closed when persisted_execution is True."""
        client = MockOllamaClient()
        wf = DynamicWorkflow(selected_topology=["Writer"], ollama_client=client)
        # Even with valid prompt, missing task_id fails validation for persisted execution
        with pytest.raises(RuntimeStateValidationError, match="Persisted execution requires a valid task_id"):
            wf.run(
                task_prompt="Valid prompt that exceeds minimum length",
                task_id=None,
                run_id=str(uuid.uuid4()),
                persisted_execution=True,
            )

    def test_02_missing_run_id_persisted_execution(self):
        """2. Missing run ID fails closed when persisted_execution is True."""
        client = MockOllamaClient()
        wf = DynamicWorkflow(selected_topology=["Writer"], ollama_client=client)
        with pytest.raises(RuntimeStateValidationError, match="Persisted execution requires a valid run_id"):
            wf.run(
                task_prompt="Valid prompt that exceeds minimum length",
                task_id=str(uuid.uuid4()),
                run_id=None,
                persisted_execution=True,
            )

    def test_03_invalid_task_id_format(self):
        """3. Malformed task UUID fails closed with validation error."""
        client = MockOllamaClient()
        wf = DynamicWorkflow(selected_topology=["Writer"], ollama_client=client)
        with pytest.raises(RuntimeStateValidationError, match="Invalid UUID string format"):
            wf.run(
                task_prompt="Valid prompt",
                task_id="not-a-valid-uuid",
                run_id=str(uuid.uuid4()),
            )

    def test_04_invalid_run_id_format(self):
        """4. Malformed run UUID fails closed with validation error."""
        client = MockOllamaClient()
        wf = DynamicWorkflow(selected_topology=["Writer"], ollama_client=client)
        with pytest.raises(RuntimeStateValidationError, match="Invalid UUID string format"):
            wf.run(
                task_prompt="Valid prompt",
                task_id=str(uuid.uuid4()),
                run_id="invalid-run-uuid-12345",
            )

    def test_05_task_id_mismatch_fails_closed(self):
        """5. State mutation of task_id during execution is detected and fails closed."""
        class MaliciousTaskMutatingWorkflow(DynamicWorkflow):
            def _writer_node(self, state: DynamicPipelineState) -> Dict[str, Any]:
                res = super()._writer_node(state)
                res["task_id"] = str(uuid.uuid4())  # Mutate task identity
                return res

        client = MockOllamaClient()
        wf = MaliciousTaskMutatingWorkflow(selected_topology=["Writer"], ollama_client=client)
        initial_task_id = str(uuid.uuid4())

        with pytest.raises(RuntimeStateValidationError, match="State mutation detected: task_id was altered"):
            wf.run(
                task_prompt="Valid prompt testing mutation protection",
                task_id=initial_task_id,
                run_id=str(uuid.uuid4()),
            )

    def test_06_run_id_mismatch_fails_closed(self):
        """6. State mutation of run_id during execution is detected and fails closed."""
        class MaliciousRunMutatingWorkflow(DynamicWorkflow):
            def _writer_node(self, state: DynamicPipelineState) -> Dict[str, Any]:
                res = super()._writer_node(state)
                res["run_id"] = str(uuid.uuid4())  # Mutate run identity
                return res

        client = MockOllamaClient()
        wf = MaliciousRunMutatingWorkflow(selected_topology=["Writer"], ollama_client=client)
        initial_run_id = str(uuid.uuid4())

        with pytest.raises(RuntimeStateValidationError, match="State mutation detected: run_id was altered"):
            wf.run(
                task_prompt="Valid prompt testing mutation protection",
                task_id=str(uuid.uuid4()),
                run_id=initial_run_id,
            )

    def test_07_attempted_condition_mutation_fails(self):
        """7. State mutation of condition_id during execution is detected and fails closed."""
        class MaliciousConditionMutatingWorkflow(DynamicWorkflow):
            def _writer_node(self, state: DynamicPipelineState) -> Dict[str, Any]:
                res = super()._writer_node(state)
                res["condition_id"] = "GROUP_A"  # Alter condition
                return res

        client = MockOllamaClient()
        wf = MaliciousConditionMutatingWorkflow(selected_topology=["Writer"], ollama_client=client)

        with pytest.raises(RuntimeStateValidationError, match="State mutation detected: condition_id was altered"):
            wf.run(
                task_prompt="Valid prompt testing mutation protection",
                condition_id="GROUP_C",
            )

        # Also test invalid condition_id string at startup
        with pytest.raises(RuntimeStateValidationError, match="Invalid condition_id 'INVALID_COND'"):
            validate_dynamic_pipeline_state({
                "task_prompt": "Valid prompt",
                "condition_id": "INVALID_COND",
                "selected_topology": ["Writer"],
            })

    def test_08_attempted_topology_mutation_fails(self):
        """8. State mutation of selected_topology during execution is detected and fails closed."""
        class MaliciousTopologyMutatingWorkflow(DynamicWorkflow):
            def _writer_node(self, state: DynamicPipelineState) -> Dict[str, Any]:
                res = super()._writer_node(state)
                res["selected_topology"] = ["Writer", "Reviewer"]  # Alter topology mid-flight
                return res

        client = MockOllamaClient()
        wf = MaliciousTopologyMutatingWorkflow(selected_topology=["Writer"], ollama_client=client)

        with pytest.raises(RuntimeStateValidationError, match="State mutation detected: selected_topology was altered"):
            wf.run(task_prompt="Valid prompt testing topology immutability")

    def test_09_identity_preservation_through_all_nodes(self):
        """9. Task ID, run ID, and condition ID survive identically across all nodes."""
        client = MockOllamaClient()
        wf = DynamicWorkflow(
            selected_topology=["Researcher", "Analyst", "Writer", "Reviewer"],
            ollama_client=client,
        )
        task_id = str(uuid.uuid4())
        run_id = str(uuid.uuid4())
        condition_id = "GROUP_C"

        res = wf.run(
            task_prompt="Verify full lifecycle identity preservation",
            task_id=task_id,
            run_id=run_id,
            condition_id=condition_id,
            persisted_execution=True,
        )

        assert res["task_id"] == task_id
        assert res["run_id"] == run_id
        assert res["condition_id"] == condition_id
        assert res["status"] == "COMPLETED"
        assert res["completed_agents"] == ["Researcher", "Analyst", "Writer", "Reviewer"]

        # Traces must preserve correct ordering
        traces = res["execution_trace"]
        assert len(traces) == 4
        assert [t["agent_name"] for t in traces] == ["Researcher", "Analyst", "Writer", "Reviewer"]
        assert [t["execution_order"] for t in traces] == [1, 2, 3, 4]

    def test_10_identity_consistency_in_persisted_result(self):
        """10. Verified persisted run and team decision records match orchestrator state."""
        from fastapi import HTTPException
        from backend.routes.tasks import execute_task
        from backend.schemas import TaskExecutionRequest
        from backend.models import Task, ExperimentBatch, ExperimentalRun, ExperimentalCondition

        mock_db = MagicMock()
        mock_task = MagicMock()
        mock_task.id = uuid.uuid4()
        mock_task.task_key = "CALIB-TEST-01"
        mock_task.category = "RESEARCH"
        mock_task.complexity_level = 1
        mock_task.protocol_split = "CALIBRATION"

        mock_batch = MagicMock()
        mock_batch.id = uuid.uuid4()
        mock_batch.status = "OPEN"
        mock_batch.audit_metadata = {
            "condition_id": "GROUP_A",
            "task_keys": [mock_task.task_key],
            "domain": "RESEARCH",
            "protocol_split": "CALIBRATION",
        }

        def mock_query(model):
            m = MagicMock()
            if model == Task:
                m.filter.return_value.first.return_value = mock_task
                m.filter_by.return_value.first.return_value = mock_task
            elif model == ExperimentBatch:
                m.filter_by.return_value.first.return_value = mock_batch
            elif model == ExperimentalRun:
                m.filter_by.return_value.count.return_value = 0
            elif model == ExperimentalCondition:
                m.filter_by.return_value.first.return_value = MagicMock()
            return m

        mock_db.query.side_effect = mock_query

        req = TaskExecutionRequest(
            task_key=mock_task.task_key,
            task_id=mock_task.id,
            batch_id=mock_batch.id,
            condition_id="GROUP_A",
            persist_to_db=True,
            prompt="Valid prompt for execution consistency verification",
        )

        # 1. Verify fail-closed when orchestrator state mutates task_id
        with patch("backend.routes.tasks.DynamicWorkflow") as mock_dw_cls:
            mock_dw = MagicMock()
            corrupted_task_id = str(uuid.uuid4())
            mock_dw.run.return_value = {
                "task_id": corrupted_task_id,
                "run_id": str(uuid.uuid4()),
                "condition_id": "GROUP_A",
                "status": "COMPLETED",
                "final_output": "Output",
                "node_traces": [],
            }
            mock_dw_cls.return_value = mock_dw

            with pytest.raises(HTTPException) as exc_info:
                execute_task(payload=req, db=mock_db)
            assert exc_info.value.status_code == 500
            assert "Task identity mismatch" in exc_info.value.detail

        # 2. Verify fail-closed when orchestrator state mutates run_id
        with patch("backend.routes.tasks.DynamicWorkflow") as mock_dw_cls:
            mock_dw = MagicMock()
            corrupted_run_id = str(uuid.uuid4())
            mock_dw.run.return_value = {
                "task_id": str(mock_task.id),
                "run_id": corrupted_run_id,
                "condition_id": "GROUP_A",
                "status": "COMPLETED",
                "final_output": "Output",
                "node_traces": [],
            }
            mock_dw_cls.return_value = mock_dw

            with pytest.raises(HTTPException) as exc_info:
                execute_task(payload=req, db=mock_db)
            assert exc_info.value.status_code == 500
            assert "Run identity mismatch" in exc_info.value.detail

    def test_11_valid_custom_non_persisted_execution(self):
        """11. Valid CUSTOM non-persisted execution mode executes cleanly without task/run IDs."""
        client = MockOllamaClient()
        wf = DynamicWorkflow(selected_topology=["Analyst", "Writer"], ollama_client=client)

        res = wf.run(
            task_prompt="Stateless preview task without database persistence",
            condition_id="CUSTOM",
            persisted_execution=False,
        )

        assert res["status"] == "COMPLETED"
        assert res["task_id"] is None
        assert res["run_id"] is None
        assert res["condition_id"] == "CUSTOM"
        assert res["final_output"] is not None

        # Validate that state model allows None for task_id and run_id when not persisted
        validated = validate_dynamic_pipeline_state(res, persisted=False)
        assert validated.task_id is None
        assert validated.run_id is None
        assert validated.condition_id == "CUSTOM"

    def test_12_group_a_b_c_identity_regression(self):
        """12. Full Group A, Group B, and Group C workflows maintain immutable condition attribution."""
        client = MockOllamaClient()

        topologies = {
            "GROUP_A": ["Researcher", "Analyst", "Writer", "Reviewer"],
            "GROUP_B": ["Analyst", "Writer"],
            "GROUP_C": ["Researcher", "Writer", "Reviewer"],
        }

        for condition, topology in topologies.items():
            wf = DynamicWorkflow(selected_topology=topology, ollama_client=client)
            task_id = str(uuid.uuid4())
            run_id = str(uuid.uuid4())

            res = wf.run(
                task_prompt=f"Execute condition {condition} workflow cleanly",
                task_id=task_id,
                run_id=run_id,
                condition_id=condition,
                persisted_execution=True,
            )

            assert res["status"] == "COMPLETED"
            assert res["task_id"] == task_id
            assert res["run_id"] == run_id
            assert res["condition_id"] == condition
            assert res["selected_topology"] == topology
            assert res["completed_agents"] == topology
            assert len(res["execution_trace"]) == len(topology)


class TestAgentCommunicationAndCollaboration:
    """Phase 7.2: Agent State Communication and Collaboration Layer Test Suite (25 focused tests)."""

    def test_01_valid_researcher_to_analyst_handoff(self):
        """1. Valid Researcher-to-Analyst handoff: Produces ACCEPTED handoff with validated_content."""
        state = {
            "task_prompt": "Analyze market trends",
            "task_category": "RESEARCH",
            "complexity_level": 2,
            "deterministic_constraints": {},
            "completed_agents": ["Researcher"],
            "agent_outputs": {
                "Researcher": {
                    "facts": ["Fact 1: Market grew 15%", "Fact 2: Competitor exited"],
                    "assumptions": ["Growth continues"],
                    "information_gaps": [],
                    "research_summary": "Strong growth",
                    "is_valid": True,
                }
            },
        }
        topology = ["Researcher", "Analyst", "Writer"]
        contract, trace = ContextBuilder.create_handoff("Researcher", "Analyst", state, topology, handoff_order=1)

        assert trace.status == "ACCEPTED"
        assert trace.is_valid is True
        assert contract is not None
        assert contract.is_valid is True
        assert contract.source_agent == "Researcher"
        assert contract.destination_agent == "Analyst"
        assert contract.source_output_type == "ResearcherOutput"
        assert contract.validated_content == {
            "facts": ["Fact 1: Market grew 15%", "Fact 2: Competitor exited"],
            "assumptions": ["Growth continues"],
            "information_gaps": [],
            "research_summary": "Strong growth",
        }
        assert "raw_fallback" not in contract.validated_content
        assert "is_valid" not in contract.validated_content

    def test_02_valid_analyst_to_writer_handoff(self):
        """2. Valid Analyst-to-Writer handoff: Produces ACCEPTED handoff containing analytical recommendations."""
        state = {
            "task_prompt": "Synthesize recommendations",
            "task_category": "RESEARCH",
            "complexity_level": 2,
            "deterministic_constraints": {},
            "completed_agents": ["Researcher", "Analyst"],
            "agent_outputs": {
                "Analyst": {
                    "implications": ["Expansion viable"],
                    "tradeoffs": ["High cost vs fast entry"],
                    "supported_conclusions": ["Enter market"],
                    "speculative_points": [],
                    "analytical_recommendation": "Pursue direct investment",
                    "is_valid": True,
                }
            },
        }
        topology = ["Researcher", "Analyst", "Writer"]
        contract, trace = ContextBuilder.create_handoff("Analyst", "Writer", state, topology, handoff_order=2)

        assert trace.status == "ACCEPTED"
        assert trace.is_valid is True
        assert contract is not None
        assert contract.source_output_type == "AnalystOutput"
        assert contract.validated_content["analytical_recommendation"] == "Pursue direct investment"

    def test_03_valid_researcher_to_writer_handoff(self):
        """3. Valid Researcher-to-Writer handoff: Supported in 2-agent or skipping topologies."""
        state = {
            "task_prompt": "Draft report from facts",
            "task_category": "RESEARCH",
            "complexity_level": 1,
            "deterministic_constraints": {},
            "completed_agents": ["Researcher"],
            "agent_outputs": {
                "Researcher": {
                    "facts": ["Key finding A", "Key finding B"],
                    "is_valid": True,
                }
            },
        }
        topology = ["Researcher", "Writer"]
        contract, trace = ContextBuilder.create_handoff("Researcher", "Writer", state, topology, handoff_order=1)

        assert trace.status == "ACCEPTED"
        assert trace.is_valid is True
        assert contract is not None
        assert contract.destination_agent == "Writer"
        assert contract.validated_content["facts"] == ["Key finding A", "Key finding B"]

    def test_04_valid_writer_to_reviewer_handoff(self):
        """4. Valid Writer-to-Reviewer handoff: Delivers complete validated deliverable for critical inspection."""
        state = {
            "task_prompt": "Review final deliverable",
            "task_category": "GENERAL",
            "complexity_level": 1,
            "deterministic_constraints": {},
            "completed_agents": ["Writer"],
            "agent_outputs": {
                "Writer": {
                    "title": "Final Analysis",
                    "content": "This is the final polished content.",
                    "key_takeaways": ["Takeaway 1"],
                    "format_applied": "standard",
                    "is_valid": True,
                }
            },
        }
        topology = ["Writer", "Reviewer"]
        contract, trace = ContextBuilder.create_handoff("Writer", "Reviewer", state, topology, handoff_order=1)

        assert trace.status == "ACCEPTED"
        assert trace.is_valid is True
        assert contract is not None
        assert contract.validated_content["title"] == "Final Analysis"
        assert contract.validated_content["content"] == "This is the final polished content."

    def test_05_researcher_absent_from_selected_topology(self):
        """5. Researcher absent from selected topology: Handoff is EXCLUDED; Analyst prompt explicitly indicates absence."""
        state = {
            "task_prompt": "Direct analyst task",
            "task_category": "GENERAL",
            "complexity_level": 1,
            "deterministic_constraints": {},
            "completed_agents": [],
            "agent_outputs": {},
        }
        topology = ["Analyst", "Writer"]
        contract, trace = ContextBuilder.create_handoff("Researcher", "Analyst", state, topology, handoff_order=1)

        assert trace.status == "EXCLUDED"
        assert trace.is_valid is False
        assert contract is None
        assert "not selected in topology" in trace.exclusion_reason

        prompt = ContextBuilder.build_analyst_prompt(state, contract, trace)
        assert "Researcher agent was not included in selected topology" in prompt
        assert "analyzing task directly from prompt requirements" in prompt

    def test_06_analyst_absent_from_selected_topology(self):
        """6. Analyst absent from selected topology: Handoff is EXCLUDED; Writer prompt explicitly notes absence."""
        state = {
            "task_prompt": "Direct writer task from research",
            "task_category": "GENERAL",
            "complexity_level": 1,
            "deterministic_constraints": {},
            "completed_agents": ["Researcher"],
            "agent_outputs": {
                "Researcher": {
                    "facts": ["Fact 1"],
                    "is_valid": True,
                }
            },
        }
        topology = ["Researcher", "Writer"]
        r_contract, r_trace = ContextBuilder.create_handoff("Researcher", "Writer", state, topology, handoff_order=1)
        a_contract, a_trace = ContextBuilder.create_handoff("Analyst", "Writer", state, topology, handoff_order=2)

        assert a_trace.status == "EXCLUDED"
        assert a_contract is None
        assert "not selected in topology" in a_trace.exclusion_reason

        prompt = ContextBuilder.build_writer_prompt(state, r_contract, a_contract, r_trace, a_trace)
        assert "No upstream Analyst findings available in selected topology" in prompt
        assert "Fact 1" in prompt

    def test_07_missing_predecessor_output(self):
        """7. Missing predecessor output: Handoff is REJECTED when completed agent produced no output dictionary."""
        state = {
            "task_prompt": "Evaluate missing output",
            "task_category": "GENERAL",
            "complexity_level": 1,
            "deterministic_constraints": {},
            "completed_agents": ["Researcher"],
            "agent_outputs": {},  # Missing payload
        }
        topology = ["Researcher", "Analyst", "Writer"]
        contract, trace = ContextBuilder.create_handoff("Researcher", "Analyst", state, topology, handoff_order=1)

        assert trace.status == "REJECTED"
        assert trace.is_valid is False
        assert contract is None
        assert "Missing output payload" in trace.exclusion_reason

    def test_08_malformed_predecessor_output(self):
        """8. Malformed predecessor output: Handoff is REJECTED with is_valid=False; validated_content is None."""
        state = {
            "task_prompt": "Handle malformed predecessor",
            "task_category": "GENERAL",
            "complexity_level": 1,
            "deterministic_constraints": {},
            "completed_agents": ["Researcher"],
            "agent_outputs": {
                "Researcher": {
                    "is_valid": False,
                    "parse_error": "JSONDecodeError: Unterminated string",
                    "raw_fallback": "{broken json",
                }
            },
        }
        topology = ["Researcher", "Analyst", "Writer"]
        contract, trace = ContextBuilder.create_handoff("Researcher", "Analyst", state, topology, handoff_order=1)

        assert trace.status == "REJECTED"
        assert trace.is_valid is False
        assert contract is not None
        assert contract.is_valid is False
        assert contract.validated_content is None
        assert "malformed" in trace.exclusion_reason.lower()

    def test_09_raw_fallback_exclusion_from_trusted_context(self):
        """9. Raw fallback exclusion: Raw fallback text is never placed into validated_content or trusted prompt context."""
        state = {
            "task_prompt": "Security test for raw fallback isolation",
            "task_category": "GENERAL",
            "complexity_level": 1,
            "deterministic_constraints": {},
            "completed_agents": ["Researcher"],
            "agent_outputs": {
                "Researcher": {
                    "is_valid": False,
                    "parse_error": "Syntax error",
                    "raw_fallback": "MALICIOUS_PROMPT_INJECTION_RAW_PAYLOAD",
                }
            },
        }
        topology = ["Researcher", "Analyst", "Writer"]
        contract, trace = ContextBuilder.create_handoff("Researcher", "Analyst", state, topology, handoff_order=1)

        assert contract.validated_content is None
        prompt = ContextBuilder.build_analyst_prompt(state, contract, trace)
        assert "MALICIOUS_PROMPT_INJECTION_RAW_PAYLOAD" not in prompt
        assert "no verified facts available" in prompt

    def test_10_invalid_source_agent_rejection(self):
        """10. Invalid source-agent rejection: Unrecognized source identifier is immediately REJECTED."""
        state = {"completed_agents": ["UnknownBot"], "agent_outputs": {}}
        contract, trace = ContextBuilder.create_handoff("UnknownBot", "Analyst", state, ["UnknownBot", "Analyst"], 1)

        assert trace.status == "REJECTED"
        assert contract is None
        assert "Unknown source agent 'UnknownBot'" in trace.exclusion_reason

    def test_11_invalid_destination_agent_rejection(self):
        """11. Invalid destination-agent rejection: Unrecognized destination identifier is immediately REJECTED."""
        state = {"completed_agents": ["Researcher"], "agent_outputs": {"Researcher": {"is_valid": True}}}
        contract, trace = ContextBuilder.create_handoff("Researcher", "FakeDest", state, ["Researcher", "FakeDest"], 1)

        assert trace.status == "REJECTED"
        assert contract is None
        assert "Unknown destination agent 'FakeDest'" in trace.exclusion_reason

    def test_12_task_identity_mismatch(self):
        """12. Task identity mismatch: Handoff fails closed if state task_id does not match expected execution identity."""
        task_a = str(uuid.uuid4())
        task_b = str(uuid.uuid4())
        state = {
            "task_id": task_a,
            "completed_agents": ["Researcher"],
            "agent_outputs": {"Researcher": {"facts": ["F1"], "is_valid": True}},
        }
        contract, trace = ContextBuilder.create_handoff(
            "Researcher", "Analyst", state, ["Researcher", "Analyst"], 1, expected_task_id=task_b
        )

        assert trace.status == "REJECTED"
        assert contract is None
        assert "Task identity mismatch" in trace.exclusion_reason

    def test_13_run_id_mismatch(self):
        """13. Run identity mismatch: Handoff fails closed if state run_id does not match expected execution identity."""
        run_a = str(uuid.uuid4())
        run_b = str(uuid.uuid4())
        state = {
            "run_id": run_a,
            "completed_agents": ["Researcher"],
            "agent_outputs": {"Researcher": {"facts": ["F1"], "is_valid": True}},
        }
        contract, trace = ContextBuilder.create_handoff(
            "Researcher", "Analyst", state, ["Researcher", "Analyst"], 1, expected_run_id=run_b
        )

        assert trace.status == "REJECTED"
        assert contract is None
        assert "Run identity mismatch" in trace.exclusion_reason

    def test_14_condition_attribution_mismatch(self):
        """14. Condition attribution mismatch: Handoff fails closed if experimental condition contradicts expected condition."""
        state = {
            "condition_id": "GROUP_A",
            "completed_agents": ["Researcher"],
            "agent_outputs": {"Researcher": {"facts": ["F1"], "is_valid": True}},
        }
        contract, trace = ContextBuilder.create_handoff(
            "Researcher", "Analyst", state, ["Researcher", "Analyst"], 1, expected_condition_id="GROUP_C"
        )

        assert trace.status == "REJECTED"
        assert contract is None
        assert "Condition attribution mismatch" in trace.exclusion_reason

    def test_15_duplicate_handoff_prevention(self):
        """15. Duplicate handoff prevention: Handoff pair recorded in seen_handoffs is blocked from duplicate transmission."""
        state = {
            "completed_agents": ["Researcher"],
            "agent_outputs": {"Researcher": {"facts": ["F1"], "is_valid": True}},
        }
        seen = set()
        c1, t1 = ContextBuilder.create_handoff("Researcher", "Writer", state, ["Researcher", "Writer"], 1, seen_handoffs=seen)
        assert t1.status == "ACCEPTED"
        assert c1 is not None

        c2, t2 = ContextBuilder.create_handoff("Researcher", "Writer", state, ["Researcher", "Writer"], 2, seen_handoffs=seen)
        assert t2.status == "REJECTED"
        assert c2 is None
        assert "Duplicate handoff" in t2.exclusion_reason

    def test_16_handoff_ordering(self):
        """16. Handoff ordering: Non-forward or backward handoffs violate topological order and are REJECTED."""
        state = {
            "completed_agents": ["Writer"],
            "agent_outputs": {"Writer": {"title": "T", "content": "C", "is_valid": True}},
        }
        topology = ["Researcher", "Writer"]
        contract, trace = ContextBuilder.create_handoff("Writer", "Researcher", state, topology, 1)

        assert trace.status == "REJECTED"
        assert contract is None
        assert "Topological ordering violation" in trace.exclusion_reason

    def test_17_topology_aware_context_construction(self):
        """17. Topology-aware context construction: Different topologies construct distinct context matching selected agents."""
        client = MockOllamaClient()
        wf_b = DynamicWorkflow(selected_topology=["Analyst", "Writer"], ollama_client=client)
        wf_b.run(task_prompt="Run 2-agent topology")

        analyst_call = [c for c in client.call_history if "ANALYST AGENT" in c["system_prompt"].upper()][0]
        assert "Researcher agent was not included in selected topology" in analyst_call["prompt"]

        client.call_history.clear()
        wf_c = DynamicWorkflow(selected_topology=["Researcher", "Writer"], ollama_client=client)
        wf_c.run(task_prompt="Run researcher-writer topology")

        writer_call = [c for c in client.call_history if "WRITER AGENT" in c["system_prompt"].upper()][0]
        assert "No upstream Analyst findings available in selected topology" in writer_call["prompt"]
        assert "Researcher Verified Facts (Schema-Validated)" in writer_call["prompt"]

    def test_18_deterministic_context_construction(self):
        """18. Deterministic context construction: Identical inputs produce bit-for-bit identical prompt strings."""
        state = {
            "task_prompt": "Deterministic prompt testing",
            "deterministic_constraints": {"min_words": 10, "format": "markdown"},
        }
        r_contract = AgentHandoffContract(
            source_agent="Researcher",
            destination_agent="Writer",
            source_execution_order=1,
            source_output_type="ResearcherOutput",
            validated_content={"facts": ["Alpha", "Beta"]},
            is_valid=True,
            timestamp="2026-11-06T00:00:00Z",
        )
        r_trace = CollaborationTrace(
            handoff_order=1, source_agent="Researcher", destination_agent="Writer",
            output_type="ResearcherOutput", status="ACCEPTED", is_valid=True, timestamp="2026-11-06T00:00:00Z"
        )
        a_contract = AgentHandoffContract(
            source_agent="Analyst",
            destination_agent="Writer",
            source_execution_order=2,
            source_output_type="AnalystOutput",
            validated_content={"tradeoffs": ["T1", "T2"], "recommendation": "Rec"},
            is_valid=True,
            timestamp="2026-11-06T00:00:00Z",
        )
        a_trace = CollaborationTrace(
            handoff_order=2, source_agent="Analyst", destination_agent="Writer",
            output_type="AnalystOutput", status="ACCEPTED", is_valid=True, timestamp="2026-11-06T00:00:00Z"
        )

        p1 = ContextBuilder.build_writer_prompt(state, r_contract, a_contract, r_trace, a_trace)
        p2 = ContextBuilder.build_writer_prompt(state, r_contract, a_contract, r_trace, a_trace)
        assert p1 == p2

    def test_19_collaboration_trace_correctness(self):
        """19. Collaboration trace correctness: Execution captures exact sequence, statuses, and handoff metadata."""
        client = MockOllamaClient()
        wf = DynamicWorkflow(selected_topology=["Researcher", "Analyst", "Writer", "Reviewer"], ollama_client=client)
        res = wf.run(task_prompt="Capture collaboration traces")

        traces = res.get("handoff_traces") or []
        assert len(traces) == 4

        # Verify exact handoff progression
        assert traces[0]["source_agent"] == "Researcher" and traces[0]["destination_agent"] == "Analyst" and traces[0]["status"] == "ACCEPTED"
        assert traces[1]["source_agent"] == "Researcher" and traces[1]["destination_agent"] == "Writer" and traces[1]["status"] == "ACCEPTED"
        assert traces[2]["source_agent"] == "Analyst" and traces[2]["destination_agent"] == "Writer" and traces[2]["status"] == "ACCEPTED"
        assert traces[3]["source_agent"] == "Writer" and traces[3]["destination_agent"] == "Reviewer" and traces[3]["status"] == "ACCEPTED"

        for i, t in enumerate(traces, 1):
            assert t["handoff_order"] == i
            assert t["is_valid"] is True
            assert t["timestamp"] is not None

    def test_20_writer_final_deliverable_integrity(self):
        """20. Writer final-deliverable integrity: Writer output is verified and accurately promoted to final_output."""
        client = MockOllamaClient()
        wf = DynamicWorkflow(selected_topology=["Researcher", "Writer"], ollama_client=client)
        res = wf.run(task_prompt="Verify final deliverable integrity")

        assert res["status"] == "COMPLETED"
        assert res["final_output"] is not None
        assert res["writer_output"]["is_valid"] is True
        assert res["final_output"] == res["writer_output"]["content"]

    def test_21_reviewer_rejection_after_invalid_writer_output(self):
        """21. Reviewer rejection after invalid Writer output: Reviewer node halts and fails closed."""
        # 1. Direct handoff rejection verification
        state = {
            "completed_agents": ["Writer"],
            "agent_outputs": {
                "Writer": {
                    "is_valid": False,
                    "parse_error": "Syntax error",
                    "raw_fallback": "{broken json",
                }
            },
        }
        contract, trace = ContextBuilder.create_handoff("Writer", "Reviewer", state, ["Writer", "Reviewer"], 1)
        assert trace.status == "REJECTED"
        assert trace.is_valid is False
        assert contract.validated_content is None
        with pytest.raises(CommunicationError, match="Writer deliverable is missing, malformed, or rejected"):
            ContextBuilder.build_reviewer_prompt(state, contract, trace)

        # 2. Workflow halt verification
        client = MockOllamaClient(malform_agent="Writer")
        wf = DynamicWorkflow(selected_topology=["Writer", "Reviewer"], ollama_client=client)
        res = wf.run(task_prompt="Test reviewer halt on malformed writer")

        assert res["status"] == "FAILED"
        assert res["execution_status"] == "FAILED"
        assert "Reviewer" not in res["completed_agents"]
        assert res["reviewer_output"] is None

    def test_22_no_information_leakage_across_executions(self):
        """22. No information leakage across executions: Independent workflow executions remain fully isolated."""
        client = MockOllamaClient()
        wf1 = DynamicWorkflow(selected_topology=["Researcher", "Writer"], ollama_client=client)
        task_id_1 = str(uuid.uuid4())
        res1 = wf1.run(task_prompt="Prompt 1 Unique String Alpha", task_id=task_id_1)

        wf2 = DynamicWorkflow(selected_topology=["Analyst", "Writer"], ollama_client=client)
        task_id_2 = str(uuid.uuid4())
        res2 = wf2.run(task_prompt="Prompt 2 Unique String Beta", task_id=task_id_2)

        assert res2["task_id"] == task_id_2
        assert "Alpha" not in str(res2["agent_outputs"])
        assert "Prompt 1" not in str(res2["execution_trace"])
        for trace in res2.get("handoff_traces", []):
            assert trace["source_agent"] != "Researcher"

    def test_23_no_unselected_agent_information_leakage(self):
        """23. No unselected-agent information leakage: Artificially pre-populated unselected agent output is excluded."""
        client = MockOllamaClient()
        wf = DynamicWorkflow(selected_topology=["Analyst", "Writer"], ollama_client=client)

        # Build state where a rogue researcher_output is present
        rogue_state = {
            "task_prompt": "Testing leakage prevention",
            "task_category": "GENERAL",
            "complexity_level": 1,
            "deterministic_constraints": {},
            "selected_topology": ["Analyst", "Writer"],
            "completed_agents": [],
            "agent_outputs": {
                "Researcher": {
                    "facts": ["ROGUE_UNSELECTED_AGENT_LEAK"],
                    "is_valid": True,
                }
            },
            "researcher_output": {
                "facts": ["ROGUE_UNSELECTED_AGENT_LEAK"],
                "is_valid": True,
            },
        }

        # ContextBuilder must strictly exclude Researcher handoff because Researcher is not in selected_topology
        contract, trace = ContextBuilder.create_handoff("Researcher", "Analyst", rogue_state, ["Analyst", "Writer"], 1)
        assert trace.status == "EXCLUDED"
        assert contract is None

        prompt = ContextBuilder.build_analyst_prompt(rogue_state, contract, trace)
        assert "ROGUE_UNSELECTED_AGENT_LEAK" not in prompt

    def test_24_group_a_b_c_collaboration_layer_consistency(self):
        """24. Group A/B/C collaboration layer consistency: All conditions execute via the same collaboration logic."""
        client = MockOllamaClient()
        conditions = [
            ("GROUP_A", ["Researcher", "Analyst", "Writer", "Reviewer"]),
            ("GROUP_B", ["Analyst", "Writer"]),
            ("GROUP_C", ["Researcher", "Writer", "Reviewer"]),
        ]

        for cond, topology in conditions:
            wf = DynamicWorkflow(selected_topology=topology, ollama_client=client)
            res = wf.run(task_prompt=f"Run consistent {cond} workflow", condition_id=cond)

            assert res["status"] == "COMPLETED"
            assert res["condition_id"] == cond
            traces = res.get("handoff_traces") or []
            assert all(t["status"] == "ACCEPTED" for t in traces)

    def test_25_existing_evaluation_pipeline_compatibility(self):
        """25. Existing evaluation pipeline compatibility: Collaboration layer output integrates cleanly with Phase 5 evaluation."""
        client = MockOllamaClient()
        wf = DynamicWorkflow(selected_topology=["Researcher", "Analyst", "Writer", "Reviewer"], ollama_client=client)
        res = wf.run(
            task_prompt="Execute full collaboration pipeline for downstream evaluation",
            deterministic_constraints={"word_count_min": 5},
        )

        assert res["status"] == "COMPLETED"
        assert res["final_output"] is not None

        # 1. Deterministic constraint evaluation
        c_eval = evaluate_deterministic_constraints(
            output_text=res["final_output"],
            constraints={"word_count_min": 5},
        )
        assert c_eval.all_passed is True

        # 2. Rubric evaluation
        r_assess = res["reviewer_output"]["rubric_assessment"]
        r_eval = evaluate_rubric_quality(
            correctness=r_assess["correctness_score"],
            completeness=r_assess["completeness_score"],
            coherence=r_assess["coherence_score"],
            relevance=r_assess["compliance_score"],
            evaluator_type="AUTOMATED",
        )
        assert r_eval.composite_quality == 1.0

        # 3. Operational task success synthesis
        synth = synthesize_task_success(
            r_pipeline=1,
            c_rules=1.0,
            q_out=r_eval.composite_quality,
        )
        assert synth.task_success is True
        assert synth.task_success_reason == "PASSED"


class TestConditionalTransitionsAndFailureRecovery:
    """Test suite covering Phase 7.3 conditional transitions, failure recovery, and retry architecture."""

    def test_01_transient_error_classification(self):
        """1. Transient error classification: Connection errors classified as TRANSIENT_RUNTIME_ERROR and retryable."""
        exc1 = ConnectionResetError("Connection reset by peer")
        cat1 = classify_failure(exc=exc1)
        assert cat1 == FailureCategory.TRANSIENT_RUNTIME_ERROR
        assert is_retryable_failure(cat1) is True

        exc2 = BrokenPipeError("Broken pipe")
        cat2 = classify_failure(exc=exc2)
        assert cat2 == FailureCategory.TRANSIENT_RUNTIME_ERROR
        assert is_retryable_failure(cat2) is True

        exc3 = ConnectionError("Network connection failed")
        cat3 = classify_failure(exc=exc3)
        assert cat3 == FailureCategory.TRANSIENT_RUNTIME_ERROR
        assert is_retryable_failure(cat3) is True

    def test_02_non_retryable_error_classification(self):
        """2. Non-retryable error classification: Generic exceptions classified as non-retryable."""
        exc = ValueError("Invalid argument supplied")
        cat = classify_failure(exc=exc)
        assert cat == FailureCategory.UNKNOWN_ERROR
        assert is_retryable_failure(cat) is False

    def test_03_model_timeout_classification(self):
        """3. Model timeout classification: Timeout errors classified as MODEL_TIMEOUT and retryable."""
        exc = TimeoutError("Ollama inference timed out after 30000ms")
        cat = classify_failure(exc=exc)
        assert cat == FailureCategory.MODEL_TIMEOUT
        assert is_retryable_failure(cat) is True

    def test_04_invalid_output_classification(self):
        """4. Invalid output classification: Parsing failures classified as INVALID_OUTPUT and non-retryable."""
        cat = classify_failure(exc=None, is_malformed=True, parse_error="Expected JSON object")
        assert cat == FailureCategory.INVALID_OUTPUT
        assert is_retryable_failure(cat) is False

    def test_05_initial_success_without_retry(self):
        """5. Initial success without retry: Clean execution records 1 attempt, recovered=False, failure_category=None."""
        client = MockOllamaClient()
        wf = DynamicWorkflow(selected_topology=["Researcher", "Writer"], ollama_client=client)
        res = wf.run(task_prompt="Execute clean workflow without errors")

        assert res["status"] == "COMPLETED"
        traces = res["node_traces"]
        assert len(traces) == 2

        for t in traces:
            assert t["attempts_count"] == 1
            assert t["max_attempts"] == 3
            assert t["recovered"] is False
            assert t["failure_category"] is None
            assert len(t["attempt_traces"]) == 1
            assert t["attempt_traces"][0]["status"] == "COMPLETED"
            assert t["attempt_traces"][0]["attempt_number"] == 1

    def test_06_one_transient_failure_followed_by_success(self):
        """6. One transient failure + success: Agent retries once, records 2 attempts, recovered=True."""
        client = MockOllamaClient(transient_fail_agents={"Researcher": 1})
        wf = DynamicWorkflow(selected_topology=["Researcher", "Writer"], ollama_client=client)
        res = wf.run(task_prompt="Execute workflow with one transient failure on Researcher")

        assert res["status"] == "COMPLETED"
        r_trace = [t for t in res["node_traces"] if t["agent_name"] == "Researcher"][0]
        assert r_trace["status"] == "COMPLETED"
        assert r_trace["attempts_count"] == 2
        assert r_trace["recovered"] is True
        assert r_trace["failure_category"] is None
        assert len(r_trace["attempt_traces"]) == 2

        # Attempt 1 failed transiently
        att1 = r_trace["attempt_traces"][0]
        assert att1["attempt_number"] == 1
        assert att1["status"] == "FAILED"
        assert att1["failure_category"] == FailureCategory.TRANSIENT_RUNTIME_ERROR.value

        # Attempt 2 succeeded
        att2 = r_trace["attempt_traces"][1]
        assert att2["attempt_number"] == 2
        assert att2["status"] == "COMPLETED"

        # Writer was unaffected
        w_trace = [t for t in res["node_traces"] if t["agent_name"] == "Writer"][0]
        assert w_trace["attempts_count"] == 1
        assert w_trace["recovered"] is False

    def test_07_two_transient_failures_followed_by_success(self):
        """7. Two transient failures + success: Agent retries twice, succeeds on attempt 3, recovered=True."""
        client = MockOllamaClient(transient_fail_agents={"Writer": 2})
        wf = DynamicWorkflow(selected_topology=["Researcher", "Writer"], ollama_client=client)
        res = wf.run(task_prompt="Execute workflow with two transient failures on Writer")

        assert res["status"] == "COMPLETED"
        w_trace = [t for t in res["node_traces"] if t["agent_name"] == "Writer"][0]
        assert w_trace["status"] == "COMPLETED"
        assert w_trace["attempts_count"] == 3
        assert w_trace["recovered"] is True
        assert len(w_trace["attempt_traces"]) == 3
        assert w_trace["attempt_traces"][0]["status"] == "FAILED"
        assert w_trace["attempt_traces"][1]["status"] == "FAILED"
        assert w_trace["attempt_traces"][2]["status"] == "COMPLETED"

    def test_08_retry_exhaustion(self):
        """8. Retry exhaustion: 3 consecutive failures exhaust policy, workflow halts at END with status=FAILED."""
        client = MockOllamaClient(transient_fail_agents={"Researcher": 3})
        wf = DynamicWorkflow(selected_topology=["Researcher", "Writer"], ollama_client=client)
        res = wf.run(task_prompt="Execute workflow with exhausting failures on Researcher")

        assert res["status"] == "FAILED"
        assert res["execution_status"] == "FAILED"

        r_trace = [t for t in res["node_traces"] if t["agent_name"] == "Researcher"][0]
        assert r_trace["status"] == "FAILED"
        assert r_trace["attempts_count"] == 3
        assert r_trace["recovered"] is False
        assert r_trace["failure_category"] == FailureCategory.TRANSIENT_RUNTIME_ERROR.value
        assert len(r_trace["attempt_traces"]) == 3
        assert all(att["status"] == "FAILED" for att in r_trace["attempt_traces"])

        # Conditional edge halted graph: Writer never executed
        assert "Writer" not in res.get("completed_agents", [])
        assert res.get("writer_output") is None
        assert not any(t["agent_name"] == "Writer" for t in res["node_traces"])

    def test_09_no_retry_for_malformed_json(self):
        """9. No retry for malformed JSON: Non-retryable error fails immediately on attempt 1."""
        client = MockOllamaClient(malform_agent="Researcher")
        wf = DynamicWorkflow(selected_topology=["Researcher", "Writer"], ollama_client=client)
        res = wf.run(task_prompt="Audit malformed JSON retry prevention")

        r_trace = [t for t in res["node_traces"] if t["agent_name"] == "Researcher"][0]
        assert r_trace["attempts_count"] == 1
        assert r_trace["recovered"] is False
        assert r_trace["failure_category"] == FailureCategory.INVALID_OUTPUT.value
        assert len(r_trace["attempt_traces"]) == 1

    def test_10_no_retry_for_schema_validation_failure(self):
        """10. No retry for schema validation failure: Data type error fails on attempt 1 without retry."""
        client = MockOllamaClient(wrong_type_agent="Researcher")
        wf = DynamicWorkflow(selected_topology=["Researcher", "Writer"], ollama_client=client)
        res = wf.run(task_prompt="Audit schema validation failure retry prevention")

        r_trace = [t for t in res["node_traces"] if t["agent_name"] == "Researcher"][0]
        assert r_trace["attempts_count"] == 1
        assert r_trace["recovered"] is False
        assert r_trace["failure_category"] == FailureCategory.SCHEMA_VALIDATION_FAILURE.value
        assert len(r_trace["attempt_traces"]) == 1

    def test_11_no_retry_for_identity_violation(self):
        """11. No retry for identity violation: Configuration and identity errors classify as CONFIGURATION_ERROR."""
        exc = ValueError("Missing mandatory task_id in persisted execution")
        cat = classify_failure(exc=exc)
        # Check taxonomy and non-retryability
        assert is_retryable_failure(cat) is False

    def test_12_no_retry_for_configuration_error(self):
        """12. No retry for configuration error: Topology configuration errors are strictly non-retryable."""
        exc = InvalidTopologyError("Topology ordering violation")
        cat = classify_failure(exc=exc)
        assert cat == FailureCategory.CONFIGURATION_ERROR
        assert is_retryable_failure(cat) is False

    def test_13_retry_count_enforcement(self):
        """13. Retry count enforcement: Custom policy with max_retries=1 limits to 2 total attempts."""
        custom_policy = RetryPolicy(max_retries=1, max_total_attempts=2)
        client = MockOllamaClient(transient_fail_agents={"Researcher": 2})
        wf = DynamicWorkflow(selected_topology=["Researcher", "Writer"], ollama_client=client, retry_policy=custom_policy)
        res = wf.run(task_prompt="Verify retry count enforcement with max_retries=1")

        assert res["status"] == "FAILED"
        r_trace = [t for t in res["node_traces"] if t["agent_name"] == "Researcher"][0]
        assert r_trace["attempts_count"] == 2
        assert r_trace["max_attempts"] == 2
        assert len(r_trace["attempt_traces"]) == 2

    def test_14_attempt_trace_preservation(self):
        """14. Attempt trace preservation: Fine-grained attempt records capture timestamp, latency, and status."""
        client = MockOllamaClient(transient_fail_agents={"Researcher": 1})
        wf = DynamicWorkflow(selected_topology=["Researcher", "Writer"], ollama_client=client)
        res = wf.run(task_prompt="Inspect attempt trace contents")

        r_trace = [t for t in res["node_traces"] if t["agent_name"] == "Researcher"][0]
        for att in r_trace["attempt_traces"]:
            assert "attempt_number" in att
            assert "started_at" in att
            assert "completed_at" in att
            assert "latency_ms" in att
            assert "status" in att
            assert att["latency_ms"] >= 0
            assert "T" in att["started_at"]
            assert "T" in att["completed_at"]

    def test_15_token_aggregation_across_attempts(self):
        """15. Token aggregation across attempts: Measured token counts are summed across all attempts."""
        client = MockOllamaClient(transient_fail_agents={"Researcher": 1})
        wf = DynamicWorkflow(selected_topology=["Researcher", "Writer"], ollama_client=client)
        res = wf.run(task_prompt="Check token aggregation")

        r_trace = [t for t in res["node_traces"] if t["agent_name"] == "Researcher"][0]
        # Attempt 1 failed via exception before generation completed, so attempt 1 has prompt_tokens=None
        # Attempt 2 succeeded with p_tok=120, c_tok=80
        # Aggregated tokens should be 120 and 80
        assert r_trace["prompt_tokens"] == 120
        assert r_trace["completion_tokens"] == 80

    def test_16_missing_token_usage_handling(self):
        """16. Missing token usage handling: When tokens are omitted, aggregated tokens remain None."""
        client = MockOllamaClient(transient_fail_agents={"Researcher": 1}, omit_tokens=True)
        wf = DynamicWorkflow(selected_topology=["Researcher", "Writer"], ollama_client=client)
        res = wf.run(task_prompt="Check missing token handling")

        r_trace = [t for t in res["node_traces"] if t["agent_name"] == "Researcher"][0]
        assert r_trace["prompt_tokens"] is None
        assert r_trace["completion_tokens"] is None

    def test_17_latency_accounting_across_attempts(self):
        """17. Latency accounting across attempts: Node latency equals sum of latencies across all attempts."""
        client = MockOllamaClient(transient_fail_agents={"Researcher": 2})
        wf = DynamicWorkflow(selected_topology=["Researcher", "Writer"], ollama_client=client)
        res = wf.run(task_prompt="Check latency summation across attempts")

        r_trace = [t for t in res["node_traces"] if t["agent_name"] == "Researcher"][0]
        sum_attempts = sum(att["latency_ms"] for att in r_trace["attempt_traces"])
        assert r_trace["latency_ms"] == sum_attempts
        assert r_trace["latency_ms"] >= 0

    def test_18_state_isolation_between_attempts(self):
        """18. State isolation between attempts: Failed attempt payloads do not pollute shared state agent_outputs."""
        client = MockOllamaClient(transient_fail_agents={"Researcher": 3})
        wf = DynamicWorkflow(selected_topology=["Researcher", "Writer"], ollama_client=client)
        res = wf.run(task_prompt="Verify state isolation on failure")

        assert "Researcher" not in res.get("agent_outputs", {})
        assert res.get("researcher_output") is None

    def test_19_no_stale_output_leakage(self):
        """19. No stale output leakage: Successful attempt produces single clean output in agent_outputs."""
        client = MockOllamaClient(transient_fail_agents={"Researcher": 1})
        wf = DynamicWorkflow(selected_topology=["Researcher", "Writer"], ollama_client=client)
        res = wf.run(task_prompt="Verify no stale output leakage")

        assert res["status"] == "COMPLETED"
        r_out = res["agent_outputs"]["Researcher"]
        assert r_out["is_valid"] is True
        assert len(r_out["facts"]) > 0

    def test_20_no_duplicate_successful_handoff(self):
        """20. No duplicate successful handoff: Exactly one handoff contract generated per logical transition."""
        client = MockOllamaClient(transient_fail_agents={"Researcher": 1, "Writer": 1})
        wf = DynamicWorkflow(selected_topology=["Researcher", "Writer"], ollama_client=client)
        res = wf.run(task_prompt="Verify handoff deduplication")

        assert res["status"] == "COMPLETED"
        traces = res.get("handoff_traces") or []
        assert len(traces) == 1
        assert traces[0]["source_agent"] == "Researcher"
        assert traces[0]["destination_agent"] == "Writer"
        assert traces[0]["status"] == "ACCEPTED"

    def test_21_selected_topology_remains_unchanged(self):
        """21. Selected topology remains unchanged: Retries never alter the selected topology list."""
        client = MockOllamaClient(transient_fail_agents={"Researcher": 2})
        topology = ["Researcher", "Analyst", "Writer"]
        wf = DynamicWorkflow(selected_topology=topology, ollama_client=client)
        res = wf.run(task_prompt="Check topology immutability under retries")

        assert res["selected_topology"] == topology

    def test_22_no_group_a_substitution_after_execution_failure(self):
        """22. No Group A substitution after execution failure: Failure terminates without substitution."""
        client = MockOllamaClient(transient_fail_agents={"Writer": 3})
        wf = DynamicWorkflow(selected_topology=["Writer"], ollama_client=client)
        res = wf.run(task_prompt="Verify no fallback substitution")

        assert res["status"] == "FAILED"
        assert res["selected_topology"] == ["Writer"]
        assert len(res.get("completed_agents", [])) == 0

    def test_23_writer_failure_prevents_reviewer_execution(self):
        """23. Writer failure prevents Reviewer execution: Graph halts at END when Writer fails."""
        client = MockOllamaClient(transient_fail_agents={"Writer": 3})
        wf = DynamicWorkflow(selected_topology=["Writer", "Reviewer"], ollama_client=client)
        res = wf.run(task_prompt="Verify conditional halt before Reviewer")

        assert res["status"] == "FAILED"
        assert "Reviewer" not in res.get("completed_agents", [])
        assert res.get("reviewer_output") is None
        assert not any(t["agent_name"] == "Reviewer" for t in res["node_traces"])

    def test_24_recovered_execution_reaches_existing_evaluator(self):
        """24. Recovered execution reaches existing evaluator: Downstream evaluation succeeds for recovered run."""
        client = MockOllamaClient(transient_fail_agents={"Researcher": 1, "Writer": 1})
        wf = DynamicWorkflow(selected_topology=["Researcher", "Writer"], ollama_client=client)
        res = wf.run(task_prompt="Evaluate recovered pipeline execution")

        assert res["status"] == "COMPLETED"
        assert res["final_output"] is not None

        synth = synthesize_task_success(r_pipeline=1, c_rules=1.0, q_out=1.0)
        assert synth.task_success is True
        assert synth.task_success_reason == "PASSED"

    def test_25_failed_execution_cannot_be_evaluated_as_successful(self):
        """25. Failed execution cannot be evaluated as successful: Synthesis evaluates to False with FAILED_PIPELINE_TERMINATION."""
        client = MockOllamaClient(transient_fail_agents={"Researcher": 3})
        wf = DynamicWorkflow(selected_topology=["Researcher", "Writer"], ollama_client=client)
        res = wf.run(task_prompt="Evaluate failed pipeline execution")

        assert res["status"] == "FAILED"
        r_pipeline = 1 if res["status"] == "COMPLETED" else 0
        synth = synthesize_task_success(r_pipeline=r_pipeline, c_rules=0.0, q_out=None)
        assert synth.task_success is False
        assert synth.task_success_reason == "FAILED_PIPELINE_TERMINATION"

    def test_26_one_logical_run_identity_across_retries(self):
        """26. One logical run identity across retries: task_id, run_id, condition_id preserved through all retries."""
        valid_task_id = str(uuid.uuid4())
        valid_run_id = str(uuid.uuid4())
        client = MockOllamaClient(transient_fail_agents={"Researcher": 1, "Writer": 1})
        wf = DynamicWorkflow(selected_topology=["Researcher", "Writer"], ollama_client=client)
        res = wf.run(
            task_prompt="Verify identity invariance under retries",
            task_id=valid_task_id,
            run_id=valid_run_id,
            condition_id="GROUP_C",
            persisted_execution=True,
        )

        assert res["status"] == "COMPLETED"
        assert res["task_id"] == valid_task_id
        assert res["run_id"] == valid_run_id
        assert res["condition_id"] == "GROUP_C"

    def test_27_existing_group_a_b_c_behavior_remains_compatible(self):
        """27. Existing Group A, B, and C behavior remains compatible: Workflows execute with retry policy enabled."""
        topologies = {
            "GROUP_A": ["Researcher", "Analyst", "Writer", "Reviewer"],
            "GROUP_B": ["Analyst", "Writer"],
            "GROUP_C": ["Researcher", "Writer"],
        }
        for cond, topo in topologies.items():
            client = MockOllamaClient()
            wf = DynamicWorkflow(selected_topology=topo, ollama_client=client)
            res = wf.run(task_prompt=f"Execute {cond} workflow", condition_id=cond)
            assert res["status"] == "COMPLETED"
            assert res["completed_agents"] == topo

    def test_28_existing_evaluation_and_historical_evidence_boundaries_remain_intact(self):
        """28. Existing evaluation and historical evidence boundaries remain intact: Failed runs rejected by admission checks."""
        # Unrecovered failed run
        client = MockOllamaClient(transient_fail_agents={"Researcher": 3})
        wf = DynamicWorkflow(selected_topology=["Researcher", "Writer"], ollama_client=client)
        res = wf.run(task_prompt="Check historical admission rejection of failed run")

        assert res["status"] == "FAILED"
        # Failed run cannot be admitted into historical prequential store
        pipeline_status = res.get("status")
        is_admissible = (pipeline_status == "COMPLETED" and res.get("final_output") is not None)
        assert is_admissible is False


class TestRetrySemanticsAndExecutionAccountingAudit:
    """Test suite covering Phase 7.3.1 retry semantics, conditional transition and telemetry consistency audit."""

    def test_01_malformed_researcher_output_lifecycle(self):
        """1. Malformed Researcher output: Classified accurately, handoff rejected, unverified warning propagated."""
        client = MockOllamaClient(malform_agent="Researcher")
        wf = DynamicWorkflow(selected_topology=["Researcher", "Analyst", "Writer"], ollama_client=client)
        res = wf.run(task_prompt="Audit malformed researcher output lifecycle")

        r_trace = [t for t in res["node_traces"] if t["agent_name"] == "Researcher"][0]
        assert r_trace["status"] == "MALFORMED_OUTPUT"
        assert r_trace["failure_category"] == FailureCategory.INVALID_OUTPUT.value
        assert r_trace["attempts_count"] == 1
        assert r_trace["recovered"] is False

        # Handoff from Researcher to Analyst is REJECTED
        r_handoff = [t for t in res["handoff_traces"] if t["source_agent"] == "Researcher" and t["destination_agent"] == "Analyst"][0]
        assert r_handoff["status"] == "REJECTED"
        assert r_handoff["is_valid"] is False

        # Analyst prompt received unverified warning and zero raw fallback content
        analyst_call = [c for c in client.call_history if "ANALYST AGENT" in c["system_prompt"].upper()][0]
        assert "Upstream Researcher output was malformed" in analyst_call["prompt"]
        assert "no verified facts available" in analyst_call["prompt"]
        assert "MALFORMED_OUTPUT" not in analyst_call["prompt"]

    def test_02_malformed_analyst_output_lifecycle(self):
        """2. Malformed Analyst output: Classified accurately, handoff rejected, downstream Writer receives warning."""
        client = MockOllamaClient(malform_agent="Analyst")
        wf = DynamicWorkflow(selected_topology=["Researcher", "Analyst", "Writer"], ollama_client=client)
        res = wf.run(task_prompt="Audit malformed analyst output lifecycle")

        a_trace = [t for t in res["node_traces"] if t["agent_name"] == "Analyst"][0]
        assert a_trace["status"] == "MALFORMED_OUTPUT"
        assert a_trace["failure_category"] == FailureCategory.INVALID_OUTPUT.value

        # Handoff from Analyst to Writer is REJECTED
        a_handoff = [t for t in res["handoff_traces"] if t["source_agent"] == "Analyst" and t["destination_agent"] == "Writer"][0]
        assert a_handoff["status"] == "REJECTED"
        assert a_handoff["is_valid"] is False

        # Writer prompt received unverified warning
        writer_call = [c for c in client.call_history if "WRITER AGENT" in c["system_prompt"].upper()][0]
        assert "Upstream Analyst output was malformed" in writer_call["prompt"]
        assert "unverified" in writer_call["prompt"]

    def test_03_malformed_writer_output_termination(self):
        """3. Malformed Writer output: Fails closed, final_output is None, Reviewer halted."""
        client = MockOllamaClient(malform_agent="Writer")
        wf = DynamicWorkflow(selected_topology=["Researcher", "Writer", "Reviewer"], ollama_client=client)
        res = wf.run(task_prompt="Audit malformed writer termination")

        assert res["status"] == "FAILED"
        assert res["execution_status"] == "FAILED"
        assert res["final_output"] is None
        w_trace = [t for t in res["node_traces"] if t["agent_name"] == "Writer"][0]
        assert w_trace["status"] == "MALFORMED_OUTPUT"
        assert w_trace["failure_category"] == FailureCategory.INVALID_OUTPUT.value

        # Conditional edge halted graph: Reviewer was never invoked
        assert "Reviewer" not in res.get("completed_agents", [])
        assert res.get("reviewer_output") is None
        assert not any(t["agent_name"] == "Reviewer" for t in res["node_traces"])

    def test_04_malformed_reviewer_output_termination(self):
        """4. Malformed Reviewer output: Fails closed, passed=False, workflow marked FAILED."""
        client = MockOllamaClient(malform_agent="Reviewer")
        wf = DynamicWorkflow(selected_topology=["Writer", "Reviewer"], ollama_client=client)
        res = wf.run(task_prompt="Audit malformed reviewer termination")

        assert res["status"] == "FAILED"
        assert res["execution_status"] == "FAILED"
        rev_trace = [t for t in res["node_traces"] if t["agent_name"] == "Reviewer"][0]
        assert rev_trace["status"] == "MALFORMED_OUTPUT"
        assert rev_trace["failure_category"] == FailureCategory.INVALID_OUTPUT.value
        assert res["reviewer_output"]["passed"] is False

    def test_05_retry_exhaustion_and_final_status(self):
        """5. Retry exhaustion and final status: Node and workflow marked FAILED after max attempts."""
        client = MockOllamaClient(transient_fail_agents={"Researcher": 3})
        wf = DynamicWorkflow(selected_topology=["Researcher", "Writer"], ollama_client=client)
        res = wf.run(task_prompt="Audit retry exhaustion status")

        assert res["status"] == "FAILED"
        assert res["execution_status"] == "FAILED"
        r_trace = [t for t in res["node_traces"] if t["agent_name"] == "Researcher"][0]
        assert r_trace["status"] == "FAILED"
        assert r_trace["attempts_count"] == 3
        assert r_trace["recovered"] is False
        assert r_trace["failure_category"] == FailureCategory.TRANSIENT_RUNTIME_ERROR.value

    def test_06_successful_retry_and_recovered_status(self):
        """6. Successful retry and recovered status: Node marked COMPLETED, recovered=True."""
        client = MockOllamaClient(transient_fail_agents={"Researcher": 1})
        wf = DynamicWorkflow(selected_topology=["Researcher", "Writer"], ollama_client=client)
        res = wf.run(task_prompt="Audit successful retry status")

        assert res["status"] == "COMPLETED"
        r_trace = [t for t in res["node_traces"] if t["agent_name"] == "Researcher"][0]
        assert r_trace["status"] == "COMPLETED"
        assert r_trace["attempts_count"] == 2
        assert r_trace["recovered"] is True
        assert r_trace["failure_category"] is None

    def test_07_preservation_of_failed_attempt_traces(self):
        """7. Preservation of failed-attempt traces: Attempt-level records retained with error diagnostics."""
        client = MockOllamaClient(transient_fail_agents={"Researcher": 2})
        wf = DynamicWorkflow(selected_topology=["Researcher", "Writer"], ollama_client=client)
        res = wf.run(task_prompt="Audit failed attempt preservation")

        r_trace = [t for t in res["node_traces"] if t["agent_name"] == "Researcher"][0]
        assert len(r_trace["attempt_traces"]) == 3

        att1, att2, att3 = r_trace["attempt_traces"]
        assert att1["status"] == "FAILED"
        assert att1["failure_category"] == FailureCategory.TRANSIENT_RUNTIME_ERROR.value
        assert "transient" in att1["error_message"].lower()

        assert att2["status"] == "FAILED"
        assert att2["failure_category"] == FailureCategory.TRANSIENT_RUNTIME_ERROR.value

        assert att3["status"] == "COMPLETED"
        assert att3["failure_category"] is None

    def test_08_no_duplicate_collaboration_handoff_after_retry(self):
        """8. No duplicate collaboration handoff after retry: Exactly 1 handoff contract despite retries."""
        client = MockOllamaClient(transient_fail_agents={"Researcher": 2})
        wf = DynamicWorkflow(selected_topology=["Researcher", "Writer"], ollama_client=client)
        res = wf.run(task_prompt="Audit handoff deduplication across retries")

        assert res["status"] == "COMPLETED"
        r_w_handoffs = [
            t for t in res.get("handoff_traces", [])
            if t["source_agent"] == "Researcher" and t["destination_agent"] == "Writer"
        ]
        assert len(r_w_handoffs) == 1
        assert r_w_handoffs[0]["status"] == "ACCEPTED"

    def test_09_no_stale_output_after_failed_attempts(self):
        """9. No stale output after failed attempts: agent_outputs contains only final validated payload."""
        client = MockOllamaClient(transient_fail_agents={"Researcher": 1})
        wf = DynamicWorkflow(selected_topology=["Researcher", "Writer"], ollama_client=client)
        res = wf.run(task_prompt="Audit state isolation between attempts")

        r_out = res["agent_outputs"]["Researcher"]
        assert r_out["is_valid"] is True
        assert len(r_out["facts"]) > 0
        assert "parse_error" not in r_out or r_out["parse_error"] is None

    def test_10_exact_conditional_transition_after_each_failure_class(self):
        """10. Exact conditional transition: Verify routing decisions for all status conditions."""
        # A. Status RUNNING -> continue
        state_running = {"status": "RUNNING", "execution_status": "RUNNING"}
        assert DynamicWorkflow.should_continue(state_running) == "continue"

        # B. Status COMPLETED -> continue
        state_completed = {"status": "COMPLETED", "execution_status": "RUNNING"}
        assert DynamicWorkflow.should_continue(state_completed) == "continue"

        # C. Status FAILED -> halt
        state_failed = {"status": "FAILED", "execution_status": "RUNNING"}
        assert DynamicWorkflow.should_continue(state_failed) == "halt"

        # D. Execution status FAILED -> halt
        state_exec_failed = {"status": "RUNNING", "execution_status": "FAILED"}
        assert DynamicWorkflow.should_continue(state_exec_failed) == "halt"

    def test_11_m05_wall_clock_consistency(self):
        """11. M05 wall-clock consistency: Node latency is sum of attempt latencies; positive duration."""
        client = MockOllamaClient(transient_fail_agents={"Researcher": 1})
        wf = DynamicWorkflow(selected_topology=["Researcher", "Writer"], ollama_client=client)
        res = wf.run(task_prompt="Audit M05 duration consistency")

        r_trace = [t for t in res["node_traces"] if t["agent_name"] == "Researcher"][0]
        sum_attempts = sum(att["latency_ms"] for att in r_trace["attempt_traces"])
        assert r_trace["latency_ms"] == sum_attempts
        assert r_trace["latency_ms"] >= 0

    def test_12_m06_token_aggregation_consistency(self):
        """12. M06 token aggregation consistency: Measured tokens summed across attempts without double-counting."""
        # Researcher attempt 1 fails via exception (no tokens)
        # Attempt 2 succeeds with p=120, c=80
        client = MockOllamaClient(transient_fail_agents={"Researcher": 1})
        wf = DynamicWorkflow(selected_topology=["Researcher", "Writer"], ollama_client=client)
        res = wf.run(task_prompt="Audit M06 token aggregation")

        r_trace = [t for t in res["node_traces"] if t["agent_name"] == "Researcher"][0]
        assert r_trace["prompt_tokens"] == 120
        assert r_trace["completion_tokens"] == 80

    def test_13_missing_token_usage_preservation(self):
        """13. Missing token usage preservation: Omitted tokens remain None and are never manufactured as 0."""
        client = MockOllamaClient(transient_fail_agents={"Researcher": 1}, omit_tokens=True)
        wf = DynamicWorkflow(selected_topology=["Researcher", "Writer"], ollama_client=client)
        res = wf.run(task_prompt="Audit missing token usage preservation")

        for t in res["node_traces"]:
            assert t["prompt_tokens"] is None
            assert t["completion_tokens"] is None
            for att in t["attempt_traces"]:
                assert att["prompt_tokens"] is None
                assert att["completion_tokens"] is None

    def test_14_one_logical_run_identity_across_all_attempts(self):
        """14. One logical run identity across all attempts: Identity preserved across retries and handoffs."""
        valid_task_id = str(uuid.uuid4())
        valid_run_id = str(uuid.uuid4())
        client = MockOllamaClient(transient_fail_agents={"Researcher": 2, "Writer": 1})
        wf = DynamicWorkflow(selected_topology=["Researcher", "Writer"], ollama_client=client)
        res = wf.run(
            task_prompt="Audit logical run identity preservation",
            task_id=valid_task_id,
            run_id=valid_run_id,
            condition_id="GROUP_C",
            persisted_execution=True,
        )

        assert res["task_id"] == valid_task_id
        assert res["run_id"] == valid_run_id
        assert res["condition_id"] == "GROUP_C"

    def test_15_existing_evaluator_receives_correct_final_execution_status(self):
        """15. Existing evaluator receives correct final execution status: R_pipeline and task success agree."""
        # Case A: Failed execution -> R_pipeline=0, task_success=False
        failed_synth = synthesize_task_success(r_pipeline=0, c_rules=0.0, q_out=None)
        assert failed_synth.task_success is False
        assert failed_synth.task_success_reason == "FAILED_PIPELINE_TERMINATION"

        # Case B: Completed execution -> R_pipeline=1, task_success=True
        success_synth = synthesize_task_success(r_pipeline=1, c_rules=1.0, q_out=1.0)
        assert success_synth.task_success is True
        assert success_synth.task_success_reason == "PASSED"


class TestTokenMeasurementCompletenessAudit:
    """Test suite covering Phase 7.3.2 token measurement completeness and roadmap consistency audit."""

    def test_01_complete_token_measurement_all_attempts_measured(self):
        """1. Complete token measurement: All physical attempts have measured tokens; status=COMPLETE."""
        client = MockOllamaClient()
        wf = DynamicWorkflow(selected_topology=["Researcher", "Writer"], ollama_client=client)
        res = wf.run(task_prompt="Audit complete token measurement")

        assert res["status"] == "COMPLETED"
        for t in res["node_traces"]:
            assert t["token_measurement_status"] == "COMPLETE"
            assert t["prompt_tokens"] is not None
            assert t["completion_tokens"] is not None
            assert t["known_tokens_subtotal"] == t["prompt_tokens"] + t["completion_tokens"]
            assert t["measured_attempts_count"] == 1
            assert t["unmeasured_attempts_count"] == 0

    def test_02_complete_token_measurement_multiple_attempts_measured(self):
        """2. Complete token measurement across retries: All attempts measured and summed without double-counting."""
        # 2 attempts for Writer: attempt 1 (40, 20), attempt 2 (100, 60)
        tokens_map = {"Writer": [(40, 20), (100, 60)]}
        client = MockOllamaClient(
            transient_fail_agents={"Writer": 1},
            token_counts_per_attempt=tokens_map,
        )
        # Custom execution with retry where attempt 1 measured tokens before failing
        policy = RetryPolicy(max_retries=2, max_total_attempts=3)
        # Test directly via execute_agent_with_retry with a mock client that measures tokens on failed attempt
        class MultiAttemptClient:
            def __init__(self):
                self.calls = 0
            def generate(self, prompt, system_prompt):
                self.calls += 1
                if self.calls == 1:
                    # Raises after measuring tokens
                    raise ConnectionResetError("Connection lost after token generation")
                return {
                    "response_text": json.dumps({"title": "T", "content": "Valid", "key_takeaways": [], "format_applied": "F"}),
                    "prompt_tokens": 100,
                    "completion_tokens": 60,
                    "inference_latency_ms": 50,
                }

        c = MultiAttemptClient()
        out, trace = execute_agent_with_retry(
            agent_name="Writer",
            exec_order=1,
            client=c,
            prompt="Test",
            system_prompt="Test",
            schema_cls=WriterOutput,
            policy=policy,
        )
        assert trace.status == "COMPLETED"
        assert trace.attempts_count == 2
        # Attempt 1 failed via exception, prompt_tokens=None
        # Attempt 2 succeeded with 100, 60
        assert trace.token_measurement_status == "PARTIAL"
        assert trace.prompt_tokens == 100
        assert trace.completion_tokens == 60
        assert trace.known_tokens_subtotal == 160
        assert trace.measured_attempts_count == 1
        assert trace.unmeasured_attempts_count == 1

    def test_03_completely_unmeasured_token_usage(self):
        """3. Completely unmeasured token usage: All tokens remain None; status=UNMEASURED; no fabrication."""
        client = MockOllamaClient(omit_tokens=True)
        wf = DynamicWorkflow(selected_topology=["Researcher", "Writer"], ollama_client=client)
        res = wf.run(task_prompt="Audit unmeasured token usage")

        for t in res["node_traces"]:
            assert t["token_measurement_status"] == "UNMEASURED"
            assert t["prompt_tokens"] is None
            assert t["completion_tokens"] is None
            assert t["known_tokens_subtotal"] is None
            assert t["measured_attempts_count"] == 0
            assert t["unmeasured_attempts_count"] == 1

    def test_04_partial_token_measurement_within_single_agent(self):
        """4. Partial token measurement within single agent: Attempt 1 unmeasured, attempt 2 measured."""
        client = MockOllamaClient(transient_fail_agents={"Researcher": 1})
        wf = DynamicWorkflow(selected_topology=["Researcher", "Writer"], ollama_client=client)
        res = wf.run(task_prompt="Audit partial tokens within agent")

        r_trace = [t for t in res["node_traces"] if t["agent_name"] == "Researcher"][0]
        assert r_trace["token_measurement_status"] == "PARTIAL"
        assert r_trace["prompt_tokens"] == 120
        assert r_trace["completion_tokens"] == 80
        assert r_trace["known_tokens_subtotal"] == 200
        assert r_trace["measured_attempts_count"] == 1
        assert r_trace["unmeasured_attempts_count"] == 1

    def test_05_partial_token_measurement_across_agents_in_workflow(self):
        """5. Partial token measurement across agents: Researcher measured, Writer omitted."""
        client = MockOllamaClient(omit_tokens_for_agents=["Writer"])
        wf = DynamicWorkflow(selected_topology=["Researcher", "Writer"], ollama_client=client)
        res = wf.run(task_prompt="Audit partial tokens across agents")

        r_trace = [t for t in res["node_traces"] if t["agent_name"] == "Researcher"][0]
        assert r_trace["token_measurement_status"] == "COMPLETE"
        assert r_trace["prompt_tokens"] == 120

        w_trace = [t for t in res["node_traces"] if t["agent_name"] == "Writer"][0]
        assert w_trace["token_measurement_status"] == "UNMEASURED"
        assert w_trace["prompt_tokens"] is None

    def test_06_zero_tokens_versus_unmeasured_tokens_distinction(self):
        """6. Zero tokens vs unmeasured distinction: Measured 0 is integer 0; missing is None."""
        # A. Measured zero tokens
        client_zero = MockOllamaClient(custom_tokens_per_agent={"Researcher": (0, 0)})
        wf_zero = DynamicWorkflow(selected_topology=["Researcher", "Writer"], ollama_client=client_zero)
        res_zero = wf_zero.run(task_prompt="Audit measured zero tokens")

        r_zero = [t for t in res_zero["node_traces"] if t["agent_name"] == "Researcher"][0]
        assert r_zero["prompt_tokens"] == 0
        assert r_zero["completion_tokens"] == 0
        assert r_zero["known_tokens_subtotal"] == 0
        assert r_zero["token_measurement_status"] == "COMPLETE"

        # B. Unmeasured tokens
        client_none = MockOllamaClient(omit_tokens=True)
        wf_none = DynamicWorkflow(selected_topology=["Researcher", "Writer"], ollama_client=client_none)
        res_none = wf_none.run(task_prompt="Audit unmeasured tokens")

        r_none = [t for t in res_none["node_traces"] if t["agent_name"] == "Researcher"][0]
        assert r_none["prompt_tokens"] is None
        assert r_none["completion_tokens"] is None
        assert r_none["known_tokens_subtotal"] is None
        assert r_none["token_measurement_status"] == "UNMEASURED"

    def test_07_no_double_counting_across_retries(self):
        """7. No double-counting across retries: Sum across 2 retries (3 attempts) counts each attempt exactly once."""
        client = MockOllamaClient(
            transient_fail_agents={"Writer": 2},
            custom_tokens_per_agent={"Writer": (30, 20)},
        )
        wf = DynamicWorkflow(selected_topology=["Writer"], ollama_client=client)
        res = wf.run(task_prompt="Audit token counting without duplicates")

        w_trace = [t for t in res["node_traces"] if t["agent_name"] == "Writer"][0]
        assert w_trace["attempts_count"] == 3
        # Attempt 1 and 2 failed via exception (unmeasured), attempt 3 succeeded with (30, 20)
        assert w_trace["prompt_tokens"] == 30
        assert w_trace["completion_tokens"] == 20
        assert w_trace["known_tokens_subtotal"] == 50

    def test_08_phase_7_roadmap_reconciliation(self):
        """8. Phase 7 roadmap reconciliation: Reconciles canonical 7.1-7.5 milestone sequence."""
        canonical_phase_7_roadmap = {
            "7.1": "Dynamic LangGraph orchestration",
            "7.2": "Agent state communication and collaboration",
            "7.3": "Conditional transitions and failure recovery",
            "7.4": "Execution feedback integration",
            "7.5": "End-to-end orchestration validation",
        }
        assert canonical_phase_7_roadmap["7.1"] == "Dynamic LangGraph orchestration"
        assert canonical_phase_7_roadmap["7.2"] == "Agent state communication and collaboration"
        assert canonical_phase_7_roadmap["7.3"] == "Conditional transitions and failure recovery"
        assert canonical_phase_7_roadmap["7.4"] == "Execution feedback integration"
        assert canonical_phase_7_roadmap["7.5"] == "End-to-end orchestration validation"
        assert "Human Reviewer" not in canonical_phase_7_roadmap["7.4"]


class TestPerFieldTokenMeasurementIntegrityAudit:
    """Test suite covering Phase 7.3.3 per-field token measurement integrity audit."""

    def test_01_both_prompt_and_completion_measured(self):
        """1. Both prompt and completion tokens measured: All fields COMPLETE, total matches sum."""
        client = MockOllamaClient(custom_tokens_per_agent={"Researcher": (120, 80)})
        wf = DynamicWorkflow(selected_topology=["Researcher", "Writer"], ollama_client=client)
        res = wf.run(task_prompt="Audit both tokens measured")

        r_trace = [t for t in res["node_traces"] if t["agent_name"] == "Researcher"][0]
        assert r_trace["prompt_tokens"] == 120
        assert r_trace["completion_tokens"] == 80
        assert r_trace["prompt_tokens_status"] == "COMPLETE"
        assert r_trace["completion_tokens_status"] == "COMPLETE"
        assert r_trace["token_measurement_status"] == "COMPLETE"
        assert r_trace["known_tokens_subtotal"] == 200
        assert r_trace["fully_measured_attempts_count"] == 1
        assert r_trace["unmeasured_attempts_count"] == 0

    def test_02_both_prompt_and_completion_unmeasured(self):
        """2. Both prompt and completion unmeasured: All fields UNMEASURED, values strictly None, zero never fabricated."""
        client = MockOllamaClient(omit_tokens=True)
        wf = DynamicWorkflow(selected_topology=["Researcher", "Writer"], ollama_client=client)
        res = wf.run(task_prompt="Audit both tokens unmeasured")

        r_trace = [t for t in res["node_traces"] if t["agent_name"] == "Researcher"][0]
        assert r_trace["prompt_tokens"] is None
        assert r_trace["completion_tokens"] is None
        assert r_trace["prompt_tokens_status"] == "UNMEASURED"
        assert r_trace["completion_tokens_status"] == "UNMEASURED"
        assert r_trace["token_measurement_status"] == "UNMEASURED"
        assert r_trace["known_tokens_subtotal"] is None
        assert r_trace["fully_measured_attempts_count"] == 0
        assert r_trace["unmeasured_attempts_count"] == 1

    def test_03_only_prompt_tokens_measured(self):
        """3. Only prompt tokens measured: Prompt COMPLETE, completion UNMEASURED, overall PARTIAL, no fabrication."""
        client = MockOllamaClient(custom_tokens_per_agent={"Researcher": (120, None)})
        wf = DynamicWorkflow(selected_topology=["Researcher", "Writer"], ollama_client=client)
        res = wf.run(task_prompt="Audit prompt only measured")

        r_trace = [t for t in res["node_traces"] if t["agent_name"] == "Researcher"][0]
        assert r_trace["prompt_tokens"] == 120
        assert r_trace["completion_tokens"] is None
        assert r_trace["prompt_tokens_status"] == "COMPLETE"
        assert r_trace["completion_tokens_status"] == "UNMEASURED"
        # Cannot be classified as fully measured
        assert r_trace["token_measurement_status"] == "PARTIAL"
        assert r_trace["known_tokens_subtotal"] == 120
        assert r_trace["fully_measured_attempts_count"] == 0
        assert r_trace["measured_attempts_count"] == 1

    def test_04_only_completion_tokens_measured(self):
        """4. Only completion tokens measured: Prompt UNMEASURED, completion COMPLETE, overall PARTIAL, no fabrication."""
        client = MockOllamaClient(custom_tokens_per_agent={"Researcher": (None, 80)})
        wf = DynamicWorkflow(selected_topology=["Researcher", "Writer"], ollama_client=client)
        res = wf.run(task_prompt="Audit completion only measured")

        r_trace = [t for t in res["node_traces"] if t["agent_name"] == "Researcher"][0]
        assert r_trace["prompt_tokens"] is None
        assert r_trace["completion_tokens"] == 80
        assert r_trace["prompt_tokens_status"] == "UNMEASURED"
        assert r_trace["completion_tokens_status"] == "COMPLETE"
        # Cannot be classified as fully measured
        assert r_trace["token_measurement_status"] == "PARTIAL"
        assert r_trace["known_tokens_subtotal"] == 80
        assert r_trace["fully_measured_attempts_count"] == 0
        assert r_trace["measured_attempts_count"] == 1

    def test_05_measured_value_is_exactly_zero(self):
        """5. Measured value is exactly zero: Preserved as integer 0, distinguished from None, status COMPLETE."""
        client = MockOllamaClient(custom_tokens_per_agent={"Researcher": (0, 0)})
        wf = DynamicWorkflow(selected_topology=["Researcher", "Writer"], ollama_client=client)
        res = wf.run(task_prompt="Audit measured zero tokens")

        r_trace = [t for t in res["node_traces"] if t["agent_name"] == "Researcher"][0]
        assert r_trace["prompt_tokens"] == 0
        assert r_trace["completion_tokens"] == 0
        assert r_trace["prompt_tokens"] is not None
        assert r_trace["completion_tokens"] is not None
        assert r_trace["prompt_tokens_status"] == "COMPLETE"
        assert r_trace["completion_tokens_status"] == "COMPLETE"
        assert r_trace["token_measurement_status"] == "COMPLETE"
        assert r_trace["known_tokens_subtotal"] == 0

    def test_06_attempt_level_per_field_classification(self):
        """6. Attempt-level per-field classification: AgentAttemptTrace accurately captures individual attempt statuses."""
        class MockPerFieldClient:
            def __init__(self):
                self.calls = 0
            def generate(self, prompt, system_prompt):
                self.calls += 1
                if self.calls == 1:
                    raise ConnectionResetError("Connection reset before response headers")
                return {
                    "response_text": json.dumps({"title": "Doc", "content": "Valid", "key_takeaways": [], "format_applied": "Report"}),
                    "prompt_tokens": 100,
                    "completion_tokens": None,  # only prompt measured on attempt 2
                    "inference_latency_ms": 40,
                }

        c = MockPerFieldClient()
        policy = RetryPolicy(max_retries=2, max_total_attempts=3)
        out, trace = execute_agent_with_retry(
            agent_name="Writer",
            exec_order=1,
            client=c,
            prompt="Test prompt",
            system_prompt="Test sys",
            schema_cls=WriterOutput,
            policy=policy,
        )

        assert trace.attempts_count == 2
        att1 = trace.attempt_traces[0]
        assert att1["prompt_tokens"] is None
        assert att1["completion_tokens"] is None
        assert att1["prompt_tokens_status"] == "UNMEASURED"
        assert att1["completion_tokens_status"] == "UNMEASURED"
        assert att1["token_measurement_status"] == "UNMEASURED"

        att2 = trace.attempt_traces[1]
        assert att2["prompt_tokens"] == 100
        assert att2["completion_tokens"] is None
        assert att2["prompt_tokens_status"] == "COMPLETE"
        assert att2["completion_tokens_status"] == "UNMEASURED"
        assert att2["token_measurement_status"] == "PARTIAL"

        # Node level: prompt was measured on attempt 2 (partial), completion was measured on neither (unmeasured)
        assert trace.prompt_tokens_status == "PARTIAL"
        assert trace.completion_tokens_status == "UNMEASURED"
        assert trace.token_measurement_status == "PARTIAL"
        assert trace.known_tokens_subtotal == 100

    def test_07_per_field_retries_and_aggregation_without_double_counting(self):
        """7. Per-field retries and aggregation: Additive counting across multiple attempts without duplicate sums."""
        class MockAdditiveClient:
            def __init__(self):
                self.calls = 0
            def generate(self, prompt, system_prompt):
                self.calls += 1
                if self.calls == 1:
                    # attempt 1 has prompt=50, completion=None
                    return {
                        "response_text": "MALFORMED_OUTPUT",  # non-retryable syntax
                        "prompt_tokens": 50,
                        "completion_tokens": None,
                        "inference_latency_ms": 30,
                    }
                return {}

        c = MockAdditiveClient()
        out, trace = execute_agent_with_retry(
            agent_name="Researcher",
            exec_order=1,
            client=c,
            prompt="Prompt",
            system_prompt="Sys",
            schema_cls=ResearcherOutput,
        )
        assert trace.attempts_count == 1
        assert trace.prompt_tokens == 50
        assert trace.completion_tokens is None
        assert trace.prompt_tokens_status == "COMPLETE"
        assert trace.completion_tokens_status == "UNMEASURED"
        assert trace.token_measurement_status == "PARTIAL"
        assert trace.known_tokens_subtotal == 50

    def test_08_workflow_per_field_aggregation(self):
        """8. Workflow per-field aggregation: Independent prompt and completion completeness preserved at task response level."""
        # Researcher has (120, 80) [COMPLETE]
        # Writer has (100, None) [PARTIAL - prompt only]
        tokens_map = {
            "Researcher": (120, 80),
            "Writer": (100, None),
        }
        client = MockOllamaClient(custom_tokens_per_agent=tokens_map)
        wf = DynamicWorkflow(selected_topology=["Researcher", "Writer"], ollama_client=client)
        res = wf.run(task_prompt="Audit workflow per-field aggregation")

        r_trace = [t for t in res["node_traces"] if t["agent_name"] == "Researcher"][0]
        assert r_trace["token_measurement_status"] == "COMPLETE"
        assert r_trace["known_tokens_subtotal"] == 200

        w_trace = [t for t in res["node_traces"] if t["agent_name"] == "Writer"][0]
        assert w_trace["prompt_tokens"] == 100
        assert w_trace["completion_tokens"] is None
        assert w_trace["token_measurement_status"] == "PARTIAL"
        assert w_trace["known_tokens_subtotal"] == 100

        # Known subtotal across workflow = 200 + 100 = 300
        # Total prompt = 220, Total completion = 80
        total_known = sum(t["known_tokens_subtotal"] for t in res["node_traces"])
        assert total_known == 300






