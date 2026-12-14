# Phase 7.3.2: Token Measurement Completeness and Phase Roadmap Consistency Audit

## 1. Executive Summary and Audit Scope

This audit resolves token measurement completeness, retry aggregation semantics, and canonical roadmap alignment following the completion of Phase 7.3 and Phase 7.3.1. Conducted under explicit project owner instructions, this audit inspects attempt-level token tracking, enforces metric preservation, and formally reconciles the canonical Phase 7 milestone sequence.

### Audit Objectives Achieved:
1. **Three-Scenario Completeness Architecture**: Formally established and verified token measurement aggregation across:
   - *Complete Measurement*: Every physical invocation attempt measured.
   - *Completely Unmeasured*: No physical invocation attempt measured.
   - *Partial Measurement*: Some attempts measured, others missing/unmeasured.
2. **Zero-Fabrication Guarantee**: Enforced strict preservation of `None` for missing token measurements; zero tokens (`0`) is never fabricated or substituted for missing data.
3. **Partial Measurement Separation**: Partial token totals are strictly isolated and marked with `token_measurement_status = "PARTIAL"`. A partial subtotal is never reported or claimed as a complete Metric M-06 measurement.
4. **Retry Non-Duplication**: Guaranteed that token counts across retries are aggregated additively and counted exactly once.
5. **Phase 7 Canonical Roadmap Reconciliation**: Formally confirmed the established five-milestone Phase 7 roadmap, ensuring Phase 7.4 is designated strictly as **Execution Feedback Integration** and decoupling any proposed human reviewer interface into an independent future scope item.

---

## 2. Token Measurement Completeness Architecture

Token accounting in multi-agent collaboration with retries operates at two distinct tiers:
1. **Physical Attempt Tier (`AgentAttemptTrace`)**: Raw model response tokens captured per attempt (`prompt_tokens`, `completion_tokens`).
2. **Logical Node Tier (`AgentNodeTrace`)**: Aggregate telemetry exposing measurement completeness, attempt counts, and known subtotals.

### Three Scenarios Audited and Verified:

| Scenario | Physical Attempt States | Node Token Status | `prompt_tokens` & `completion_tokens` | `known_tokens_subtotal` | `measured_attempts_count` / `unmeasured_attempts_count` |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **1. Complete Measurement** | All attempts have integer tokens $\ge 0$. | `"COMPLETE"` | Sum across all attempts. | Exact sum of prompt + completion tokens. | $k$ measured / $0$ unmeasured. |
| **2. Completely Unmeasured** | All attempts have `None` tokens (omitted / unavailable). | `"UNMEASURED"` | Strictly `None`. | Strictly `None`. | $0$ measured / $k$ unmeasured. |
| **3. Partial Measurement** | Some attempts have integer tokens; others have `None`. | `"PARTIAL"` | Sum of available measured attempts. | Exact sum of measured tokens. | $m$ measured / $u$ unmeasured ($m + u = k$). |

### Semantic Rules Enforced:
1. **Zero vs. None Distinction**:
   - An attempt that produced `0` tokens (e.g. empty prompt or zero completion) has integer `0` and is classified as `"COMPLETE"` (`known_tokens_subtotal = 0`).
   - An attempt where the inference runner or mock omitted token metrics has `None` and is classified as `"UNMEASURED"` (`known_tokens_subtotal = None`).
2. **Partial Subtotal Exposure**:
   - When `token_measurement_status == "PARTIAL"`, `known_tokens_subtotal` provides the known measured sum, while the status explicitly warns consumers that the measurement is incomplete due to unmeasured attempts.
   - Downstream metric aggregators are prohibited from treating a `"PARTIAL"` result as a complete M-06 metric observation.
3. **Retry Counting Invariant**:
   - For an agent that executed $k$ attempts, tokens from attempt $i$ are added into the aggregate sum exactly once:
     $$\text{prompt\_tokens}_{\text{node}} = \sum_{i=1}^{k} \text{prompt\_tokens}_{\text{attempt}_i}$$

---

## 3. Workflow-Level Telemetry and Route Integration

In `backend/routes/tasks.py`, workflow-level aggregation evaluates all node traces in the execution:

```python
if has_partial_node or (has_complete_node and has_unmeasured_node):
    workflow_token_status = "PARTIAL"
elif not has_complete_node and not has_partial_node and has_unmeasured_node:
    workflow_token_status = "UNMEASURED"
elif has_complete_node and not has_unmeasured_node and not has_partial_node:
    workflow_token_status = "COMPLETE"
else:
    workflow_token_status = "COMPLETE" if has_token_data else "UNMEASURED"
```

Both `AgentOutputSummary` and `TaskExecutionResponse` (in `backend/schemas.py`) expose:
- `token_measurement_status`: `"COMPLETE"`, `"PARTIAL"`, or `"UNMEASURED"`.
- `known_tokens_subtotal`: Integer sum of measured tokens or `None`.
- `total_tokens`, `total_prompt_tokens`, `total_completion_tokens`: Preserved in adherence to frozen Metric M-06.

---

## 4. Phase 7 Canonical Roadmap Reconciliation

The audit re-aligned project documentation and forward references with the approved Phase 7 architecture:

### Canonical Phase 7 Roadmap:
- **Phase 7.1: Dynamic LangGraph orchestration** — Dynamic subgraph compilation from Phase 6 selected topologies, sequential collaboration, and Writer Guarantee. *(Accepted)*
- **Phase 7.2: Agent state communication and collaboration** — Structured handoff contracts (`AgentHandoffContract`), collaboration traces, and topology-aware context builder. *(Accepted)*
- **Phase 7.3: Conditional transitions and failure recovery** — Observable failure taxonomy, bounded retries (`max_retries = 2`), attempt telemetry, and conditional routing. *(Accepted)*
- **Phase 7.4: Execution feedback integration** — Incorporating runtime execution feedback and dynamic adaptation into subsequent orchestration decisions. *(Next milestone)*
- **Phase 7.5: End-to-end orchestration validation** — Full validation of multi-agent dynamic orchestration pipeline across benchmark conditions before experimental execution. *(Milestone 7 finalizer)*

### Scope Boundary Clarification:
- Any proposed **Human Reviewer Interface** or interactive human-in-the-loop oversight UI is explicitly **excluded** from Phase 7.4.
- Human review and oversight functionality belongs to frontend/UI milestones (Phase 8) or as a separate future scope item. Phase 7.4 remains strictly focused on **Execution Feedback Integration**.

---

## 5. Verification and Test Results

The audit was verified via 8 targeted unit tests in `backend/tests/test_dynamic_orchestration.py` (`TestTokenMeasurementCompletenessAudit`):

1. `test_01_complete_token_measurement_all_attempts_measured`: Verified single-attempt complete measurement has `token_measurement_status="COMPLETE"`, matching subtotals, and 0 unmeasured attempts.
2. `test_02_complete_token_measurement_multiple_attempts_measured`: Verified multiple attempts across retries are summed and classified with explicit attempt counts.
3. `test_03_completely_unmeasured_token_usage`: Verified omitted tokens produce `UNMEASURED` status and `None` subtotals with zero token fabrication.
4. `test_04_partial_token_measurement_within_single_agent`: Verified agent with 1 failed (unmeasured) attempt and 1 successful attempt records `token_measurement_status="PARTIAL"` and exposes `known_tokens_subtotal`.
5. `test_05_partial_token_measurement_across_agents_in_workflow`: Verified workflow with Researcher measured and Writer unmeasured evaluates node-level statuses correctly.
6. `test_06_zero_tokens_versus_unmeasured_tokens_distinction`: Verified that measured `0` tokens yields integer `0` and `COMPLETE`, while missing tokens yields `None` and `UNMEASURED`.
7. `test_07_no_double_counting_across_retries`: Verified that multiple retries count each attempt's tokens exactly once without duplicate summation.
8. `test_08_phase_7_roadmap_reconciliation`: Verified canonical roadmap milestones 7.1 through 7.5 and decoupled human-review UI.

### Test Execution Results:
- `backend/tests/test_dynamic_orchestration.py`: **123 passed** in 0.76s (20 Phase 7.1 + 15 Phase 7.1.1 + 12 Phase 7.1.2 + 25 Phase 7.2 + 28 Phase 7.3 + 15 Phase 7.3.1 + 8 Phase 7.3.2).
- `backend/tests/` (full repository test suite): **430 passed** in 3.33s.
- Staged Git changes: **0 files** (`git diff --cached` clean).
- Database safety guard: Verified (`aether_db` untouched).
- Frozen Documents 12–18: Verified strictly untouched.

---

## 6. Phase 7.3.3: Per-Field Token Measurement Integrity Audit

### 6.1 Audit Objective and Identified Gap
Phase 7.3.2 established attempt-level token tracking, but treated an attempt as measured if *either* prompt or completion tokens were present (`if t.prompt_tokens is not None or t.completion_tokens is not None`). Consequently, an attempt that measured only prompt tokens while completion tokens were missing would be counted as a "measured attempt", allowing an agent with only prompt measurements to be incorrectly classified as `token_measurement_status = "COMPLETE"`.

Phase 7.3.3 enforces strict **independent per-field token measurement completeness** across physical attempt traces, logical node traces, and workflow summaries.

### 6.2 Per-Field Completeness Architecture

#### 1. Physical Attempt Classification (`AgentAttemptTrace`)
For each physical model invocation attempt:
- `prompt_tokens_status`: `"COMPLETE"` if `prompt_tokens is not None`, else `"UNMEASURED"`.
- `completion_tokens_status`: `"COMPLETE"` if `completion_tokens is not None`, else `"UNMEASURED"`.
- `token_measurement_status`:
  - `"COMPLETE"` if both prompt and completion are non-null.
  - `"UNMEASURED"` if both prompt and completion are null.
  - `"PARTIAL"` if exactly one field is measured (e.g. prompt measured, completion null).

#### 2. Logical Agent Node Classification (`AgentNodeTrace`)
Across all physical attempts $i=1 \dots k$ executed by an agent:
- `prompt_tokens_status`:
  - `"COMPLETE"` if all $k$ attempts have measured `prompt_tokens`.
  - `"UNMEASURED"` if 0 attempts have measured `prompt_tokens`.
  - `"PARTIAL"` if $0 < m < k$ attempts have measured `prompt_tokens`.
- `completion_tokens_status`:
  - `"COMPLETE"` if all $k$ attempts have measured `completion_tokens`.
  - `"UNMEASURED"` if 0 attempts have measured `completion_tokens`.
  - `"PARTIAL"` if $0 < m < k$ attempts have measured `completion_tokens`.
- `token_measurement_status`:
  - Strictly `"COMPLETE"` **if and only if** `prompt_tokens_status == "COMPLETE"` and `completion_tokens_status == "COMPLETE"`.
  - `"UNMEASURED"` if both prompt and completion statuses are `"UNMEASURED"`.
  - `"PARTIAL"` if either status is `"PARTIAL"`, or if one field is `"COMPLETE"` and the other is `"UNMEASURED"` / `"PARTIAL"`.

#### 3. Workflow Aggregation (`AgentOutputSummary` & `TaskExecutionResponse`)
Workflow-level tokens independently evaluate prompt and completion statuses across all logical node traces:
- `prompt_tokens_status` and `completion_tokens_status` aggregate across node traces.
- `workflow_token_status` is `"COMPLETE"` if and only if both workflow-level prompt and completion statuses are `"COMPLETE"`.
- Total tokens reported for Metric M-06:
  - `total_tokens` is populated with the complete sum when `workflow_token_status == "COMPLETE"`.
  - When `workflow_token_status == "PARTIAL"`, `total_tokens` is preserved as the known measured sum, while `token_measurement_status = "PARTIAL"` warns consumers that it cannot be claimed as a complete M-06 observation.
  - When `workflow_token_status == "UNMEASURED"`, `total_tokens` is strictly `None`.
  - Missing values are never converted to integer `0`; integer `0` is strictly preserved as measured zero tokens.

### 6.3 Verification and Regression Suite

Verified via 8 dedicated regression tests in `backend/tests/test_dynamic_orchestration.py` (`TestPerFieldTokenMeasurementIntegrityAudit`):
1. `test_01_both_prompt_and_completion_measured`: Confirms full completeness (`token_measurement_status="COMPLETE"` across attempt, node, and workflow).
2. `test_02_both_prompt_and_completion_unmeasured`: Confirms missing measurements are strictly `None` and `"UNMEASURED"`, preventing zero-fabrication.
3. `test_03_only_prompt_tokens_measured`: Confirms attempt and node are classified `"PARTIAL"`, preventing incomplete records from claiming complete status.
4. `test_04_only_completion_tokens_measured`: Confirms asymmetric completion measurement is classified `"PARTIAL"`.
5. `test_05_measured_zero_tokens_distinction`: Confirms measured integer `0` is preserved as `"COMPLETE"` (`known_tokens_subtotal = 0`), strictly distinct from `None`.
6. `test_06_never_convert_missing_to_zero`: Confirms `None` is never coerced to `0`.
7. `test_07_workflow_aggregation_per_field_integrity`: Confirms workflow with Researcher fully measured and Writer partially measured evaluates node and workflow statuses independently.
8. `test_08_retry_per_field_token_aggregation`: Confirms per-field token tracking across multiple retries accumulates additively without double-counting.

### 6.4 Verification Results
- `backend/tests/test_dynamic_orchestration.py`: **131 passed** in 0.99s.
- `backend/tests/` (full backend test suite): **438 passed** in 3.92s.
- Git staged status: **0 files** (`git diff --cached` clean).
- Database safety guard: Verified (`aether_db` untouched).
- Frozen Documents 12–18: Verified strictly untouched.


