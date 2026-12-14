# Phase 7.1.1: Dynamic Orchestration Output Integrity and Runtime State Validation Audit

## 1. Executive Summary and Authorization

In accordance with explicit project owner authorization, this focused corrective audit addresses two primary integrity concerns identified during review of the Phase 7.1 dynamic orchestration implementation:
1. **Malformed Agent Output Integrity**: Ensuring that empty, invalid, missing-field, or wrong-type outputs from LLM agent nodes never silently masquerade as valid structured deliverable content or verified upstream context.
2. **Runtime State Validation**: Replacing passive `TypedDict` type hinting with active Pydantic runtime enforcement (`DynamicPipelineStateModel`), ensuring strict validation of task identity, topology membership, completed-agent progression ordering, execution statuses, and terminal deliverable presence.

This audit preserves the approved dynamic orchestration architecture (`DynamicWorkflow`) and does not alter the underlying Phase 6 routing policies or Phase 5 evaluation admission gates.

---

## 2. Malformed Agent Output Behavior: Before vs. After

Prior to this audit, `safe_json_parse` caught parsing exceptions and returned default Pydantic model dumps with an attached `raw_fallback` text. However, downstream handling exhibited subtle integrity vulnerabilities:

| Scenario | Phase 7.1 Behavior (Before) | Phase 7.1.1 Corrected Behavior (After) |
| :--- | :--- | :--- |
| **Empty Output (`""`)** | Attempted `json.loads("")` -> crashed to fallback; lacked explicit validity flag. | Pre-checked in `safe_json_parse`. Instantly flags `is_valid=False`, `parse_error="Empty agent response text"`, `raw_fallback=""`. |
| **Malformed JSON / Syntax Errors** | Stored in `raw_fallback`; model dump lacked explicit `is_valid` flag. | Pydantic schemas inherit `AgentOutputBase`. Explicitly sets `is_valid=False`, `parse_error=str(exc)`, `raw_fallback=clean_text`. |
| **Wrong Data Types / Non-Dict JSON** | Schema validation failed to default dump; downstream had no programmatic boolean flag. | Verified `isinstance(data, dict)`. Fails validation, sets `is_valid=False`, captures field validation diagnostics. |
| **Upstream Researcher Malformed** | Upstream facts dumped as empty list or raw text; Analyst could mistake for genuine empty research. | Analyst checks `r_out.get("is_valid") is False`. Prompt explicitly informs Analyst that upstream facts are unverified. |
| **Upstream Analyst Malformed** | Analyst recommendations dumped as empty dict; Writer received ambiguous context. | Writer checks `a_out.get("is_valid") is False`. Prompt explicitly informs Writer that analytical recommendations are unverified. |
| **Writer Deliverable Malformed** | **Vulnerability**: Writer node assigned `content = parsed.get("content") or parsed.get("raw_fallback")`. Malformed text was promoted to `final_output`! | **Strict Enforcement**: If `not is_valid`, `final_output` is strictly `None`. Workflow halts immediately with `status="FAILED"` and `execution_status="FAILED"`. Raw text is kept in `writer_output["raw_fallback"]` for diagnostic audit only. |
| **Reviewer Output Malformed** | Reviewer fallback defaulted `passed=False`, but status was not strictly short-circuited. | Explicitly sets `parsed_data["passed"] = False`, `status="MALFORMED_OUTPUT"`, `execution_status="FAILED"`. Malformed review cannot pass. |
| **Agent Exception in Node** | Caught; latency measured; halts downstream nodes. | Preserved. Sets `status="FAILED"`, `execution_status="FAILED"`, records failed trace, subsequent nodes exit immediately. |

---

## 3. Runtime State Validation Implementation

Passive Python `TypedDict` declarations cannot enforce structural invariants at runtime. In `backend/agents/schemas.py`, active runtime validation is established via `DynamicPipelineStateModel` and `validate_dynamic_pipeline_state`:

### Invariant Checks Enforced
1. **Task Identity**: `task_prompt` must be non-empty and satisfy length $\ge 5$ characters.
2. **Experimental Condition**: `condition_id` must belong to the approved set `{"GROUP_A", "GROUP_B", "GROUP_C", "CUSTOM"}`.
3. **Topology Validation**:
   - `selected_topology` must be non-empty.
   - All agent IDs must belong to `{"Researcher", "Analyst", "Writer", "Reviewer"}`.
   - Zero duplicate agent invocations permitted.
   - **Writer Guarantee**: `"Writer"` must be present in every topology.
4. **Lifecycle Status Taxonomy**: Both `status` and `execution_status` must strictly be one of `{"PENDING", "RUNNING", "COMPLETED", "FAILED", "INCOMPLETE"}`.
5. **Completed-Agent Progression Ordering**:
   - `completed_agents` must match the exact ordered prefix of `selected_topology`.
   - Inverted or skipped sequences (e.g. `["Analyst", "Researcher"]` when topology is `["Researcher", "Analyst", "Writer"]`) trigger an immediate `RuntimeStateValidationError`.
6. **Final Deliverable Validity**:
   - If execution status is `COMPLETED`, `final_output` must be a non-empty string.
   - If execution status is `FAILED` with zero completed agents, `final_output` cannot exist.

---

## 4. Evaluation Boundary Verification

The execution results from `DynamicWorkflow` feed directly into `backend/routes/tasks.py` and the Phase 5 evaluation pipeline:

```
+-------------------------------------------------------------+
|                      DynamicWorkflow                        |
|                                                             |
|   [Writer Output is Valid]       [Writer Output Malformed]  |
|            |                                 |              |
|            v                                 v              |
|   final_output = deliverable         final_output = None    |
|   status = "COMPLETED"               status = "FAILED"      |
+-------------------------------------------------------------+
             |                                 |
             v                                 v
+-----------------------------+   +---------------------------+
|  Deterministic Constraints  |   | Deterministic Constraints |
|  output_text = deliverable  |   | output_text = None        |
|  C_rules in [0.0, 1.0]      |   | C_rules = 0.0             |
+-----------------------------+   +---------------------------+
             |                                 |
             v                                 v
+-----------------------------+   +---------------------------+
| Operational Task Synthesizer|   |Operational TaskSynthesizer|
| R_pipeline = 1              |   | R_pipeline = 0            |
| Task Success: Conditional   |   | Task Success: FALSE       |
| Reason: PASS / FAIL         |   | Reason: FAILED_PIPELINE   |
+-----------------------------+   +---------------------------+
```

### Key Verification Points
- **Zero False Successes**: A malformed Writer or Reviewer output causes $R_{\text{pipeline}} = 0$, guaranteeing that `synthesize_task_success` returns `task_success = False` and `task_success_reason = "FAILED_PIPELINE_TERMINATION"`.
- **Evaluator Integrity**: The evaluation engine (`evaluate_deterministic_constraints`, `evaluate_rubric_quality`, `synthesize_task_success`) remains authoritative and unchanged.
- **Historical Evidence Admission**: The seven admission gates continue to govern all historical experience store updates. Only valid, automated Group C calibration runs meeting all seven gates can update historical performance tables.

---

## 5. Verification and Test Results

A dedicated audit suite of 15 tests was added to `backend/tests/test_dynamic_orchestration.py`:

| Test | Objective | Outcome |
| :--- | :--- | :--- |
| `test_01_malformed_researcher_output` | Researcher output marked `is_valid=False`, trace `MALFORMED_OUTPUT`, raw text preserved | **PASSED** |
| `test_02_malformed_analyst_output` | Analyst output marked `is_valid=False`, trace `MALFORMED_OUTPUT` | **PASSED** |
| `test_03_malformed_writer_output` | Writer malformed -> `final_output=None`, status `FAILED`, fails closed | **PASSED** |
| `test_04_malformed_reviewer_output` | Reviewer malformed -> `passed=False`, status `FAILED`, review rejected | **PASSED** |
| `test_05_empty_agent_output` | Empty string -> `is_valid=False`, `parse_error='Empty agent response text'` | **PASSED** |
| `test_06_missing_required_output_fields` | Non-dict JSON -> captures parse error, rejects structured output | **PASSED** |
| `test_07_wrong_output_data_types` | Invalid data types caught by Pydantic validation -> `is_valid=False` | **PASSED** |
| `test_08_downstream_behavior_after_malformed` | Analyst receives unverified facts notice; Writer failure halts Reviewer | **PASSED** |
| `test_09_final_output_validity` | Completed state requires non-empty `final_output`; failure forces `None` | **PASSED** |
| `test_10_failed_execution_eval_rejection` | Failed execution yields `task_success=False` in operational synthesizer | **PASSED** |
| `test_11_invalid_initial_shared_state` | State model rejects invalid statuses with `RuntimeStateValidationError` | **PASSED** |
| `test_12_missing_task_identity` | Prompts shorter than 5 characters rejected by runtime state validator | **PASSED** |
| `test_13_invalid_topology_in_initial_state` | Rejects missing Writer and unregistered agent IDs at runtime | **PASSED** |
| `test_14_inconsistent_completed_agent_order` | Rejects inverted or non-prefix completed-agent sequences | **PASSED** |
| `test_15_valid_execution_compatibility` | Valid pipeline execution passes state validation and evaluation | **PASSED** |

### Execution Metrics
- **Dynamic Orchestration Suite (35 tests total)**: `pytest backend/tests/test_dynamic_orchestration.py -v` -> **35 passed in 0.21s**.
- **Full Backend Regression Suite**: `pytest backend/tests -q` -> **342 passed in 2.93s** (zero failures, zero regressions).

---

## 6. Safety and Boundary Checklist

- [x] **Frozen Documents 12–18**: Verified strictly untouched.
- [x] **Database Safety**: Production database `aether_db` strictly untouched; all tests run on `aether_test_db:5433`.
- [x] **Manifest Absence**: `metadata/scheduled_manifest_v1.0.json` strictly absent (`False`).
- [x] **Git Cleanliness**: Zero staged changes (`git diff --cached` clean).
- [x] **Local Inference**: Zero live LLM calls made (deterministic `MockOllamaClient` used).

