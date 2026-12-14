# Phase 7.3.1: Retry Semantics, Conditional Transition and Telemetry Consistency Audit

## 1. Executive Summary and Audit Scope

This audit provides a formal verification of the Phase 7.3 dynamic LangGraph failure recovery, conditional transition, and telemetry accounting implementation. Conducted under explicit project owner instruction, this audit inspects the precise interactions between malformed upstream outputs, non-retryable failure modes, conditional LangGraph routing, and execution telemetry metrics (M-05 and M-06).

### Key Audit Findings:
1. **Lifecycle Decoupling**: Fully clarified and verified the multi-stage execution lifecycle across physical inference, schema parsing, logical node invocation, collaboration handoffs, workflow termination, and Phase 5 task evaluation.
2. **Zero Semantic Bleed**: Malformed structured output is strictly distinguished from valid output. At no point is an invalid JSON payload or schema failure promoted into trusted downstream context.
3. **Fail-Closed Guarantees**: Writer deliverable malformation and Reviewer evaluation failures fail closed immediately, setting terminal execution status to `FAILED` and halting graph execution before any subsequent nodes can execute.
4. **Deterministic Conditional Transitions**: Verified the exact transition path for all 8 execution scenarios through the LangGraph state machine.
5. **Exact Telemetry Accounting**: Verified that attempt-level latencies and token counts aggregate accurately to the parent logical node, and that M-05 (total workflow wall-clock latency) and M-06 (total token consumption) adhere strictly to frozen metric definitions without double-counting.
6. **Strict Taxonomy Boundaries**: Confirmed that all 9 failure taxonomy categories are deterministically classified, ensuring rate limits, schema defects, and unknown exceptions cannot trigger unauthorized retries.

---

## 2. Malformed Output versus Failed Execution Lifecycle

The audit established the exact lifecycle semantics across the six evaluation boundaries in AETHER:

| Lifecycle Stage | Definition & Artifact | Valid Outcome | Malformed / Defective Outcome |
| :--- | :--- | :--- | :--- |
| **1. Physical Model Attempt** | Raw HTTP/stream interaction with Ollama runner. | HTTP 200; non-empty string payload returned. | `TRANSIENT_RUNTIME_ERROR`, `MODEL_TIMEOUT`, or `MODEL_UNAVAILABLE`. Eligible for retry if within bounds. |
| **2. Structured Output Validation** | Pydantic model parsing via `safe_json_parse()`. | `is_valid = True`; clean dictionary parsed. | `is_valid = False`; `parse_error` populated; raw text in `raw_fallback`. Classified as `INVALID_OUTPUT` or `SCHEMA_VALIDATION_FAILURE`. **Strictly non-retryable.** |
| **3. Logical Agent Invocation** | High-level agent step recorded in `AgentNodeTrace`. | `status = "COMPLETED"`; `recovered` flag set if retried. | Researcher/Analyst: `status = "MALFORMED_OUTPUT"`.<br>Writer/Reviewer: `status = "MALFORMED_OUTPUT"` and node sets state `status = "FAILED"`. |
| **4. Collaboration Handoff** | Inter-agent context contract (`AgentHandoffContract` & `CollaborationTrace`). | `status = "ACCEPTED"`; `validated_content` populated; diagnostic metadata stripped. | `status = "REJECTED"`; `validated_content = None`; downstream prompt receives explicit unverified warning. |
| **5. Overall Pipeline Execution** | LangGraph dynamic workflow completion (`DynamicPipelineState`). | `execution_status = "COMPLETED"`; `final_output` present. | If any node has unrecovered exception or Writer fails: `execution_status = "FAILED"`, `status = "FAILED"`. |
| **6. Task Evaluation Success** | Operational synthesis via Phase 5 evaluator (`TaskSuccessSynthesis`). | $R_{\text{pipeline}} = 1, C_{\text{rules}} \in [0, 1], Q_{\text{out}} \in [0, 1] \implies S_{\text{task}} = \text{True}$. | If pipeline failed: $R_{\text{pipeline}} = 0 \implies S_{\text{task}} = \text{False}$ with reason `FAILED_PIPELINE_TERMINATION`. |

### 2.1 Upstream vs. Downstream Agent Policies
- **Researcher & Analyst Malformation**:
  When Researcher or Analyst produces malformed output, the physical inference succeeded but structured validation failed. The agent trace records `status = "MALFORMED_OUTPUT"` and the handoff contract sets `is_valid = False` and `validated_content = None`.
  Downstream consumers (Analyst or Writer) are informed via structured system context that upstream facts are unverified:
  `"(Upstream Researcher output was malformed: <reason>; no verified facts available)"`
  Downstream agents rely strictly on original user task prompts and explicit constraints. The upstream failure is preserved in `execution_trace` and is never overwritten or claimed as valid.
- **Writer Guarantee (Fail-Closed)**:
  The Writer is the sole producer of the task deliverable. If the Writer produces malformed output or fails schema validation, the deliverable is invalid (`final_output = None`). The Writer node immediately sets `execution_status = "FAILED"` and `status = "FAILED"`. The LangGraph conditional transition intercepts this and halts directly to `END`. The Reviewer is never executed on an invalid deliverable.
- **Reviewer Guarantee (Fail-Closed)**:
  If the Reviewer output is malformed or invalid JSON, `passed` defaults fail-closed to `False`, and `execution_status` is marked `FAILED`.

---

## 3. LangGraph Routing and Transition Verification

The dynamic LangGraph workflow utilizes the deterministic transition function `DynamicWorkflow.should_continue(state)`:

$$\text{Next Edge} = \begin{cases} \text{END} & \text{if } \text{state}[\text{status}] = \text{"FAILED"} \lor \text{state}[\text{execution\_status}] = \text{"FAILED"} \\ \text{next\_node} & \text{otherwise} \end{cases}$$

### Trace Matrix of Execution Scenarios:

| Scenario | Physical Attempt | Logical Node Outcome | State Mutation | Next Graph Transition |
| :--- | :--- | :--- | :--- | :--- |
| **1. First-attempt success** | Attempt 1 succeeds | `status = "COMPLETED"`<br>`attempts_count = 1` | `agent_outputs[agent]` populated | Next node in `selected_topology` |
| **2. Single transient failure + retry** | Att 1: Socket error<br>Att 2: Succeeded | `status = "COMPLETED"`<br>`attempts_count = 2, recovered = True` | `agent_outputs[agent]` populated from Att 2 | Next node in `selected_topology` |
| **3. Two transient failures + retry** | Att 1: Timeout<br>Att 2: 503<br>Att 3: Succeeded | `status = "COMPLETED"`<br>`attempts_count = 3, recovered = True` | `agent_outputs[agent]` populated from Att 3 | Next node in `selected_topology` |
| **4. Retry exhaustion** | Att 1, 2, 3 all fail transiently | `status = "FAILED"`<br>`attempts_count = 3, recovered = False` | `execution_status = "FAILED"`, `agent_outputs` unpolluted | `END` (short-circuit) |
| **5. Non-retryable runtime error** | Att 1: Configuration / unknown error | `status = "FAILED"`<br>`attempts_count = 1, recovered = False` | `execution_status = "FAILED"` | `END` (short-circuit) |
| **6. Malformed Researcher / Analyst** | Att 1: Invalid JSON syntax / schema error | `status = "MALFORMED_OUTPUT"`<br>`attempts_count = 1, recovered = False` | `handoff_traces` records `REJECTED`, `validated_content = None` | Next node in `selected_topology` (with warning context) |
| **7. Malformed Writer deliverable** | Att 1: Invalid JSON / missing fields | `status = "MALFORMED_OUTPUT"`<br>`attempts_count = 1` | `final_output = None`, `execution_status = "FAILED"` | `END` (Reviewer never executed) |
| **8. Malformed Reviewer output** | Att 1: Invalid JSON | `status = "MALFORMED_OUTPUT"`<br>`attempts_count = 1` | `passed = False`, `execution_status = "FAILED"` | `END` (terminal node) |

### Transition Invariants Confirmed:
- **No Logical Run Spawning**: Retries execute inside `execute_agent_with_retry()` within the same node; zero secondary runs are created.
- **Topology Invariance**: `selected_topology` is immutable and identical across all attempts.
- **Handoff Deduplication**: Handoff contracts are constructed only when advancing to the consumer agent; failed intermediate attempts generate zero handoffs.
- **Trace Preservation**: Previous failed attempt records are retained in `attempt_traces` with full timestamps and diagnostics.

---

## 4. Telemetry and Metric Accounting Audit

### 4.1 Latency Accounting (Metric M-05)
- **Individual Attempt Latency**: Measured per physical model call using high-resolution monotonic clocks (`time.perf_counter()`).
- **Logical Node Latency**: Sum of latencies across all executed attempts for that agent:
  $$\text{latency\_ms}_{\text{node}} = \sum_{i=1}^{k} \text{latency\_ms}_{\text{attempt}_i}$$
- **Total Workflow Duration (M-05)**: Monotonic elapsed duration measured from request initiation (`t_start`) to final state validation (`t_end`):
  $$M\text{-}05 = \max\left(1, \text{round}\left(1000 \times (t_{\text{end}} - t_{\text{start}})\right)\right)$$
  This conforms strictly to frozen Metric M-05 and includes agent inference, retries, serialization, validation, and handoffs.

### 4.2 Token Accounting (Metric M-06)
- **Attempt-Level Aggregation**: In `execute_agent_with_retry()`, measured tokens are summed across all attempts:
  $$\text{prompt\_tokens}_{\text{node}} = \sum_{i=1}^{k} \text{prompt\_tokens}_{\text{attempt}_i}, \quad \text{completion\_tokens}_{\text{node}} = \sum_{i=1}^{k} \text{completion\_tokens}_{\text{attempt}_i}$$
- **Total Workflow Token Consumption (M-06)**: Summed across all logical nodes in `backend/routes/tasks.py`:
  $$M\text{-}06 = \sum_{\text{node} \in \text{traces}} \left(\text{prompt\_tokens}_{\text{node}} + \text{completion\_tokens}_{\text{node}}\right)$$
- **Preservation of Missing Token Usage**: If token metrics are omitted or unmeasured (`None`), the aggregate remains strictly `None` and is never fabricated as `0`. No token counts are double-counted.

---

## 5. Failure Taxonomy Verification

Every category in `FailureCategory` was audited for reachability and deterministic retry eligibility:

```
                  ┌─── [is_malformed = True] ─── Has validation keywords? ─── True ──> SCHEMA_VALIDATION_FAILURE (Non-retryable)
                  │                                                       └── False ─> INVALID_OUTPUT (Non-retryable)
                  │
                  ├─── TimeoutError / "timeout" ─────────────────────────────────────> MODEL_TIMEOUT (Retryable)
                  ├─── 503 / "unavailable" / "server overloaded" ────────────────────> MODEL_UNAVAILABLE (Retryable)
classify_failure ─┼─── 429 / "rate limit" / "resource limit" / "quota" ──────────────> RATE_LIMIT_OR_RESOURCE_LIMIT (Non-retryable)
                  ├─── ConnectionReset / BrokenPipe / ConnectionRefused ─────────────> TRANSIENT_RUNTIME_ERROR (Retryable)
                  ├─── CommunicationError / "handoff" ───────────────────────────────> COMMUNICATION_FAILURE (Non-retryable)
                  ├─── Topology / Identity / Config Error ───────────────────────────> CONFIGURATION_ERROR (Non-retryable)
                  └─── Unclassified Exception ───────────────────────────────────────> UNKNOWN_ERROR (Non-retryable)
```

### Determinism Checks:
1. **HTTP 429 / Quota Limits**: Categorized as `RATE_LIMIT_OR_RESOURCE_LIMIT` and strictly excluded from `RETRYABLE_CATEGORIES`. Rapid retries under quota limits are prohibited.
2. **Local Ollama Overload**: Classified as `MODEL_UNAVAILABLE` (retryable), accommodating transient engine saturation without infinite looping.
3. **Transport vs Syntax**: A disconnected socket produces `TRANSIENT_RUNTIME_ERROR` (retryable); an unclosed JSON bracket produces `INVALID_OUTPUT` (non-retryable).

---

## 6. Audit Test Suite and Verification Results

The audit was verified via 15 targeted tests in `backend/tests/test_dynamic_orchestration.py` (`TestRetrySemanticsAndExecutionAccountingAudit`):

1. `test_01_malformed_researcher_output_lifecycle`: Verified Researcher `MALFORMED_OUTPUT` classification, `REJECTED` handoff trace, and unverified warning prompt delivery with zero raw fallback leakage.
2. `test_02_malformed_analyst_output_lifecycle`: Verified Analyst `MALFORMED_OUTPUT` classification, `REJECTED` handoff trace, and Writer unverified warning injection.
3. `test_03_malformed_writer_output_termination`: Verified Writer malformation fails closed (`status = "FAILED"`, `final_output = None`) and halts before Reviewer execution.
4. `test_04_malformed_reviewer_output_termination`: Verified Reviewer malformation fails closed (`passed = False`, `status = "FAILED"`).
5. `test_05_retry_exhaustion_and_final_status`: Verified node and workflow terminate with `FAILED` after 3 consecutive transient failures.
6. `test_06_successful_retry_and_recovered_status`: Verified transient failure followed by success records `status = "COMPLETED"`, `recovered = True`.
7. `test_07_preservation_of_failed_attempt_traces`: Verified failed attempts retain detailed error messages and timestamps in `attempt_traces`.
8. `test_08_no_duplicate_collaboration_handoff_after_retry`: Verified retries generate exactly one handoff contract and trace.
9. `test_09_no_stale_output_after_failed_attempts`: Verified `agent_outputs` contains only final validated payload.
10. `test_10_exact_conditional_transition_after_each_failure_class`: Verified `DynamicWorkflow.should_continue()` static routing across RUNNING, COMPLETED, and FAILED states.
11. `test_11_m05_wall_clock_consistency`: Verified node latency equals sum of attempt latencies.
12. `test_12_m06_token_aggregation_consistency`: Verified token counts are summed across attempts without double-counting.
13. `test_13_missing_token_usage_preservation`: Verified omitted tokens remain `None` and are never coerced to `0`.
14. `test_14_one_logical_run_identity_across_all_attempts`: Verified single `task_id`, `run_id`, and `condition_id` throughout all retries.
15. `test_15_existing_evaluator_receives_correct_final_execution_status`: Verified Phase 5 synthesizer agreement with pipeline status ($R_{\text{pipeline}} = 0 \implies \text{task\_success} = \text{False}$).

### Test Execution Results:
- `backend/tests/test_dynamic_orchestration.py`: **115 passed** in 0.71s (20 Phase 7.1 + 15 Phase 7.1.1 + 12 Phase 7.1.2 + 25 Phase 7.2 + 28 Phase 7.3 + 15 Phase 7.3.1).
- `backend/tests/` (full repository test suite): **422 passed** in 3.32s.
- Staged Git changes: **0 files** (`git diff --cached` clean).
- Database safety guard: Verified (`aether_db` untouched).
- Frozen Documents 12–18: Verified strictly untouched.

