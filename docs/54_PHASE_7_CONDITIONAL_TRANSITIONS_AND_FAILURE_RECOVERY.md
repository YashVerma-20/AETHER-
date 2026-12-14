# Phase 7.3: Conditional Transitions, Execution Failure Recovery and Controlled Retry Architecture

## 1. Executive Summary and Authorization

Under explicit authorization by the project owner for Phase 7.3, this milestone establishes conditional execution transitions, a structured failure taxonomy, bounded retry policies, attempt-level execution telemetry, and fail-closed termination mechanics on top of the accepted Phase 7.1 dynamic LangGraph orchestration layer and Phase 7.2 state communication architecture.

### Objectives Achieved:
1. **Observable Failure Taxonomy**: Established a 9-category taxonomy classifying all runtime exceptions, inference timeouts, communication errors, and structured output malformations into explicit, deterministic categories.
2. **Bounded Retry Policy**: Implemented a configurable, strictly bounded retry mechanism (`max_retries = 2`, `max_total_attempts = 3`) that isolates intermediate attempt payloads and prevents infinite retry loops.
3. **Fail-Closed Classification**: Enforced zero retries for structural failures including configuration errors, schema validation failures, invalid JSON formatting, and identity/topology violations.
4. **Conditional LangGraph Routing**: Replaced static sequential LangGraph transitions with dynamic conditional edge routing (`should_continue` mapping to next agent on valid execution, or short-circuiting immediately to `END` on terminal failure or retry exhaustion).
5. **Fine-Grained Telemetry Tracking**: Captured individual attempt traces (`AgentAttemptTrace`) for every model invocation, while accurately aggregating token usage and latency across attempts at the parent node level (`AgentNodeTrace`).
6. **Identity and Topology Invariance**: Guaranteed that retries preserve exact logical run identity (`task_id`, `run_id`, `condition_id`) and selected team topology without mutating state or triggering unauthorized fallback substitutions to Group A.

---

## 2. Failure Taxonomy and Classification Architecture

Execution failures in multi-agent collaboration are classified via `classify_failure()` in `backend/agents/recovery.py`. The taxonomy distinguishes transient environmental issues from deterministic structural defects:

| Category | Enum Value | Description | Retryable |
| :--- | :--- | :--- | :---: |
| **Transient Runtime Error** | `TRANSIENT_RUNTIME_ERROR` | Connection reset, broken pipe, network drops, stream disconnects | Yes |
| **Model Timeout** | `MODEL_TIMEOUT` | Inference deadline exceeded, request timeout | Yes |
| **Model Unavailable** | `MODEL_UNAVAILABLE` | Local inference server 503, model busy/overloaded | Yes |
| **Rate / Resource Limit** | `RATE_LIMIT_OR_RESOURCE_LIMIT` | Resource exhaustion, queue full, rate limit (429) | No |
| **Invalid Output** | `INVALID_OUTPUT` | Non-JSON string, malformed JSON, syntax error | No |
| **Schema Validation Failure** | `SCHEMA_VALIDATION_FAILURE` | Missing mandatory schema fields, wrong data types | No |
| **Communication Failure** | `COMMUNICATION_FAILURE` | Handoff contract rejection, unauthorized predecessor access | No |
| **Configuration Error** | `CONFIGURATION_ERROR` | Invalid topology, identity violation, prompt text substitution | No |
| **Unknown Error** | `UNKNOWN_ERROR` | Unclassified runtime exceptions | No |

### Retry Eligibility Principle:
Only non-deterministic, transient faults (`TRANSIENT_RUNTIME_ERROR`, `MODEL_TIMEOUT`, `MODEL_UNAVAILABLE`) are permitted to trigger bounded retry attempts. Structural defects in prompt construction, schema conformity, or model output parsing fail immediately with zero retries to preserve compute bounds and prevent non-converging retry cycles.

---

## 3. Bounded Retry Policy and State Isolation

### 3.1 Policy Configuration (`RetryPolicy`)
The retry policy is parameterized with strict upper bounds:
- `max_retries`: Maximum number of retries after initial attempt (default: `2`, range: `0`–`5`).
- `max_total_attempts`: Maximum total invocations per logical agent step (default: `3`, range: `1`–`6`).
- `retryable_categories`: Enumeration of categories permitted to retry (`TRANSIENT_RUNTIME_ERROR`, `MODEL_TIMEOUT`, `MODEL_UNAVAILABLE`).

### 3.2 State Isolation and Temporary Payload Quarantine
During retry loops:
1. Failed attempts record their diagnostic error and latency in an isolated `AgentAttemptTrace`.
2. Intermediate malformed outputs or partial states are never published to the shared execution state `agent_outputs`.
3. If an agent recovers on attempt $k \le \text{max\_attempts}$, only the successful output from attempt $k$ is committed to `agent_outputs` and the typed state field (e.g., `researcher_output`).
4. If all attempts fail or a non-retryable error occurs, the logical node is marked `status = "FAILED"`, `recovered = False`, and no entry is written to `agent_outputs`.

### 3.3 Latency and Token Accounting
- **Latency Accounting**: Logical node latency is the exact sum of all physical invocation attempt latencies:
  $$\text{latency\_ms}_{\text{node}} = \sum_{i=1}^{k} \text{latency\_ms}_{\text{attempt}_i}$$
- **Token Accounting**: Measured token counts (`prompt_tokens`, `completion_tokens`) are summed across all executed attempts. If token usage was unmeasured (`None`), the aggregate remains strictly `None` and is never fabricated as `0`.

---

## 4. LangGraph Conditional Transitions and Gated Execution

In `backend/agents/dynamic_pipeline.py`, workflow transitions between agents are dynamically routed using LangGraph conditional edges:

```python
def should_continue(state: DynamicPipelineState) -> str:
    if state.get("execution_status") == "FAILED" or state.get("status") == "FAILED":
        return "halt"
    return "continue"

for i in range(len(self.selected_topology) - 1):
    curr_node = self.selected_topology[i].lower()
    next_node = self.selected_topology[i + 1].lower()
    workflow.add_conditional_edges(
        curr_node,
        should_continue,
        {"continue": next_node, "halt": END},
    )
workflow.add_edge(self.selected_topology[-1].lower(), END)
```

### Execution Transition Invariants:
1. **Nominal Flow**: If the current node completes successfully (`status = "COMPLETED"`), `should_continue` returns `"continue"` and execution proceeds to `next_node`.
2. **Terminal Short-Circuit**: If the current node encounters a non-retryable error or exhausts its retry budget (`status = "FAILED"`), `should_continue` returns `"halt"` and execution routes immediately to `END`. Downstream nodes are completely skipped.
3. **Writer Guarantee Enforcement**: If the Writer node produces malformed output or fails execution, the workflow halts before Reviewer invocation. The Reviewer node is never executed when the Writer deliverable is absent or invalid.
4. **Predecessor Warning Flow**: If an upstream node (e.g., Researcher) returns unverified structured output (`MALFORMED_OUTPUT`), it does not halt execution; rather, it passes an explicit unverified warning contract to downstream consumers as established in Phase 7.1.1 and Phase 7.2.

---

## 5. Attempt-Level Telemetry Schema Updates

The `AgentNodeTrace` schema in `backend/agents/schemas.py` was extended to incorporate attempt-level telemetry without breaking backward compatibility:

```python
class AgentNodeTrace(BaseModel):
    agent_name: str
    execution_order: int
    prompt_tokens: Optional[int] = None
    completion_tokens: Optional[int] = None
    latency_ms: int = 0
    status: str
    error_message: Optional[str] = None
    structured_output: Optional[Dict[str, Any]] = None
    attempts_count: int = Field(default=1, ge=1)
    max_attempts: int = Field(default=3, ge=1)
    recovered: bool = Field(default=False)
    failure_category: Optional[str] = None
    attempt_traces: List[Dict[str, Any]] = Field(default_factory=list)
```

Each item in `attempt_traces` adheres to `AgentAttemptTrace`:
- `attempt_number`: 1-indexed attempt counter.
- `started_at`: UTC ISO 8601 timestamp at attempt start.
- `completed_at`: UTC ISO 8601 timestamp at attempt completion.
- `latency_ms`: Execution duration of this specific attempt.
- `prompt_tokens` / `completion_tokens`: Measured token usage (or `None`).
- `status`: Attempt outcome (`COMPLETED`, `FAILED`, `MALFORMED_OUTPUT`).
- `failure_category`: Classified failure taxonomy category.
- `error_message`: Detailed error or parse diagnostics.

---

## 6. Verification and Test Results

The failure recovery and conditional transition architecture was validated through 28 dedicated unit and integration tests in `backend/tests/test_dynamic_orchestration.py` (`TestConditionalTransitionsAndFailureRecovery`):

1. `test_01_transient_error_classification`: Verified `ConnectionResetError`, `BrokenPipeError`, `ConnectionError` classify as `TRANSIENT_RUNTIME_ERROR` with `is_retryable_failure=True`.
2. `test_02_non_retryable_error_classification`: Verified standard runtime exceptions classify as non-retryable `UNKNOWN_ERROR`.
3. `test_03_model_timeout_classification`: Verified inference timeouts classify as `MODEL_TIMEOUT` with `is_retryable_failure=True`.
4. `test_04_invalid_output_classification`: Verified JSON syntax and parsing failures classify as non-retryable `INVALID_OUTPUT`.
5. `test_05_initial_success_without_retry`: Verified clean execution records `attempts_count=1`, `recovered=False`, `failure_category=None`, and single attempt trace.
6. `test_06_one_transient_failure_followed_by_success`: Verified single transient failure triggers successful retry with `attempts_count=2`, `recovered=True`, and 2 attempt traces.
7. `test_07_two_transient_failures_followed_by_success`: Verified 2 transient failures followed by success on attempt 3 records `attempts_count=3`, `recovered=True`.
8. `test_08_retry_exhaustion`: Verified 3 consecutive failures exhaust policy, marking node and workflow `FAILED`, routing to `END` and preventing subsequent agent execution.
9. `test_09_no_retry_for_malformed_json`: Verified malformed output is strictly non-retryable (`attempts_count=1`).
10. `test_10_no_retry_for_schema_validation_failure`: Verified Pydantic schema validation failures do not trigger retry (`attempts_count=1`).
11. `test_11_no_retry_for_identity_violation`: Verified identity violations classify as non-retryable configuration errors.
12. `test_12_no_retry_for_configuration_error`: Verified topology configuration errors are non-retryable.
13. `test_13_retry_count_enforcement`: Verified custom policy `max_retries=1` strictly halts after 2 total attempts.
14. `test_14_attempt_trace_preservation`: Verified ISO timestamps, latency, and status are captured for every attempt.
15. `test_15_token_aggregation_across_attempts`: Verified prompt and completion tokens are accurately aggregated across attempts.
16. `test_16_missing_token_usage_handling`: Verified omitted tokens remain `None` and are never manufactured as `0`.
17. `test_17_latency_accounting_across_attempts`: Verified logical node latency equals exact sum of physical attempt latencies.
18. `test_18_state_isolation_between_attempts`: Verified intermediate failed attempts do not leak into shared execution state.
19. `test_19_no_stale_output_leakage`: Verified only the final successful output enters `agent_outputs`.
20. `test_20_no_duplicate_successful_handoff`: Verified exactly one handoff contract is generated across retried nodes.
21. `test_21_selected_topology_remains_unchanged`: Verified `selected_topology` is immutable and never altered by retries.
22. `test_22_no_group_a_substitution_after_execution_failure`: Verified execution failure halts closed without substituting baseline topology.
23. `test_23_writer_failure_prevents_reviewer_execution`: Verified Writer failure halts graph before Reviewer node executes.
24. `test_24_recovered_execution_reaches_existing_evaluator`: Verified recovered execution evaluates as valid and successful in Phase 5 evaluator.
25. `test_25_failed_execution_cannot_be_evaluated_as_successful`: Verified failed pipeline execution evaluates as `task_success=False` (`FAILED_PIPELINE_TERMINATION`).
26. `test_26_one_logical_run_identity_across_retries`: Verified single `run_id`, `task_id`, and `condition_id` are preserved through retries.
27. `test_27_existing_group_a_b_c_behavior_remains_compatible`: Verified Group A, B, and C pipelines run with retry policy enabled.
28. `test_28_existing_evaluation_and_historical_evidence_boundaries_remain_intact`: Verified historical evidence admission gates reject failed runs.

### Test Execution Summary:
- `backend/tests/test_dynamic_orchestration.py`: **100 passed** in 0.59s.
- `backend/tests/` (entire repository test suite): **407 passed** in 3.06s.

---

## 7. Methodological and Experimental Safeguards

1. **Seven Historical Evidence Admission Gates Preserved**: An execution that fails (due to retry exhaustion or non-retryable error) produces `status = "FAILED"`. It cannot satisfy Gate 1 (task completion) and is disqualified from admission into historical prequential snapshots or performance worker tables.
2. **Topology Immutability**: Neither retries nor failures modify `selected_topology`. The exact planned topology selected by Phase 6 routing is recorded in all traces.
3. **No Baseline Fallback**: A failure during Group B or Group C variable topology execution never falls back to Group A 4-agent execution.
4. **Deterministic Evaluation**: Downstream evaluation consumes terminal workflow state strictly adhering to Phase 5 contracts ($R_{\text{pipeline}} = 0$ on failure).

