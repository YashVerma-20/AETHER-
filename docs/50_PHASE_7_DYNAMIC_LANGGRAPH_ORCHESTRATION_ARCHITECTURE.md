# Phase 7.1: Dynamic LangGraph Orchestration Architecture and Implementation

## 1. Executive Summary and Authorization

In accordance with explicit project owner authorization, Phase 7.1 establishes the foundational dynamic orchestration architecture for AETHER (**Adaptive Evaluation and Teaming through Historical Evidence and Reasoning**). 

The primary architectural objective of Phase 7.1 is:
> **Convert a selected collaboration topology into an executable, stateful, dynamically constructed LangGraph workflow.**

A fundamental separation of concerns is maintained:
- **Phase 6 determines the team**: Task analysis, capability matching, static heuristics (Group B), or Bayesian posterior sampling with Pareto-filtered constrained utility (Group C).
- **Phase 7 orchestrates the execution**: Dynamically synthesizes the compiled execution graph from the selected topology, manages shared state transitions, preserves execution telemetry, and guarantees fail-closed error semantics.

---

## 2. Pre-Implementation Audit Findings

Prior to implementation, an exhaustive inspection of the runtime environment, agent definitions, and execution routes was conducted:

| Component | Findings / Verified Implementation |
| :--- | :--- |
| **LangGraph Dependency** | `langgraph` package version **1.2.19** is installed in `.venv`. Verified API usage includes `langgraph.graph.StateGraph`, `START`, and `END`. |
| **Agent Implementations** | Defined in `backend/agents/pipeline.py` and `backend/agents/prompts.py`. Agent roles: `Researcher`, `Analyst`, `Writer`, and `Reviewer`. |
| **Agent Schemas** | Structured Pydantic schemas in `backend/agents/schemas.py`: `ResearcherOutput`, `AnalystOutput`, `WriterOutput`, `ReviewerOutput`, and `AgentNodeTrace`. |
| **Previous Pipeline Execution** | `BaselineWorkflow` was hardcoded to a fixed 4-node sequence: `START -> researcher -> analyst -> writer -> reviewer -> END`. In `backend/routes/tasks.py`, `BaselineWorkflow` ran before decision persistence regardless of condition. |
| **Writer Guarantee** | Formulated in Phase 6.1: In all valid generative tasks, the `Writer` agent is the sole designated deliverable synthesizer. Every collaboration topology must include `Writer`. |

---

## 3. Dynamic Orchestration Architecture

The dynamic orchestrator is implemented in `backend/agents/dynamic_pipeline.py` via the `DynamicWorkflow` engine.

```
                           +------------------------+
                           | Selected Team Topology |
                           +-----------+------------+
                                       |
                                       v
                     +-----------------------------------+
                     | Topology Validation & Normalizer  |
                     +-----------------+-----------------+
                                       |
                   [Valid]             |             [Invalid]
                      +----------------+----------------+
                      |                                 |
                      v                                 v
         +--------------------------+         +--------------------+
         | Dynamic StateGraph Build |         | Fail Closed        |
         +------------+-------------+         | InvalidTopology-   |
                      |                       | Error (HTTP 400)   |
                      v                       +--------------------+
    +------------------------------------+
    | START -> A_1 -> ... -> A_k -> END  |
    +-----------------+------------------+
                      |
                      v
      +--------------------------------+
      | Typed DynamicPipelineState Run |
      +---------------+----------------+
                      |
                      v
       +------------------------------+
       | Downstream Phase 5 Evaluator |
       +------------------------------+
```

### Decoupling Rules
1. **Independent Orchestration Engine**: The orchestrator does not contain routing logic. It accepts the `selected_topology` from upstream decisions (Group A fixed baseline, Group B heuristic selector, or Group C adaptive selector).
2. **Strict Topology Normalization**: Agent names are canonicalized (`"researcher"` -> `"Researcher"`, etc.) and validated against `VALID_AGENT_IDS = {"Researcher", "Analyst", "Writer", "Reviewer"}`.
3. **Sequential Collaboration Guarantee**: Connects linear edges `START -> agent[0] -> ... -> agent[k-1] -> END`.
4. **No Silent Fallback**: If an invalid topology is supplied, the orchestrator raises `InvalidTopologyError` and fails closed. It never silently substitutes the 4-agent Group A baseline.

---

## 4. Shared Execution State (`DynamicPipelineState`)

The shared execution state is defined in `backend/agents/schemas.py` as `DynamicPipelineState(TypedDict, total=False)`:

```python
class DynamicPipelineState(TypedDict, total=False):
    # Identity and Attribution
    task_id: Optional[str]
    run_id: Optional[str]
    condition_id: Optional[str]

    # Task Inputs and Deterministic Constraints
    task_prompt: str
    task_category: str
    complexity_level: int
    deterministic_constraints: Dict[str, Any]

    # Dynamic Topology Lifecycle State
    selected_topology: List[str]
    current_agent: Optional[str]
    completed_agents: List[str]
    agent_outputs: Dict[str, Any]

    # Intermediate Agent Outputs (Evaluation Compatibility)
    researcher_output: Optional[Dict[str, Any]]
    analyst_output: Optional[Dict[str, Any]]
    writer_output: Optional[Dict[str, Any]]
    reviewer_output: Optional[Dict[str, Any]]
    final_output: Optional[str]

    # Telemetry and Execution Traces
    node_traces: List[Dict[str, Any]]
    execution_trace: List[Dict[str, Any]]
    started_at: Optional[str]
    completed_at: Optional[str]

    # Execution Status and Error Diagnostics
    status: str            # PENDING, RUNNING, COMPLETED, FAILED, INCOMPLETE
    execution_status: str  # PENDING, RUNNING, COMPLETED, FAILED, INCOMPLETE
    error_message: Optional[str]
    error_details: Optional[str]
```

### State Guarantees
- **Identity Preservation**: `task_id`, `run_id`, and `condition_id` are anchored at workflow entry and preserved unchanged throughout execution.
- **Sequential Trace Ordering**: Each node invocation appends an `AgentNodeTrace` model dump to `execution_trace` and `node_traces` containing `agent_name`, `execution_order` (1-indexed), `latency_ms`, token counts, and execution status.
- **Agent Output Segregation**: Outputs are recorded both in the general mapping `agent_outputs[agent_name]` and role-specific keys (`writer_output`, etc.) to prevent cross-agent memory clobbering.

---

## 5. Dynamic LangGraph Construction

The graph builder dynamically configures nodes and linear edges based on the validated topology:

```python
def _build_graph(self):
    workflow = StateGraph(DynamicPipelineState)

    # Register nodes dynamically
    for agent in self.selected_topology:
        node_name = agent.lower()
        handler = getattr(self, f"_{node_name}_node")
        workflow.add_node(node_name, handler)

    # Connect linear sequential edges
    workflow.add_edge(START, self.selected_topology[0].lower())
    for i in range(len(self.selected_topology) - 1):
        curr_node = self.selected_topology[i].lower()
        next_node = self.selected_topology[i + 1].lower()
        workflow.add_edge(curr_node, next_node)
    workflow.add_edge(self.selected_topology[-1].lower(), END)

    return workflow.compile()
```

### Topology Validation Criteria
A topology is accepted if and only if all five rules pass:
1. **Type & Non-Empty**: Must be a non-empty `List[str]`.
2. **Agent Whitelist**: Every entry must belong to `{"Researcher", "Analyst", "Writer", "Reviewer"}`.
3. **No Duplicates**: Each agent may appear at most once.
4. **Sequential Writer Guarantee**: `"Writer"` must be present.
5. **Canonical Ordering**: Monotonically follows canonical sequence `Researcher (1) -> Analyst (2) -> Writer (3) -> Reviewer (4)`.

---

## 6. Predecessor Context Passing Across Variable Topologies

Because teams may vary from 1 agent (`["Writer"]`) to 4 agents (`["Researcher", "Analyst", "Writer", "Reviewer"]`), node prompt construction dynamically adapts to upstream outputs:

| Node | Upstream Context Consumed | Output Produced |
| :--- | :--- | :--- |
| **Researcher** | Task prompt, category, complexity, constraints | `researcher_output` (`facts`, `assumptions`, `information_gaps`) |
| **Analyst** | Task prompt + `researcher_output` (if available; otherwise explicit notice) | `analyst_output` (`implications`, `tradeoffs`, `recommendations`) |
| **Writer** | Task prompt, constraints + `researcher_output` (facts) + `analyst_output` (tradeoffs) | `writer_output` + sets `final_output` |
| **Reviewer** | Task prompt, constraints + `writer_output` (deliverable) | `reviewer_output` (`passed`, `rubric_assessment`, `issues_detected`) |

---

## 7. Failure Handling and Recovery Boundaries

The orchestration layer adheres strictly to **fail-closed** semantics:
1. **Agent Node Crash**:
   - Catches exception, captures elapsed monotonic latency up to failure point.
   - Sets `status="FAILED"`, `execution_status="FAILED"`, `error_message=f"{agent_name} node failure: {exc}"`.
   - Records failed node trace with `status="FAILED"`.
   - Subsequent nodes detect failed state and exit immediately (`return {}`).
2. **Malformed JSON Output**:
   - Parsed safely via `safe_json_parse`.
   - Populates fallback default model with `raw_fallback` text.
   - Node status is marked `MALFORMED_OUTPUT` without crashing the workflow.
3. **Premature Termination**:
   - At workflow completion, `completed_agents` is verified against `selected_topology`. If any planned agent failed to complete, `execution_status` is flagged as `INCOMPLETE` / `FAILED`.

---

## 8. Integration with Evaluation and Persistence (`tasks.py`)

In `backend/routes/tasks.py`:
1. **Selection Precedes Execution**: Team selection for Group A, Group B, or Group C runs *before* workflow invocation.
2. **Dynamic Instantiation**: `workflow = DynamicWorkflow(selected_topology=selected_topology)`.
3. **Evaluation Continuity**: Output from `DynamicWorkflow` feeds directly into:
   - `evaluate_deterministic_constraints` (Metric M-02: $C_{\text{rules}}$).
   - `evaluate_rubric_quality` (Metric M-04: $Q_{\text{out}}$).
   - `synthesize_task_success` (Metric M-03: $S$).
4. **Historical Evidence Integrity**: No changes were made to the 7 historical admission gates. Only eligible Group C calibration runs continue to update the historical store. Group A, Group B, and held-out runs remain strictly isolated.

---

## 9. Comprehensive Test Suite Verification

A dedicated test suite was implemented in `backend/tests/test_dynamic_orchestration.py`, covering all 20 required validation vectors:

| Test Identifier | Description | Outcome |
| :--- | :--- | :--- |
| `test_01_dynamic_graph_construction` | Graph compiles with exact nodes/edges matching topology | **PASSED** |
| `test_02_fixed_four_agent_group_a_topology` | Full 4-agent Group A baseline executes correctly | **PASSED** |
| `test_03_variable_size_group_b_topology` | 2-agent dyad `['Analyst', 'Writer']` executes without unused nodes | **PASSED** |
| `test_04_variable_size_group_c_topology` | 3-agent triad `['Researcher', 'Writer', 'Reviewer']` executes | **PASSED** |
| `test_05_sequential_state_passing` | Context from upstream nodes is passed to subsequent agents | **PASSED** |
| `test_06_agent_output_availability` | `agent_outputs` and role-specific fields populated | **PASSED** |
| `test_07_final_output_propagation` | Writer deliverable becomes `final_output` even if Reviewer omitted | **PASSED** |
| `test_08_execution_trace_correctness` | Node order, latencies, tokens, and statuses logged accurately | **PASSED** |
| `test_09_unknown_agent_rejection` | Unregistered agent identifier raises `InvalidTopologyError` | **PASSED** |
| `test_10_invalid_topology_rejection` | Non-list and malformed topology inputs rejected | **PASSED** |
| `test_11_empty_topology_rejection` | Empty topology `[]` raises `InvalidTopologyError` | **PASSED** |
| `test_12_duplicate_invocation_prevention` | Duplicate agents in topology raise `InvalidTopologyError` | **PASSED** |
| `test_13_writer_guarantee_enforcement` | Topologies omitting `"Writer"` raise `InvalidTopologyError` | **PASSED** |
| `test_14_agent_exception_handling` | Node crash fails closed, halts downstream execution, preserves trace | **PASSED** |
| `test_15_invalid_output_handling` | Malformed JSON handled safely via fallback schema | **PASSED** |
| `test_16_incomplete_execution_status` | Partial execution accurately marked `INCOMPLETE` / `FAILED` | **PASSED** |
| `test_17_identity_preservation` | `task_id` and `run_id` strictly preserved in state | **PASSED** |
| `test_18_condition_preservation` | `condition_id` strictly preserved in state | **PASSED** |
| `test_19_no_group_a_substitution` | Invalid topology fails closed; zero silent substitution | **PASSED** |
| `test_20_evaluation_compatibility` | Seamless integration with Phase 5 constraint, rubric, and synthesizer | **PASSED** |

### Test Suite Execution Summary
- **Focused Suite**: `pytest backend/tests/test_dynamic_orchestration.py -v` -> **20 passed in 0.12s**.
- **Full Backend Suite**: `pytest backend/tests -q` -> **327 passed in 2.80s** (zero failures, zero regressions).

---

## 10. Boundaries, Constraints, and Future Roadmap

1. **Hardware & Inference Boundaries**:
   - Unit tests use deterministic mock clients (`MockOllamaClient`). Real LLM inference remains targeted for local Ollama without external API calls.
2. **Controlled Benchmark Isolation**:
   - Zero benchmark runs were launched. Database `aether_db` was strictly untouched. Test database `aether_test_db:5433` was used exclusively.
3. **Manifest Integrity**:
   - `metadata/scheduled_manifest_v1.0.json` remains strictly absent.
4. **Git Safety**:
   - Zero staged changes (`git diff --cached` is 0).
5. **Next Implementation Milestone**:
   - Phase 7.2: Integration of dynamic orchestration runtime telemetry, dynamic agent parameter tuning, and execution feedback into the adaptive engine.

