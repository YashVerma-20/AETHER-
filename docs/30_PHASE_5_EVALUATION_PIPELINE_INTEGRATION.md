# AETHER — Phase 5 Evaluation Pipeline Integration (Milestone 1)

**Document Reference:** `docs/30_PHASE_5_EVALUATION_PIPELINE_INTEGRATION.md`  
**Phase:** Phase 5 — Evaluation and Metrics Engine  
**Status:** IMPLEMENTED AND VERIFIED  
**Date:** November 5, 2026  
**Git Baseline:** `e99fbca9700f643fe772b0f8e5075b972f5f1245`  
**Isolated Database:** `aether_test_db` on TCP port 5433  

---

## 1. Overview and Integration Scope

Prior to this milestone, the Phase 5 evaluation engine modules (deterministic constraints, 4D rubric evaluation, task success synthesizer, evaluation persistence service, task-level aggregator, and historical performance worker) existed as independent, verified components. However, they were not connected to the live API execution endpoint [`backend/routes/tasks.py:execute_task`](file:///d:/AETHER/backend/routes/tasks.py#L61). Consequently, runtime pipeline executions did not produce `EvaluationResult` records, did not compute cell-level `TaskEvaluationAggregate` records, and did not inform the empirical experience store (`HistoricalPerformanceRecord`).

Milestone 1 connects the runtime task execution lifecycle directly to the Phase 5 evaluation infrastructure in strict compliance with the frozen research specifications (Documents 12–18) and transactional isolation invariants.

---

## 2. Integrated Execution Lifecycle

Every execution request through `POST /api/tasks/execute` follows an 11-step deterministic lifecycle:

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                        INTEGRATED EXECUTION & EVALUATION LIFECYCLE                     │
└────────────────────────────────────────────────────────────────────────────────────────┘

 [1. Client Request] ──► [2. Validate & Start Timers (UTC + perf_counter)]
                                     │
                                     ▼
                        [3. Execute Multi-Agent Graph] ──► (Agent Node Traces)
                                     │
                                     ▼
                        [4. Extract Telemetry & Outputs]
                                     │
                                     ▼
                        [5. Deterministic Constraints (M-02: C_rules)]
                                     │
                                     ▼
                        [6. Qualitative 4D Rubric (M-04: Q_out)]
                                     │
                                     ▼
                        [7. Task Success Synthesis (M-03: S_task)]
                                     │
                                     ▼
                        [8. Persist Run & EvaluationResult (Atomic DB Lock)]
                                     │
                                     ▼
                        [9. Incremental Cell Aggregation (TSR, Coverage, J_eff)]
                                     │
                                     ▼
                        [10. Historical Memory Worker (Group C Calibration Only)]
                                     │
                                     ▼
                        [11. Return Structured API Response (Telemetry + Diagnostics)]
```

### Detailed Lifecycle Steps:
1. **Request Acceptance & Validation:** Validates [`TaskExecutionRequest`](file:///d:/AETHER/backend/schemas.py#L31) payload (prompt, category, complexity, protocol_split, condition_id, deterministic_constraints, rubric_scores, batch_id).
2. **Timing Initialization:** Records true UTC calendar start timestamp via `datetime.now(timezone.utc)` and initiates high-resolution monotonic duration measurement via `time.perf_counter()`.
3. **Pipeline Execution:** Dispatches execution to `BaselineWorkflow().run(...)` (or future dynamic topologies). If a crash or timeout occurs, failure is trapped gracefully and converted to `status="FAILED"`.
4. **Telemetry Capture:** Captures agent execution traces, token usage ($C_{\text{token}}$ per agent), node latencies, and final deliverable text.
5. **Deterministic Constraint Evaluation ($M_2$):** Invokes `evaluate_deterministic_constraints(output_text, constraints)` checking word limits, forbidden terms, required terms, JSON syntax, and Python AST syntax.
6. **Qualitative Rubric Evaluation ($M_4$):** Evaluates discrete anchors $\{0.00, 0.25, 0.50, 0.75, 1.00\}$ across Correctness (0.35), Completeness (0.25), Coherence (0.20), and Relevance (0.20). Sourced from `rubric_scores` or reviewer output. Under frozen null-propagation rules, missing dimensions yield $Q_{\text{out}} = \text{None}$ without weight renormalization.
7. **Task Success Synthesis ($M_3$):** Invokes `synthesize_task_success(r_pipeline, c_rules, q_out)` applying discrete operational precedence:
   - $R_{\text{pipeline}} = 0 \rightarrow S_{\text{task}} = \text{False}$ (`"FAILED_PIPELINE_TERMINATION"`)
   - $C_{\text{rules}} = \text{None} \rightarrow S_{\text{task}} = \text{None}$ (`"INDETERMINATE_MISSING_CONSTRAINT_EVALUATION"`)
   - $C_{\text{rules}} < 0.85 \rightarrow S_{\text{task}} = \text{False}$ (`"FAILED_DETERMINISTIC_CONSTRAINTS"`)
   - $Q_{\text{out}} = \text{None} \rightarrow S_{\text{task}} = \text{None}$ (`"INDETERMINATE_MISSING_QUALITY_EVALUATION"`)
   - $Q_{\text{out}} < 0.70 \rightarrow S_{\text{task}} = \text{False}$ (`"FAILED_OUTPUT_QUALITY"`)
   - All satisfied $\rightarrow S_{\text{task}} = \text{True}$ (`"PASSED"`)
8. **Evaluation Persistence:** Invokes `persist_evaluation_result(...)` acquiring an exclusive row lock (`FOR UPDATE`) on the parent `ExperimentalRun`, allocating a monotonic sequence number, and writing an immutable `EvaluationResult` record.
9. **Task-Level Aggregation:** Invokes `aggregate_task_condition(...)` to incrementally recompute the 5-state accounting ($N_{\text{scheduled}} = N_{\text{succ}} + N_{\text{fail}} + N_{\text{indet}} + N_{\text{unobs}} + N_{\text{aband}}$), Task Success Rate (TSR), Evaluation Coverage, mean/std metrics, and the Baseline-Normalized Efficiency Index ($J_{\text{eff}}$ capped at 10.0).
10. **Historical Memory Store Update:** Sourced strictly when `condition_id == "GROUP_C"` and `protocol_split == "CALIBRATION"`. Invokes `process_run_for_historical_store(...)` which evaluates all Seven Mandatory Eligibility Gates under row lock before updating empirical performance partitions.
11. **Structured Response Generation:** Returns [`TaskExecutionResponse`](file:///d:/AETHER/backend/schemas.py#L88) enriched with run identity, timing, tokens, [`EvaluationSummary`](file:///d:/AETHER/backend/schemas.py#L58), [`TaskAggregateSummary`](file:///d:/AETHER/backend/schemas.py#L75), and [`HistoricalUpdateSummary`](file:///d:/AETHER/backend/schemas.py#L90).

---

## 3. Services and Integration Points

| Service / Interface | File Path | Function / Method | Role in Pipeline |
| :--- | :--- | :--- | :--- |
| **Deterministic Constraint Evaluator** | `backend/evaluation/constraints.py` | `evaluate_deterministic_constraints` | Metric $M_2$ compliance checking ($C_{\text{rules}}$). |
| **Rubric Quality Evaluator** | `backend/evaluation/rubric.py` | `evaluate_rubric_quality` | Metric $M_4$ composite quality scoring ($Q_{\text{out}}$). |
| **Task Success Synthesizer** | `backend/evaluation/synthesizer.py` | `synthesize_task_success` | Metric $M_3$ discrete ternary gate ($S_{\text{task}}$). |
| **Evaluation Persistence Service** | `backend/evaluation/persistence.py` | `persist_evaluation_result` | Immutable record creation with row locking and monotonic sequences. |
| **Task-Level Aggregator** | `backend/evaluation/aggregator.py` | `aggregate_task_condition` | Incremental 5-state accounting and cell statistics ($J_{\text{eff}}$, TSR). |
| **Historical Performance Worker** | `backend/evaluation/historical_worker.py` | `process_run_for_historical_store` | Seven-gate eligibility validation and empirical experience update. |

---

## 4. Critical Research Safeguards Enforced

1. **Non-Penalization of Missing Evaluation:**
   - Incomplete or absent rubric evaluation yields $S_{\text{task}} = \text{None}$ (`"INDETERMINATE_MISSING_QUALITY_EVALUATION"`).
   - In `TaskEvaluationAggregate`, indeterminate runs increment `indeterminate_evaluations_count`, leaving `failed_evaluations_count = 0`.
2. **Evaluator Status Separation:**
   - `EvaluationResult.status` captures evaluator execution integrity (`"SUCCESS"`, `"FAILED"`, `"INCOMPLETE"`).
   - `EvaluationResult.task_success` captures target deliverable success (`True`, `False`, `None`).
   - An evaluator failure does not falsely brand the agent as failing, and an agent crash does not mark evaluation as broken.
3. **Strict Historical Isolation:**
   - Group A and Group B runs are permanently barred from updating `historical_performance_records` (Gate 1).
   - Group C runs on held-out tasks are unconditionally rejected (Gate 2).
   - Only Group C calibration runs passing all seven gates are admitted into historical memory.
4. **Latency Derivation Exclusivity ($M_5$):**
   - $M_5$ derives strictly from `(completed_at - started_at)` calendar timestamps.
   - Zero fallback to legacy `PerformanceMeasurement.wall_clock_ms`.
   - Capped at 180,000 ms timeout ceiling.
5. **Token Accounting Integrity ($M_6$):**
   - Cumulative token usage is strictly summed across all `AgentExecutionRecord` traces for the run.
   - Preserves `None` when raw token data is absent; never fabricates counts.

---

## 5. Failure-Mode Handling and Boundaries

| Failure Point | System Response | Transaction & State Outcome |
| :--- | :--- | :--- |
| **Agent Pipeline Crash** | Trapped in `execute_task`; sets `overall_status="FAILED"`. | Run persisted with `status="FAILED"`; evaluation persisted with `task_success=False`, `pipeline_completion=False`. Counted in cell aggregate as failed. |
| **Evaluator Exception** | Trapped during evaluation; sets `evaluator_status="FAILED"`. | Evaluation persisted with `status="FAILED"`, `task_success=None`. Aggregate tallies run as indeterminate. Historical worker rejects run (Gate 4). |
| **DB Persistence Failure** | Entire outer transaction rolled back via `db.rollback()`. | Zero orphan records created; response returns HTTP 200 with clear diagnostic `error_message`. |
| **Aggregation Exception** | Trapped in nested block; logged with error level. | Run and evaluation records remain safely committed; aggregation error recorded without crashing execution response. |
| **Historical Worker Exception** | Trapped in savepoint; rolls back only worker operations. | Run and evaluation committed cleanly; `historical_update.status` returns `"ERROR"`. |

---

## 6. Verification and Test Results

The integrated evaluation pipeline was verified across unit, regression, and database integration test suites against the isolated `aether_test_db` on TCP port 5433:

```
============================= test session starts =============================
platform win32 -- Python 3.13.1, pytest-9.2.0, pluggy-1.7.0
rootdir: D:\AETHER
plugins: anyio-4.15.1, langsmith-0.14.16, asyncio-1.4.1

backend/tests/test_baseline_pipeline.py          11 PASSED
backend/tests/test_database_isolation.py         18 PASSED
backend/tests/test_evaluation_integration.py     10 PASSED
backend/tests/test_evaluation_unit.py            36 PASSED
backend/tests/test_foundation.py                 15 PASSED
backend/tests/test_historical_worker.py          25 PASSED
backend/tests/test_persistence_models.py         16 PASSED
backend/tests/test_persistence_services.py       25 PASSED
backend/tests/test_telemetry_consistency.py      12 PASSED

============================= 153 passed in 1.64s =============================
```

### Key Integration Scenarios Verified in `test_evaluation_integration.py`:
1. `test_successful_execution_creates_run_and_evaluation_records`: Full record linkage across `Task`, `ExperimentalRun`, `AgentExecutionRecord`, `PerformanceMeasurement`, `EvaluationResult`, and `TaskEvaluationAggregate`.
2. `test_failed_execution_pipeline_crash_represented_correctly`: Operational crash produces `FAILED_PIPELINE_TERMINATION` and correctly tallies in cell aggregate.
3. `test_missing_evaluation_not_converted_to_task_failure`: Absence of rubric scores yields `INDETERMINATE_MISSING_QUALITY_EVALUATION` with zero false failure penalties.
4. `test_deterministic_constraint_failure_handling`: Constraint violations trigger `FAILED_DETERMINISTIC_CONSTRAINTS`.
5. `test_quality_score_failure_handling`: Below-threshold quality triggers `FAILED_OUTPUT_QUALITY`.
6. `test_group_a_and_group_b_cannot_update_group_c_historical_memory`: Non-adaptive runs cannot touch historical experience store.
7. `test_group_c_calibration_eligibility_enforced`: Group C calibration runs update empirical partitions with source run traceability.
8. `test_held_out_tasks_cannot_update_historical_memory`: Gate 2 rejection permanently blocks held-out task contamination.
9. `test_duplicate_evaluation_persistence_handled_safely`: Monotonic sequence allocation allocates sequential records under row lock.
10. `test_aggregation_updated_incrementally_across_runs`: Successive runs correctly increment cell counts, update means, and recalculate coverage.

---

## 7. Known Limitations and Next Phase Dependencies

1. **Topological Invariance in Milestone 1:** The execution endpoint currently invokes the fixed baseline pipeline (`Researcher -> Analyst -> Writer -> Reviewer`). Dynamic topology execution will be introduced in Phase 7 (`Dynamic LangGraph Assembly`).
2. **Phase 6 Decision Engine Dependency:** When `condition_id == "GROUP_C"` is executed, the decision record currently records the nominal 4-agent chain. Phase 6 will replace this with dynamic capability registry selection and history-informed Pareto/Thompson sampling.

