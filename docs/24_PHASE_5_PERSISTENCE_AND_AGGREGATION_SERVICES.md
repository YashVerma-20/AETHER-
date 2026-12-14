# Phase 5 — Persistence and Aggregation Service Layer Implementation

## 1. Executive Summary & Implementation Baseline

Task 5.4.3 establishes the service layer for offline evaluation persistence, experiment batch lifecycle management, task-level aggregation, and Pareto multi-objective analysis within the AETHER evaluation engine.

### Implementation Baseline:
- **Git Commit Baseline:** `e99fbca9700f643fe772b0f8e5075b972f5f1245` on branch `main`.
- **Authoritative Specifications:** Frozen Documents 12–18, Design Document 21, and Decision Closure Document 22.
- **Service Modules:** Implemented under `backend/evaluation/`:
  - `backend/evaluation/exceptions.py`: Domain-specific exceptions.
  - `backend/evaluation/persistence.py`: Result persistence with parent row locking and monotonic sequence allocation.
  - `backend/evaluation/finalizer.py`: Batch lifecycle state machine (`OPEN -> FINALIZING -> FINALIZED`), active run resolution, and atomic rollback.
  - `backend/evaluation/aggregator.py`: Task-condition cell aggregation, 5-state accounting validation, statistical summaries, $J_{\text{eff}}$, and Pareto frontier extraction.

---

## 2. Service Architecture & Module Responsibilities

```mermaid
graph TD
    subgraph "Execution Pipeline & Evaluators"
        R[Experimental Run] --> PE[persist_evaluation_result]
    end

    subgraph "backend.evaluation.persistence"
        PE --> L1[Acquire Parent Row Lock: SELECT FOR UPDATE]
        L1 --> L2[Allocate Monotonic Sequence: COALESCE(MAX, 0) + 1]
        L2 --> ER[(evaluation_results Table)]
        GL[get_latest_evaluation_result] --> ER
    end

    subgraph "backend.evaluation.finalizer"
        CB[create_experiment_batch] --> EB[(experiment_batches Table)]
        FEB[finalize_experiment_batch] --> FB_LOCK[Acquire Batch Lock: FOR UPDATE]
        FB_LOCK --> AR[Resolve Active Runs to ABANDONED]
        AR --> VR[Validate Total Run Counts]
        VR --> SEAL[Transition to FINALIZED]
    end

    subgraph "backend.evaluation.aggregator"
        ATC[aggregate_task_condition] --> QR[Query Runs for Cell]
        QR --> FSA[FiveStateAccounting: Validate Identity]
        FSA --> STATS[Compute Means, Stds, J_eff, OCR]
        STATS --> PE_CHECK[Determine pareto_eligible]
        PE_CHECK --> TEA[(task_evaluation_aggregates Table)]
        TEA --> PF[find_pareto_frontier]
    end
```

### Module Responsibilities:
1. **`backend.evaluation.persistence`:**
   - Manages append-only insertion into `evaluation_results`.
   - Enforces sequence isolation per `(run_id, evaluator_type)` with composite uniqueness.
   - Executes parent-run row-locking before sequence query to serialize concurrent evaluators.
   - Provides latest-valid-result selection partitioned strictly by evaluator type with zero cross-type substitution.
2. **`backend.evaluation.finalizer`:**
   - Controls the experiment batch lifecycle: `OPEN -> FINALIZING -> FINALIZED`.
   - Enforces batch admission checks (`can_accept_records`, `assert_batch_open`).
   - Automatically transitions active/unresolved runs (`PENDING`, `RUNNING`) to `ABANDONED` at finalization.
   - Enforces atomic rollback: any failure during finalization leaves the batch in `OPEN` status.
3. **`backend.evaluation.aggregator`:**
   - Evaluates the 5 mutually exclusive execution accounting categories: `SUCCESS`, `FAILED`, `INDETERMINATE`, `UNOBSERVED`, `ABANDONED`.
   - Strictly enforces the accounting identity:
     $$N_{\text{scheduled}} = N_{\text{successful}} + N_{\text{failed}} + N_{\text{indeterminate}} + N_{\text{unobserved}} + N_{\text{abandoned}}$$
   - Calculates Task Success Rate ($\text{TSR}$) and Evaluation Coverage ($C_{\text{eval}}$).
   - Computes Bessel-corrected sample standard deviations and sample means for quality, wall-clock latency, and token consumption.
   - Computes baseline-normalized Efficiency Index ($J_{\text{eff}}$) capped at $10.0$.
   - Determines cell-level Pareto eligibility and identifies the tri-objective Pareto frontier.

---

## 3. Public Service Interfaces

### 3.1 Evaluation Persistence Interface (`backend.evaluation.persistence`)

```python
def persist_evaluation_result(
    db: Session,
    run_id: Union[UUID, str],
    evaluator_type: str,
    rubric_version: str = "v1.0",
    model_name: Optional[str] = None,
    model_prompt_version: Optional[str] = None,
    evaluator_id: Optional[str] = None,
    rubric_correctness: Optional[float] = None,
    rubric_completeness: Optional[float] = None,
    rubric_coherence: Optional[float] = None,
    rubric_relevance: Optional[float] = None,
    rubric_quality_score: Optional[float] = None,
    constraint_success: Optional[bool] = None,
    constraint_score: Optional[float] = None,
    constraint_details: Optional[Dict[str, Any]] = None,
    pipeline_completion: bool = True,
    task_success: Optional[bool] = None,
    task_success_reason: Optional[str] = None,
    telemetry_snapshot: Optional[Dict[str, Any]] = None,
    status: str = "SUCCESS",
    error_message: Optional[str] = None,
    max_retries: int = 3,
) -> EvaluationResult:
    """Persist an evaluation result with parent row locking and safe monotonic sequence allocation."""

def get_latest_evaluation_result(
    db: Session,
    run_id: Union[UUID, str],
    evaluator_type: str = "AUTOMATED",
) -> Optional[EvaluationResult]:
    """Retrieve the latest successful evaluation result strictly partitioned by evaluator type."""

def get_all_evaluations_for_run(
    db: Session,
    run_id: Union[UUID, str],
    evaluator_type: Optional[str] = None,
) -> List[EvaluationResult]:
    """Retrieve chronological evaluation records for an experimental run."""
```

### 3.2 Batch Lifecycle Interface (`backend.evaluation.finalizer`)

```python
def create_experiment_batch(
    db: Session,
    name: str,
    description: Optional[str] = None,
    audit_metadata: Optional[Dict[str, Any]] = None,
) -> ExperimentBatch:
    """Initialize a new experiment batch in OPEN state."""

def can_accept_records(db: Session, batch_id: Union[UUID, str]) -> bool:
    """Return True if batch exists and status is strictly OPEN."""

def assert_batch_open(db: Session, batch_id: Optional[Union[UUID, str]]) -> None:
    """Raise BatchClosedError if batch is not strictly OPEN."""

def initiate_batch_finalization(
    db: Session,
    batch_id: Union[UUID, str],
    finalized_by: str = "system",
) -> ExperimentBatch:
    """Acquire exclusive row lock and transition OPEN -> FINALIZING."""

def finalize_experiment_batch(
    db: Session,
    batch_id: Union[UUID, str],
    finalized_by: str = "system",
    resolve_active_runs: bool = True,
    expected_scheduled_runs: Optional[int] = None,
    audit_notes: Optional[Dict[str, Any]] = None,
) -> ExperimentBatch:
    """Atomically finalize a batch: resolve active runs to ABANDONED and seal as FINALIZED."""

def rollback_finalization_to_open(
    db: Session,
    batch_id: Union[UUID, str],
) -> ExperimentBatch:
    """Reopen a FINALIZING batch if an unexpected failure occurred."""
```

### 3.3 Aggregation & Pareto Analysis Interface (`backend.evaluation.aggregator`)

```python
def aggregate_task_condition(
    db: Session,
    task_id: Union[UUID, str],
    condition_id: str,
    scheduled_repetitions: int = 3,
    evaluator_type: str = "AUTOMATED",
) -> TaskEvaluationAggregate:
    """Compute and persist task-condition cell aggregate with 5-state accounting validation."""

def evaluate_cell_pareto_dominance(
    agg_x: TaskEvaluationAggregate,
    agg_y: TaskEvaluationAggregate,
) -> Tuple[bool, bool]:
    """Evaluate tri-objective Pareto dominance (X ≻ Y) between two eligible cells."""

def find_pareto_frontier(
    aggregates: List[TaskEvaluationAggregate],
) -> List[TaskEvaluationAggregate]:
    """Identify the non-dominated Pareto frontier among eligible cells."""
```

---

## 4. Concurrency Control, Row Locking & Transaction Boundaries

### 4.1 Sequence Allocation Locking (`backend.evaluation.persistence`)
In PostgreSQL, `SELECT MAX(...) FOR UPDATE` raises a syntax error because aggregate functions cannot accept row-level locking clauses. Concurrency is strictly serialized through the parent `ExperimentalRun` row:
1. `SELECT id FROM experimental_runs WHERE id = :run_id FOR UPDATE;`
2. `SELECT COALESCE(MAX(evaluation_sequence), 0) + 1 FROM evaluation_results WHERE run_id = :run_id AND evaluator_type = :evaluator_type;`
3. `INSERT INTO evaluation_results (...) VALUES (...);`
4. On `IntegrityError` (`UniqueViolation` on `ix_eval_results_run_type_seq`), retries up to 3 times with exponential backoff ($25\text{ms}, 50\text{ms}, 100\text{ms}$) within subtransactions.

### 4.2 Two-Tier Batch Finalization Locking (`backend.evaluation.finalizer`)
1. **Tier 1 — Batch Lock & Freeze:**
   - `SELECT id, status FROM experiment_batches WHERE id = :batch_id FOR UPDATE;`
   - Checks `status == 'OPEN'`. Transitions to `FINALIZING`. All incoming replicate additions fail with `BatchClosedError`.
2. **Tier 2 — Active Run Resolution:**
   - `SELECT id FROM experimental_runs WHERE batch_id = :batch_id AND status IN ('PENDING', 'RUNNING') FOR UPDATE;`
   - Transitions all active runs to `status = 'ABANDONED'` with error message `ABANDONED_EXECUTION_UNRESOLVED_AT_FINALIZATION`.
3. **Tier 3 — Atomic Sealing / Rollback:**
   - Wraps the entire transition in a nested transaction. If verification fails (e.g., accounting mismatch), the savepoint is rolled back, leaving `batch.status == 'OPEN'`.

---

## 5. Five-State Execution Accounting & Mathematical Formulas

### 5.1 Mutually Exclusive Execution States
Every scheduled repetition belongs to exactly one category:
1. $N_{\text{successful}}$: Runs completed with verified task success (`task_success is True`).
2. $N_{\text{failed}}$: Runs failed due to pipeline crashes, timeout terminations, or evaluation failure (`task_success is False`).
3. $N_{\text{indeterminate}}$: Runs completed where evaluation was missing or indeterminate (`task_success is None`).
4. $N_{\text{unobserved}}$: Scheduled repetitions that were never initiated or recorded ($N_{\text{scheduled}} - N_{\text{observed}}$).
5. $N_{\text{abandoned}}$: Active runs sealed at finalization (`status == 'ABANDONED'`).

### 5.2 Accounting Invariants & Rates
- **Scheduled Invariant:**
  $$N_{\text{scheduled}} = N_{\text{successful}} + N_{\text{failed}} + N_{\text{indeterminate}} + N_{\text{unobserved}} + N_{\text{abandoned}}$$
  *Violation raises `AccountingMismatchError`.*
- **Evaluable Subset:**
  $$N_{\text{evaluable}} = N_{\text{successful}} + N_{\text{failed}}$$
- **Task Success Rate ($\text{TSR}$):**
  $$\text{TSR} = \begin{cases} \frac{N_{\text{successful}}}{N_{\text{evaluable}}} \times 100.0 & \text{if } N_{\text{evaluable}} > 0 \\ \text{null} & \text{if } N_{\text{evaluable}} = 0 \end{cases}$$
- **Evaluation Coverage ($C_{\text{eval}}$):**
  $$C_{\text{eval}} = \begin{cases} \frac{N_{\text{evaluable}}}{N_{\text{scheduled}}} \times 100.0 & \text{if } N_{\text{scheduled}} > 0 \\ \text{null} & \text{if } N_{\text{scheduled}} = 0 \end{cases}$$

### 5.3 Baseline-Normalized Efficiency Index ($J_{\text{eff}}$)
$$J_{\text{eff}} = \bar{Q}_{\text{task}} \times \left(\frac{T_{\text{ref}}}{\bar{T}_{\text{task}}}\right) = \bar{Q}_{\text{task}} \times \left(\frac{30000\text{ ms}}{\bar{T}_{\text{task}}}\right)$$
- Capped at maximum ceiling of $10.0$ to prevent asymptotic distortion as $\bar{T} \to 0$.
- Returns `null` if $\bar{Q}_{\text{task}}$ or $\bar{T}_{\text{task}}$ is missing or $\le 0$.

### 5.4 Cell-Level Pareto Eligibility & Tri-Objective Dominance
- **Pareto Eligibility:**
  A cell is `pareto_eligible == True` if and only if:
  1. `aggregation_status == 'COMPLETE'` (all 3 repetitions completed).
  2. $\bar{Q}_{\text{task}} \neq \text{null}$ (Quality).
  3. $\bar{T}_{\text{task}} \neq \text{null}$ (Latency).
  4. $\bar{C}_{\text{task}} \neq \text{null}$ (Tokens).
- **Dominance Criterion ($X \succ Y$):**
  $$(Q_X \ge Q_Y \land T_X \le T_Y \land C_X \le C_Y) \land (Q_X > Q_Y \lor T_X < T_Y \lor C_X < C_Y)$$
  *Ineligible cells return `(False, False)` (incomparable/unavailable) and are excluded from the Pareto frontier without penalizing ordinary operational reporting.*

---

## 6. Test Suite Coverage & Verification Results

All 25 new tests in [`backend/tests/test_persistence_services.py`](file:///d:/AETHER/backend/tests/test_persistence_services.py) pass against the isolated PostgreSQL test database `aether_test_db:5433`:

| Test Module / Class | Tests | Status | Execution Time |
| :--- | :---: | :---: | :---: |
| `TestPersistenceService` | 9 | **PASSED** | 0.12s |
| `TestBatchLifecycleService` | 7 | **PASSED** | 0.10s |
| `TestAggregationService` | 9 | **PASSED** | 0.13s |
| **New Service Tests Total** | **25** | **PASSED** | **0.35s** |
| **Full Regression Test Suite (106 tests)** | **106** | **PASSED** | **0.86s** |

### Verified Test Cases:
1. `test_successful_evaluation_insertion`: Multi-dimensional evaluation record insertion.
2. `test_monotonic_sequence_allocation`: Monotonic sequence incrementation ($1 \to 2$).
3. `test_evaluator_type_partition_isolation`: Sequence partition isolation per evaluator type.
4. `test_invalid_evaluator_type_rejected`: Rejection of invalid evaluator types.
5. `test_invalid_run_reference_rejected`: Rejection of missing `run_id` with `ParentRunNotFoundError`.
6. `test_invalid_status_rejected`: Rejection of malformed evaluation status strings.
7. `test_batch_closed_rejection`: Rejection of persistence on finalized/finalizing batches.
8. `test_latest_evaluation_result_selection`: Latest SUCCESS selection with zero cross-type substitution.
9. `test_all_evaluations_for_run`: Chronological history retrieval.
10. `test_batch_creation_and_open_status`: Batch initialization in `OPEN` state.
11. `test_initiate_finalization_transitions_to_finalizing`: Row lock and `FINALIZING` transition.
12. `test_invalid_lifecycle_transition_rejected`: Rejection of invalid batch status transitions.
13. `test_finalize_experiment_batch_resolves_active_runs`: Active run transition to `ABANDONED`.
14. `test_re_finalization_of_finalized_batch_rejected`: Re-finalization prevention on sealed batch.
15. `test_finalization_accounting_mismatch_rollback`: Finalization rollback preserving `OPEN` status.
16. `test_rollback_finalization_to_open`: Manual recovery of `FINALIZING` batch to `OPEN`.
17. `test_five_state_accounting_identity_validation`: Accounting identity enforcement and rejection of violations.
18. `test_zero_denominator_behavior`: Null handling on zero denominators for TSR and Coverage.
19. `test_sample_mean_std_calculation`: Bessel-corrected sample standard deviation and mean.
20. `test_aggregate_task_condition_complete_cell`: Full cell aggregation with TSR, Coverage, means, stds, $J_{\text{eff}}$, and eligibility.
21. `test_aggregate_with_unobserved_and_abandoned_runs`: Unobserved and abandoned runs reducing coverage without agent failure attribution.
22. `test_missing_metric_preservation`: Distinct handling of `None` vs $0$ tokens.
23. `test_efficiency_index_cap`: Asymptotic distortion capping at $10.0$.
24. `test_pareto_dominance_and_frontier`: Pairwise dominance and non-dominated frontier extraction.
25. `test_aggregate_upsert_idempotence`: Re-aggregation updating existing `(task_id, condition_id)` record idempotently.

---

## 7. Known Limitations & Deferred Dependencies

1. **Manifest File Dependency (Task 5.4.3 Checkpoint):**
   `metadata/scheduled_manifest_v1.0.json` remains strictly absent until the authentic 60-task catalog is finalized. The finalizer interfaces accept optional in-memory manifests or expected run counts for reconciliation.
2. **Historical Update Worker Deferred (Task 5.4.4):**
   The historical performance record update worker, its 7 eligibility gates, and its scheduling triggers remain strictly deferred to Task 5.4.4. No updates to `historical_performance_records` were executed or activated.
3. **Development Database Compatibility:**
   `aether_db` remains at Alembic revision `bee8c24b9098`. All integration tests and service validations execute strictly against `aether_test_db`.

---

## 8. Independent Technical Audit Verdict & Formal Acceptance Gate

The independent technical audit reviewed the Task 5.4.3 service layer implementation and rendered the formal acceptance verdict:

# **PASS WITH CONDITIONS**

### Verified Audit Findings:
1. **Formal Acceptance:** Task 5.4.3 has successfully passed independent technical audit across all service layer capabilities (result persistence, parent-row locking, batch lifecycle, 5-state accounting, task-level aggregation, efficiency index, and Pareto frontier extraction).
2. **Regression Verification:** All 106 backend tests (including the 25 new service tests in `backend/tests/test_persistence_services.py`) passed in 0.95s against the isolated test database `aether_test_db:5433`.
3. **Single-Observation Standard Deviation Convention:** The return of `std = 0.0` for cells with exactly one observation ($N=1$) is recognized as an engineering convention to provide a non-null scalar output, not an empirical finding of zero variance (sample standard deviation with Bessel's correction $N-1=0$ has zero degrees of freedom and is mathematically undefined). The aggregate standard deviation database columns (`std_quality`, `std_latency_ms`, `std_total_tokens`) are declared as `nullable=True`, so the database schema does **not** mandate `0.0`.
4. **Concurrency Testing Recommendation:** While parent-run `FOR UPDATE` locking, batch-level `FOR UPDATE` locking, and `IntegrityError` savepoint retries are structurally implemented and tested, multi-process concurrency testing remains recommended during end-to-end system integration testing prior to live benchmark execution.
5. **Authentic Manifest Prerequisite:** The authentic 60-task catalog and the cryptographically frozen manifest `metadata/scheduled_manifest_v1.0.json` remain strict prerequisites before experimental dispatch and benchmark data collection can begin.
6. **Scope Boundary Enforcement:** The historical performance worker, its seven eligibility gates, and its automated trigger mechanisms remain strictly deferred to Task 5.4.4.




---

## 9. Authoritative M-05 Telemetry and Execution Timestamp Semantics

### 9.1 Execution Timestamp Semantics
In backend/routes/tasks.py:
- time.perf_counter() is strictly used for monotonic elapsed-duration measurement only, providing sub-millisecond precision immune to operating-system wall-clock shifts, NTP synchronizations, or daylight savings adjustments.
- started_at is the authentic UTC calendar-time anchor, captured at execution start using datetime.now(timezone.utc).
- completed_at is derived deterministically by adding the monotonic elapsed duration to that calendar-time anchor: completed_at = started_at + timedelta(seconds=elapsed_sec).
- Invariant: The resulting timestamp interval strictly preserves measured elapsed duration:
  (completed_at - started_at).total_seconds() * 1000 == elapsed_ms.
- completed_at is therefore NOT an independently sampled wall-clock completion reading. This deliberate design prevents clock skew, negative duration artifacts, or non-monotonic interval anomalies while guaranteeing that stored timestamps represent true UTC calendar time in modern operational years (>= 2026) rather than monotonic uptime January 1970 epochs.

### 9.2 Authoritative M-05 Sourcing and Pure Provenance
In both backend/evaluation/aggregator.py (extract_run_latency_agg) and backend/evaluation/historical_worker.py (extract_run_latency):
- Exclusivity: Derived exclusively from ExperimentalRun.started_at and ExperimentalRun.completed_at.
- Zero Legacy Fallback: The legacy fallback to PerformanceMeasurement.wall_clock_ms has been completely eliminated. Legacy measurements cannot override valid timestamps, and cannot rescue missing timestamps.
- Fail-Closed Availability: If either started_at or completed_at is missing (None), duration is non-positive (<= 0), or duration rounds to <= 0, M-05 is treated as strictly unavailable (None). No silent substitution or alternative telemetry fallback is permitted.
- Harmonized Timeout Policy: Both services enforce integer millisecond rounding (round(diff_s * 1000)) and the frozen 180,000 ms timeout ceiling cap (TIMEOUT_CEILING_MS = 180_000).
