# Phase 5 — Evaluation Engine Test Strategy

## Document Metadata
- **Document ID:** `docs/16_PHASE_5_TEST_STRATEGY.md`
- **Phase:** Phase 5 — Evaluation and Metrics Engine
- **Task Reference:** Task 5.2 — Test Harness and Migration Preparation
- **Author:** AETHER Research & Development Team (Antigravity)
- **Status:** Draft / Implementation Strategy
- **Baseline Git Checkpoint:** `793ae78c7bfedcd7433dacf350116371dfa07220`
- **Authoritative Specifications:**
  - `docs/12_PHASE_5_EVALUATION_SPECIFICATION.md`
  - `docs/13_PHASE_5_METRIC_DICTIONARY.md`
  - `docs/14_PHASE_5_EVALUATION_RUBRIC.md`
  - `docs/15_PHASE_5_EVALUATION_ENGINE_ARCHITECTURE.md`

---

## 1. Executive Summary and Test Architecture

This test strategy establishes a rigorous, implementation-ready verification harness for the AETHER Phase 5 Evaluation and Metrics Engine. The evaluation engine is responsible for computing research-grade metrics across 540 scheduled experimental executions, enforcing strict experimental isolation between Groups A, B, and C, ensuring tamper-proof append-only evaluation versioning, and managing concurrency-safe batch finalization.

### 1.1 Core Testing Principles
1. **Zero Production Contamination:** Test suites must never execute destructive operations against production data or contaminate historical memory with unverified synthetic artifacts.
2. **Deterministic-First:** The vast majority of unit and integration tests must run deterministically using fixed fixtures, mathematical property checks, and mock clients, without requiring local model execution.
3. **Hardware-Conscious Isolation:** Designed specifically for execution on resource-constrained development hardware (Intel Core i5-13550H, 16 GB RAM, no dedicated GPU), separating lightweight pure-python tests from PostgreSQL integration and optional sequential LLM-judge trials.
4. **Research-Protocol Fidelity:** Every test assertion is directly anchored to frozen specifications in Documents 12, 13, 14, and 15. No metric definition, formula, rubric weight, or threshold may be mocked or altered to bypass a test failure.

```
+---------------------------------------------------------------------------------------+
|                                  TEST ARCHITECTURE                                    |
+---------------------------------------------------------------------------------------+
|  Layer 1: Pure Unit Tests (Fast, In-Memory, No DB, No Ollama)                         |
|  - Rubric formulas, weights (0.35, 0.25, 0.20, 0.20), discrete anchor checks          |
|  - Deterministic constraint rules (AST, schema, keywords, lengths)                    |
|  - Task success matrix M-03 (ternary gate S_task in {1, 0, null})                     |
|  - Metric calculations (J_eff, token aggregations, latency capping)                   |
+---------------------------------------------------------------------------------------+
                                           |
+---------------------------------------------------------------------------------------+
|  Layer 2: Database Integration Tests (Isolated PostgreSQL 17 on port 5433)            |
|  - Append-only evaluation versioning and monotonic sequence allocation               |
|  - Database-level unique index enforcement: (run_id, evaluator_type, sequence)        |
|  - Parent run row locking (`SELECT id FROM experimental_runs ... FOR UPDATE`)         |
|  - Historical store controlled worker: Group C calibration-only isolation             |
|  - Replicate identity mapping (task_id, condition_id, run_number)                    |
+---------------------------------------------------------------------------------------+
                                           |
+---------------------------------------------------------------------------------------+
|  Layer 3: Batch Lifecycle & Concurrency Tests (PostgreSQL-Backed)                     |
|  - Tier 1: Parent batch lock (`SELECT id FROM experiment_batches ... FOR UPDATE`)    |
|  - Dispatch freeze: rejection of new runs when batch is FINALIZING / FINALIZED        |
|  - Tier 2: Row-level active run reconciliation (unresolved -> ABANDONED)              |
|  - Race condition resolution: concurrent worker completion vs finalizer lock          |
|  - Schedule manifest reconciliation against M_scheduled (N=540)                       |
|  - Atomic accounting identity validation and rollback contract (batch remains OPEN)   |
+---------------------------------------------------------------------------------------+
                                           |
+---------------------------------------------------------------------------------------+
|  Layer 4: API & Regression Tests (FastAPI TestClient + Phase 3/4 Suite)               |
|  - Endpoints: POST /api/evaluation/evaluate-run, GET /api/evaluation/task-summary    |
|  - Pydantic DTO schema validation, TaskConditionSummary (batch_finalized defaults F)  |
|  - Full regression of Phase 3 health diagnostics and Phase 4 baseline pipeline       |
+---------------------------------------------------------------------------------------+
                                           |
+---------------------------------------------------------------------------------------+
|  Layer 5: Optional LLM-as-Judge Integration Tests (Live Ollama, Sequential Only)      |
|  - Single-model prompt execution (qwen2.5:7b-instruct-q4_K_M, Temp=0.0, Seed=42)     |
|  - Parsing robustness, JSON extraction, and fallback handling                         |
+---------------------------------------------------------------------------------------+
```

---

## 2. Test Categories and Implementation-Ready Matrix

### Group A: Rubric Evaluation Tests (Deterministic Unit)
*Objective:* Verify rubric quality evaluation adheres strictly to frozen weights, dimensions, discrete anchor scales, and null-propagation rules without silent renormalisation.

| Test ID | Test Case Name | Objective / Assertion | Expected Result | Input Fixtures |
|---|---|---|---|---|
| `TEST-RUBRIC-01` | `test_composite_quality_frozen_weights` | Assert $Q_{\text{out}} = 0.35\cdot\text{corr} + 0.25\cdot\text{comp} + 0.20\cdot\text{coh} + 0.20\cdot\text{rel}$ on valid anchor combinations. | Exact float arithmetic matching formula. | Anchors $\{0.00, 0.25, 0.50, 0.75, 1.00\}$. |
| `TEST-RUBRIC-02` | `test_composite_quality_missing_dimension_yields_null` | If any single dimension is `null` (e.g. relevance omitted), $Q_{\text{out}}$ must evaluate to `null`. | $Q_{\text{out}} = \text{null}$. | 3 anchors present, 1 anchor missing. |
| `TEST-RUBRIC-03` | `test_no_silent_weight_renormalisation` | Verify that missing a dimension does NOT re-divide remaining weights by 0.80 or 0.75. | No partial composite; returns `null`. | Partial dimensions. |
| `TEST-RUBRIC-04` | `test_rubric_anchor_discrete_values_validation` | Reject scores that do not belong to the discrete set $\{0.00, 0.25, 0.50, 0.75, 1.00\}$ (e.g., $0.60$ or $0.85$). | `ValueError` / validation failure. | Off-anchor float inputs. |
| `TEST-RUBRIC-05` | `test_rubric_out_of_range_rejection` | Reject scores outside $[0.0, 1.0]$ (e.g., $-0.25$, $1.25$). | `ValueError` / HTTP 422. | Out-of-bounds float inputs. |
| `TEST-RUBRIC-06` | `test_evaluator_type_distinction` | Ensure scoring engine distinguishes `AUTOMATED`, `HUMAN`, and `ADJUDICATED` pathways with appropriate metadata. | Correct metadata tagging; human requires `evaluator_id`. | Mock evaluator invocations. |

### Group B: Evaluation Persistence & Concurrency Tests (PostgreSQL Integration)
*Objective:* Verify that evaluation results are immutable, append-only, strictly sequenced, and isolated across evaluator types.

| Test ID | Test Case Name | Objective / Assertion | Expected Result | Input Fixtures |
|---|---|---|---|---|
| `TEST-PERSIST-01` | `test_append_only_immutability` | Verify that existing `evaluation_results` rows cannot be updated or deleted. | DB write rejects UPDATE/DELETE (via trigger/rules or app contract). | Existing evaluation row. |
| `TEST-PERSIST-02` | `test_sequential_evaluation_numbering` | Successive evaluations for same `(run_id, evaluator_type)` receive monotonic sequences $1, 2, 3\dots$. | `evaluation_sequence` increments by 1. | 3 consecutive evaluations for run $R_1$. |
| `TEST-PERSIST-03` | `test_unique_sequence_constraint_enforcement` | Attempting to insert duplicate `(run_id, evaluator_type, evaluation_sequence)` raises DB integrity error. | `IntegrityError` (unique constraint `ix_eval_results_run_type_seq`). | Duplicate sequence insertion. |
| `TEST-PERSIST-04` | `test_parent_run_row_locking_concurrency` | Concurrent evaluation requests serialize via `SELECT id FROM experimental_runs WHERE id = :run_id FOR UPDATE`. | Zero sequence collisions; sequential allocation. | 5 concurrent threads on same `run_id`. |
| `TEST-PERSIST-05` | `test_independent_latest_valid_result_selection` | Latest `AUTOMATED`, `HUMAN`, and `ADJUDICATED` evaluations are selected strictly independently with zero cross-type substitution. | Independent records retrieved per type; no fallback. | Multi-sequence mixed-type rows. |
| `TEST-PERSIST-06` | `test_human_duplicate_submission_conflict` | Re-submitting scores for the same human auditor on the same run returns HTTP 409 Conflict. | HTTP 409 Conflict raised. | Existing human score from `auditor_01`. |
| `TEST-PERSIST-07` | `test_parent_run_deletion_blocked_by_restrict` | Attempting to delete an `ExperimentalRun` with attached `EvaluationResult` records is blocked by PostgreSQL foreign key constraint (`ON DELETE RESTRICT`), raising an `IntegrityError` and protecting evaluation provenance. | `IntegrityError` raised; run and evaluations remain untouched. | Existing run with associated evaluation results. |

### Group C: Aggregation & Operational Accounting Tests (Unit & DB)
*Objective:* Verify task-level aggregation over $R=3$ repetitions, partial cell handling, and the distinction between operational metrics and Pareto eligibility.

| Test ID | Test Case Name | Objective / Assertion | Expected Result | Input Fixtures |
|---|---|---|---|---|
| `TEST-AGGR-01` | `test_aggregation_all_three_completed` | All 3 repetitions completed $\implies$ `aggregation_status = COMPLETE`, means computed over $N=3$, `pareto_eligible = True`. | Status `COMPLETE`, valid means. | 3 runs with status `COMPLETED`. |
| `TEST-AGGR-02` | `test_aggregation_one_failed_two_completed` | 2 completed, 1 pipeline failure $\implies$ `aggregation_status = PARTIAL`, `failed_count = 1`, `pareto_eligible = False`. | Status `PARTIAL`, Pareto ineligible. | 2 `COMPLETED`, 1 `FAILED` runs. |
| `TEST-AGGR-03` | `test_aggregation_zero_completed_all_failed` | 3 pipeline failures $\implies$ `aggregation_status = UNAVAILABLE`, quality/latency means are `null`, `pareto_eligible = False`. | Status `UNAVAILABLE`, null means. | 3 `FAILED` runs. |
| `TEST-AGGR-04` | `test_aggregation_null_telemetry_handling` | Completed runs with missing token counts or latencies $\implies$ aggregates compute over non-null subset; Pareto ineligible if any mean is null. | Non-null subset means; `pareto_eligible = False`. | Completed runs with partial telemetry. |
| `TEST-AGGR-05` | `test_pareto_dominance_strict_eligibility` | Pareto dominance comparison ($X \succ_i Y$) evaluates only between cells where both are `pareto_eligible == True`. | Dominance computed; ineligible cells skipped ($N_{\text{unavail}}$ tallied). | Mixed eligible and partial cells. |
| `TEST-AGGR-06` | `test_efficiency_index_calculation` | Compute $J_{\text{eff}} = \bar{Q}_{\text{task}} \times (T_{\text{ref}} / \bar{T}_{\text{task}})$; verify null if either input mean is null. | Correct scalar or `null`. | Task means with $T_{\text{ref}} = 30000$ ms. |

### Group D: Research-Protocol & Data Isolation Tests
*Objective:* Enforce non-negotiable boundaries separating Group A, B, and C, and prevent calibration/held-out data leakage.

| Test ID | Test Case Name | Objective / Assertion | Expected Result | Input Fixtures |
|---|---|---|---|---|
| `TEST-ISOL-01` | `test_group_a_no_historical_lookup` | Group A pipeline execution verifies selection policy is `FIXED_PIPELINE` and makes zero queries to `historical_performance_records`. | Zero historical queries emitted. | Group A task execution. |
| `TEST-ISOL-02` | `test_group_b_rule_based_no_historical_lookup` | Group B selection executes deterministic rules only and makes zero historical retrieval calls. | Zero historical queries emitted. | Group B task execution. |
| `TEST-ISOL-03` | `test_group_c_calibration_only_read` | Group C historical reads filter strictly by `protocol_origin == 'CALIBRATION'`. Held-out outcomes are never read. | Query contains `protocol_origin = 'CALIBRATION'`. | Group C selection query. |
| `TEST-ISOL-04` | `test_historical_store_worker_eligibility_gates` | Background store worker rejects Group A, Group B, held-out runs, non-automated scores, and incomplete telemetry. | Rejected updates logged; zero writes. | Disallowed run candidates. |
| `TEST-ISOL-05` | `test_historical_store_duplicate_prevention` | Attempting to add an already processed `run_id` into `source_run_ids` of a historical aggregate is rejected. | Duplicate detected; record unchanged. | Run ID already in `source_run_ids`. |
| `TEST-ISOL-06` | `test_human_audit_historical_leakage_rejection` | Evaluation records with `evaluator_type IN ('HUMAN', 'ADJUDICATED')` are strictly blocked from entering historical memory. | Worker skips human scores completely. | Human evaluation records. |

### Group E: Batch Lifecycle, Concurrency & Rollback Tests (PostgreSQL-Backed)
*Objective:* Verify two-tier batch finalization, dispatch freeze, manifest reconciliation, worker race handling, and atomic rollback semantics.

| Test ID | Test Case Name | Objective / Assertion | Expected Result | Input Fixtures |
|---|---|---|---|---|
| `TEST-BATCH-01` | `test_batch_dispatch_allowed_when_open` | When `experiment_batches.status == 'OPEN'`, worker dispatch and `experimental_runs` creation succeed. | Run created with valid `batch_id`. | Open batch record. |
| `TEST-BATCH-02` | `test_batch_dispatch_frozen_when_finalizing` | When batch transitions to `FINALIZING`, concurrent run creation requests fail with `BatchClosedError` (HTTP 409). | Insertion blocked; dispatch rejected. | Batch in `FINALIZING` state. |
| `TEST-BATCH-03` | `test_batch_finalization_parent_locking` | Finalizer acquires `SELECT id, status FROM experiment_batches ... FOR UPDATE` before reconciling active runs. | Serialization guaranteed across workers. | Concurrent finalization attempts. |
| `TEST-BATCH-04` | `test_active_runs_transition_to_abandoned` | Non-terminal runs (`PENDING`, `RUNNING`) at finalization boundary transition to `status = 'ABANDONED'` with reason `ABANDONED_EXECUTION_UNRESOLVED_AT_FINALIZATION`. | Status `ABANDONED`, not failure ($S_{\text{task}} \neq 0$). | In-flight active runs. |
| `TEST-BATCH-05` | `test_worker_completion_race_worker_wins` | Worker commits `COMPLETED` before finalizer locks row $\implies$ run preserved in terminal state and evaluated normally. | Status `COMPLETED`, not abandoned. | Concurrent worker completion race. |
| `TEST-BATCH-06` | `test_worker_completion_race_finalizer_wins` | Finalizer commits `ABANDONED` first $\implies$ late worker completion matches 0 rows and is rejected with audit logging. | Status remains `ABANDONED`; late write rejected. | Late worker output write attempt. |
| `TEST-BATCH-07` | `test_schedule_manifest_reconciliation_unobserved` | Missing replicates from frozen manifest $\mathcal{M}_{\text{scheduled}}$ (`metadata/scheduled_manifest_v1.0.json`, $N=540$) are classified as `UNOBSERVED`. New inserts cannot race due to dispatch freeze. | Unobserved count matches missing replicates. | Partial batch with missing dispatches. |
| `TEST-BATCH-08` | `test_finalization_transaction_rollback_leaves_open` | Simulated failure (e.g. accounting mismatch or DB crash) rolls back transaction; batch status remains `OPEN`, `batch_finalized = False`. | Batch remains `OPEN`, state cleanly reverted. | Injected exception during finalization. |
| `TEST-BATCH-09` | `test_failed_finalization_independent_audit_logging` | Failed finalization attempt logs failure details to an independent audit record without mutating the rolled-back batch state. | Independent log entry created; batch `OPEN`. | Failed finalization attempt. |
| `TEST-BATCH-10` | `test_idempotent_finalization_retry` | After a rolled-back attempt, resolving the cause and retrying finalization succeeds, committing status `FINALIZED`. | Finalization succeeds on retry. | Retried finalization transaction. |
| `TEST-BATCH-11` | `test_schedule_manifest_integrity_and_versioning` | Verify loading of `metadata/scheduled_manifest_v1.0.json`, validating SHA-256 checksum, manifest version `v1.0`, exactly 540 entries, unique triples `(task_id, condition_id, replicate_index)`, and rejection of tampered/missing entries. | Validates 540 entries; detects tampered data. | Valid and tampered manifest artifacts. |

### Group F: Failure, Reliability & 5-State Accounting Tests
*Objective:* Verify the 5-state accounting identity and zero-denominator protection.

| Test ID | Test Case Name | Objective / Assertion | Expected Result | Input Fixtures |
|---|---|---|---|---|
| `TEST-ACCT-01` | `test_mutually_exclusive_5_state_accounting_identity` | Verify $N_{\text{scheduled\_runs}} = N_{\text{successful}} + N_{\text{failed}} + N_{\text{indeterminate}} + N_{\text{unobserved}} + N_{\text{abandoned}}$ across all cells ($R=3$, $N_{\text{total}}=540$). | Exact identity holds with zero unassigned units. | Synthetic cell with all 5 states present. |
| `TEST-ACCT-02` | `test_tsr_evaluable_denominator` | $\text{TSR} = N_{\text{successful}} / N_{\text{evaluable}} \times 100\%$, where $N_{\text{evaluable}} = N_{\text{successful}} + N_{\text{failed}}$. | Indeterminate and unobserved runs do not distort TSR. | $N_{\text{succ}}=1, N_{\text{fail}}=1, N_{\text{indet}}=1 \implies \text{TSR}=50\%$. |
| `TEST-ACCT-03` | `test_evaluation_coverage_frozen_denominator` | $\text{Coverage} = N_{\text{evaluable}} / N_{\text{scheduled\_runs}} \times 100\%$. Both unobserved and abandoned runs reduce coverage. | $N_{\text{eval}}=2, N_{\text{sched}}=3 \implies \text{Coverage}=66.7\%$. | Synthetic partial cells. |
| `TEST-ACCT-04` | `test_zero_denominator_safe_reporting` | When $N_{\text{evaluable}} = 0$, TSR reports `null / N/A`; when $N_{\text{scheduled\_runs}} = 0$, Coverage reports `null / N/A`. | Returns `None` / `null`, never division-by-zero crash. | Zero evaluable runs fixture. |
| `TEST-ACCT-05` | `test_unobserved_abandoned_never_agent_failures` | Assert that runs classified as `UNOBSERVED` or `ABANDONED` are never assigned $S_{\text{task}} = 0$ or counted as agent reasoning failures. | $S_{\text{task}}$ not assigned failure flag. | Absent and abandoned run records. |

### Group G: API Route and Contract Tests (FastAPI TestClient)
*Objective:* Validate new evaluation API endpoints, DTO serialization, and permission contracts.

| Test ID | Test Case Name | Objective / Assertion | Expected Result | Input Fixtures |
|---|---|---|---|---|
| `TEST-API-01` | `test_post_evaluate_run_automated_success` | `POST /api/evaluation/evaluate-run` with `AUTOMATED` evaluates terminal run and returns `EvaluationResultResponse`. | HTTP 200, valid sequence number, full scores. | Completed run ID. |
| `TEST-API-02` | `test_post_evaluate_run_non_terminal_rejection` | Attempting to evaluate a `PENDING` or `RUNNING` run returns HTTP 400. | HTTP 400 "Run not in terminal state". | Non-terminal run ID. |
| `TEST-API-03` | `test_post_evaluate_run_human_scores_required` | Submitting `evaluator_type = 'HUMAN'` without `human_scores` returns HTTP 422. | HTTP 422 Unprocessable Entity. | Payload missing `human_scores`. |
| `TEST-API-04` | `test_post_evaluate_run_automated_rejects_human_scores` | Submitting `evaluator_type = 'AUTOMATED'` with `human_scores` provided returns HTTP 400. | HTTP 400 "human_scores not permitted for AUTOMATED". | Mismatched payload. |
| `TEST-API-05` | `test_get_task_summary_success` | `GET /api/evaluation/task-summary/{task_id}` returns aggregate summary, per-run breakdown, and segregated evaluations. | HTTP 200, valid `TaskConditionSummary` DTO. | Evaluated task with runs. |
| `TEST-API-06` | `test_dto_batch_finalized_defaults_to_false` | Ensure `TaskConditionSummary.batch_finalized` defaults to `False` and cannot silently imply finalization if omitted. | `batch_finalized == False`. | Unfinalized summary DTO. |

### Group H: Regression Tests (Existing Phase 3 and Phase 4 Suite)
*Objective:* Ensure zero disruption to existing application endpoints, LangGraph orchestration, or persistence models.

| Test ID | Test Case Name | Target Source File | Verification Criterion |
|---|---|---|---|
| `TEST-REG-01` | `test_fastapi_app_startup` | `backend/tests/test_foundation.py` | FastAPI application lifespan and OpenAPI metadata pass. |
| `TEST-REG-02` | `test_health_endpoint` | `backend/tests/test_foundation.py` | `GET /health` returns HTTP 200 with status ok. |
| `TEST-REG-03` | `test_database_health_endpoint` | `backend/tests/test_foundation.py` | `GET /health/database` returns live PostgreSQL 17 status on port 5433. |
| `TEST-REG-04` | `test_models_and_relationship_validity` | `backend/tests/test_foundation.py` | Cascade deletions and relational mappings across all 8 tables pass. |
| `TEST-REG-05` | `test_experimental_runs_uniqueness_enforcement` | `backend/tests/test_foundation.py` | Database-level unique index `ix_runs_task_condition_runnum` enforced. |
| `TEST-REG-06` | `test_graph_construction_and_fixed_order` | `backend/tests/test_baseline_pipeline.py` | Fixed 4-agent LangGraph workflow constructed properly. |
| `TEST-REG-07` | `test_workflow_end_to_end_success` | `backend/tests/test_baseline_pipeline.py` | Mocked Ollama client executes complete pipeline without error. |
| `TEST-REG-08` | `test_api_execute_task_endpoint_success` | `backend/tests/test_baseline_pipeline.py` | `POST /api/tasks/execute` succeeds with telemetry. |

---

## 3. Fixture Strategy and Isolation Guarantees

### 3.1 Deterministic Mocking Patterns
To guarantee tests execute quickly, predictably, and without external dependencies:
1. **Mock LLM Evaluator:** A deterministic judge mock (`MockLLMJudge`) returns pre-defined discrete anchor assessments based on task prompt keys, bypassing Ollama network calls.
2. **Synthetic Telemetry Generator:** Utility functions construct synthetic `AgentExecutionRecord` and `ExperimentalRun` fixtures covering all operational failure states (`COMPLETED`, `FAILED`, `TIMED_OUT`) and token edge cases (nullable prompt/completion tokens).

### 3.2 Database Test Isolation
1. **Transactional Rollback:** Database integration tests execute within an outer transaction that rolls back at test teardown, preventing test data accumulation.
2. **Explicit Fixture Cleanup:** For tests requiring explicit transaction commits (such as concurrency tests or multi-session locking tests), fixtures use isolated UUID namespaces (`TEST-<uuid>`) and execute explicit cascading cleanup queries in a `finally` block.
3. **Dedicated Test Database Option:** For automated regression runners, tests can target a dedicated PostgreSQL database (e.g. `aether_test_db`) configured via environment variable `DATABASE_URL`, completely isolated from `aether_db`.

---

## 4. Test Environment Strategy & Execution Commands

### 4.1 Hardware Suitability (Intel Core i5-13550H, 16 GB RAM)
- **Unit & Property Tests:** Pure Python tests execute in $< 5$ seconds using negligible RAM ($< 150$ MB).
- **PostgreSQL Tests:** Database tests run against local PostgreSQL 17 on port 5433 using existing connection pooling settings (`DB_POOL_SIZE=5`, `DB_MAX_OVERFLOW=5`).
- **LLM Judge Tests:** If enabled, runs sequentially with concurrency limit 1. Never loads multiple models simultaneously into memory.

### 4.2 Verified Test Execution Commands

```bash
# 1. Run pure unit tests (fast, no database required)
pytest backend/tests/test_evaluation_unit.py -v

# 2. Run database integration tests (requires PostgreSQL on port 5433)
pytest backend/tests/test_evaluation_persistence.py backend/tests/test_evaluation_concurrency.py -v

# 3. Run existing Phase 3 and Phase 4 regression test suite
pytest backend/tests/test_foundation.py backend/tests/test_baseline_pipeline.py -v

# 4. Run entire non-LLM test suite with strict warnings enforcement
pytest backend/tests/ -k "not live_ollama" --strict-markers -v
```

---

## 5. Test Acceptance Criteria for Phase 5
Phase 5 testing is accepted if and only if:
1. 100% of pure unit tests pass deterministically.
2. 100% of persistence, concurrency, and batch lifecycle tests pass against local PostgreSQL.
3. Zero regressions in the existing Phase 3 (`test_foundation.py`) and Phase 4 (`test_baseline_pipeline.py`) test suites.
4. Concurrency tests demonstrate zero duplicate sequence allocations and zero race condition corruptions.
5. 5-state accounting identity holds exactly across all synthetic and executed batch configurations.
6. Referential integrity guarantees: Foreign key `ON DELETE RESTRICT` constraint prevents accidental parent run deletion when evaluation records exist (`TEST-PERSIST-07`).
7. Schedule manifest integrity: Finalization reconciles against the cryptographically verified frozen manifest `metadata/scheduled_manifest_v1.0.json` ($N=540$) (`TEST-BATCH-11`).

