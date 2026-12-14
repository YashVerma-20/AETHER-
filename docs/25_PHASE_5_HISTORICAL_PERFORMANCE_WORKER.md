# Phase 5 — Historical Performance Worker Implementation

## 1. Executive Summary & Purpose

Task 5.4.4 implements the **Historical Performance Worker** (`backend.evaluation.historical_worker`) within the AETHER evaluation and metrics framework.

The worker acts as a secure, empirical bridge between the evaluation layer and the future adaptive decision engine. It selectively extracts validated execution outcomes from completed experimental runs to populate and update the empirical experience store (`historical_performance_records` table).

Following an independent technical audit and telemetry provenance resolution:
- **Decision 1 (Gate 4: Evaluator Completion Status — Option A):** Eligibility requires `eval_result.status == "SUCCESS"`, admitting both `task_success=True` and `task_success=False`. This eliminates survivorship bias and ensures `success_rate` reflects authentic observed task outcomes ($N_{\text{successful}} / N_{\text{admitted}} \times 100\%$).
- **Decision 2 (Gate 6: Authoritative Teaming Provenance):** Group C runs strictly require an authoritative `TeamSelectionDecision`. Heuristic topology reconstruction from `agent_executions` is removed.
- **Decision 3 (Gate 3: Pure Phase 5 Evaluation Provenance):** Legacy fallbacks to Phase 3 `performance_measurement` for quality scoring are removed; evaluation outcomes must originate from Phase 5 `evaluation_results`.
- **Pure Phase 5 Telemetry Provenance (M-05 & M-06):**
  - **Metric M-05 (Wall-Clock Latency):** Calculated strictly from `ExperimentalRun.started_at` and `ExperimentalRun.completed_at` timestamps ($T_{\text{wall}} = t_{\text{completed}} - t_{\text{started}}$). Reading `performance_measurement.wall_clock_ms` is completely eliminated.
  - **Metric M-06 (Token Consumption):** Calculated strictly as $C_{\text{token}} = \sum_{j=1}^K (p_j + c_j)$ across all `AgentExecutionRecord`s using the pure metric function `calculate_token_consumption()`. Reading `performance_measurement.total_tokens` is completely eliminated.
- **Database Correction A (Savepoint Exception Isolation):** Savepoint context managers (`with db.begin_nested():`) are wrapped externally in `try/except` to allow clean rollback and prevent PostgreSQL `InFailedSqlTransaction` corruption on database errors.
- **Database Correction B (Concurrent Partition Upsert Handling):** Initial partition creation employs an atomic upsert retry loop under row locks (`FOR UPDATE`), safely resolving concurrent insert races without dropped observations.

---

## 2. Architecture & Data Flow

The Historical Performance Worker operates downstream of experimental run execution and evaluation result persistence. It filters candidate runs through a sequential 7-gate validation pipeline before applying exact arithmetic aggregation under row-level database locks.

```mermaid
flowchart TD
    subgraph "Authoritative Input Sources"
        RUN[Experimental Run: started_at, completed_at]
        AGENTS[AgentExecutionRecords: prompt_tokens, completion_tokens]
        EVAL[Evaluation Result: AUTOMATED, status='SUCCESS']
        DEC[TeamSelectionDecision: Authoritative Selected Topology]
    end

    subgraph "Seven Eligibility Gates"
        G1{"Gate 1: Condition == GROUP_C?"}
        G2{"Gate 2: Split == CALIBRATION?"}
        G3{"Gate 3: Evaluator == AUTOMATED?"}
        G4{"Gate 4: Completed & eval_status == SUCCESS?"}
        G5{"Gate 5: Timestamp Latency > 0 & Complete Agent Tokens?"}
        G6{"Gate 6: Foreign Keys & Authoritative Decision?"}
        G7{"Gate 7: Run Not in source_run_ids?"}
    end

    subgraph "Rejection Pathways"
        REJ[Rejected with Explicit Gate Code]
        DUP[Duplicate: ALREADY_PROCESSED]
    end

    subgraph "Transactional Update Engine"
        LOCK["Acquire Row Lock (SELECT ... FOR UPDATE)"]
        CONF{"Conflict on Initial Insert?"}
        RETRY["Rollback Sub-Savepoint & Re-Lock"]
        TRACE["Append run_id to source_run_ids"]
        QUERY["Query All Source Runs by UUID"]
        CALC["Compute Exact Arithmetic Means, Bessel StdDevs, and Success Rate"]
        SAVE["Upsert HistoricalPerformanceRecord"]
    end

    RUN --> G1
    G1 -- "No (Group A/B)" --> REJ
    G1 -- Yes --> G2
    G2 -- "No (Held-Out)" --> REJ
    G2 -- Yes --> G3
    G3 -- "No (Human/Adjudicated/Missing)" --> REJ
    G3 -- Yes --> G4
    G4 -- "No (Eval Failed / Non-Completed)" --> REJ
    G4 -- Yes --> G5
    G5 -- "No (Missing/Null/Negative Telemetry)" --> REJ
    G5 -- Yes --> G6
    G6 -- "No (Missing FK or Team Decision)" --> REJ
    G6 -- Yes --> G7
    G7 -- "Duplicate" --> DUP
    G7 -- "Eligible" --> LOCK
    LOCK --> CONF
    CONF -- "IntegrityError on Insert" --> RETRY
    RETRY --> LOCK
    CONF -- "Row Locked / Created" --> TRACE
    TRACE --> QUERY
    QUERY --> CALC
    CALC --> SAVE
```

---

## 3. The Seven Mandatory Eligibility Gates (Post-Audit Specifications)

Candidate runs must satisfy seven strict eligibility gates evaluated in sequence by `evaluate_run_eligibility()`:

| Gate | Name | Validation Rule & Condition | Scientific Rationale & Contamination Prevention |
| :--- | :--- | :--- | :--- |
| **Gate 1** | **Experimental Condition Isolation** | `run.condition_id == "GROUP_C"` | Only adaptive teaming runs represent dynamic collaboration. Group A (fixed) and Group B (static selection) must never bias adaptive priors. |
| **Gate 2** | **Protocol Split Isolation** | `task.protocol_split == "CALIBRATION"` | Prevents **held-out evaluation data leakage**. Tasks designated as `HELD_OUT` must remain entirely unseen by adaptive teaming models. |
| **Gate 3** | **Automated Evaluator Restriction** | `evaluator_type == "AUTOMATED"` in `evaluation_results` | Protects automated memory from subjective auditor bias. Legacy fallbacks to Phase 3 `performance_measurement` are rejected (Decision 3). |
| **Gate 4** | **Evaluator Completion Status** | `run.status == "COMPLETED"`, `eval_result.status == "SUCCESS"`, and `task_success in {True, False}` | Evaluator reached valid completion (Option A). **Both successful and failed task outcomes are admitted**, eliminating survivorship bias (Decision 1). |
| **Gate 5** | **Authoritative Telemetry Completeness** | Monotonic latency $> 0$, cumulative tokens $\ge 0$, $0.0 \le \text{quality} \le 1.0$ | Latency is extracted strictly from `(completed_at - started_at)`. Tokens are extracted strictly from `AgentExecutionRecord`s via `calculate_token_consumption()`. Zero legacy table dependencies. |
| **Gate 6** | **Authoritative Teaming Provenance** | Valid `Task` FK; valid `TeamSelectionDecision` | Strict provenance (Decision 2): topology signature must resolve from authoritative decision record. Heuristic log reconstruction is prohibited. |
| **Gate 7** | **Duplicate Prevention / Idempotency** | `str(run.id) not in record.source_run_ids` | Prevents double-counting. Returns `ALREADY_PROCESSED` without mutating records or sample counts. |

---

## 4. Authoritative Telemetry Extraction Methodology

### 4.1 Metric M-05: Wall-Clock Latency ($T_{\text{wall}}$)
Per Document 13 §4 and Document 15 §7:
$$T_{\text{wall}} = t_{\text{completed}} - t_{\text{started}}$$
Implemented in `extract_run_latency(run: ExperimentalRun)`:
```python
def extract_run_latency(run: ExperimentalRun) -> Optional[int]:
    if run.started_at is None or run.completed_at is None:
        return None
    diff_seconds = (run.completed_at - run.started_at).total_seconds()
    if diff_seconds <= 0:
        return None
    return int(round(diff_seconds * 1000))
```
- Validates that both timestamps exist and duration is strictly positive ($> 0$).
- Completely eliminates reads from `performance_measurements.wall_clock_ms`.

### 4.2 Metric M-06: Token Consumption ($C_{\text{token}}$)
Per Document 13 §4 and Document 15 §7:
$$C_{\text{token}} = \sum_{j=1}^K (p_j + c_j)$$
Implemented in `extract_run_tokens(run: ExperimentalRun, db: Optional[Session] = None)`:
```python
def extract_run_tokens(run: ExperimentalRun, db: Optional[Session] = None) -> Optional[int]:
    executions = run.agent_executions or db.query(AgentExecutionRecord).filter(...).all()
    if not executions:
        return None
    total_tokens, _, _, incomplete = calculate_token_consumption(executions)
    if incomplete or total_tokens is None or total_tokens < 0:
        return None
    return int(total_tokens)
```
- Sums prompt and completion tokens across all $K$ agent execution records.
- Automatically captures loops, retries, and multi-agent cascades.
- Rejects incomplete or missing Ollama telemetry (`incomplete=True`) per Document 15 §5.1.
- Completely eliminates reads from `performance_measurements.total_tokens`.

---

## 5. Exact Arithmetic Aggregation Methodology

### 5.1 Rejection of Smoothing and Decay
In accordance with Document 15 §5.2 and Document 21 §8.1, arbitrary mathematical smoothing, exponential recency decay, and invented weighting factors are strictly prohibited:
- Every eligible run carries equal empirical weight ($w_i = 1.0$).
- Historical metrics reflect exact, reproducible sample statistics over the observed evidence set.

### 5.2 Exact Re-query from Source Run IDs
To eliminate cumulative floating-point drift and guarantee mathematical traceability:
1. `HistoricalPerformanceRecord.source_run_ids` stores a JSONB array of UUID strings for all contributing runs:
   $$\text{source\_run\_ids} = [\text{uuid}_1, \text{uuid}_2, \dots, \text{uuid}_N]$$
2. On every update under row lock, the worker queries the full set of contributing `ExperimentalRun` records directly from the database.
3. The sample size is exact:
   $$N = |\text{source\_run\_ids}|$$

### 5.3 Statistical Formulations
For metric $X \in \{\text{rubric\_quality\_score}, \text{wall\_clock\_ms}, \text{total\_tokens}\}$ across all contributing runs $i \in \{1, \dots, N\}$:

- **Exact Unweighted Sample Mean:**
  $$\bar{X} = \frac{1}{N} \sum_{i=1}^N X_i$$

- **Bessel-Corrected Sample Standard Deviation ($N \ge 2$):**
  $$s_X = \sqrt{\frac{1}{N - 1} \sum_{i=1}^N (X_i - \bar{X})^2}$$

- **Single Observation Convention ($N = 1$):**
  $$s_X = 0.0$$

- **Observed Task Success Rate (Decision 1):**
  $$\text{success\_rate} = \frac{N_{\text{successful}}}{N} \times 100\%$$
  where $N_{\text{successful}} = \sum_{i=1}^N \mathbb{I}(\text{task\_success}_i = \text{True})$ over all $N$ admitted observations.
  - If 1 run succeeds and 1 fails: $\text{success\_rate} = 50.0\%$.
  - If all runs fail: $\text{success\_rate} = 0.0\%$.
  - If all runs succeed: $\text{success\_rate} = 100.0\%$.

---

## 6. Concurrency Control and Transaction Safety

### 6.1 Clean Savepoint Rollback Architecture
In `process_run_for_historical_store()`, the transaction boundary is wrapped externally:
```python
try:
    with db.begin_nested():  # SAVEPOINT created
        # Gate checks, row lock acquisition, and aggregate calculation
        ...
        return HistoricalUpdateResult(status=ACCEPTED, ...)
except Exception as exc:  # Exception escaped the savepoint!
    # begin_nested.__exit__ executes savepoint.rollback() cleanly!
    return HistoricalUpdateResult(status=ERROR, reason=str(exc))
```
If an error occurs during execution, the savepoint rolls back cleanly before Python enters the `except` block. This eliminates PostgreSQL `InFailedSqlTransaction` errors and guarantees that subsequent runs in a batch can continue without session corruption.

### 6.2 Atomic Partition Creation & Lock Escalation
When two workers concurrently process runs for a previously nonexistent partition:
1. Both attempt `SELECT ... FOR UPDATE` (which returns `None` in PostgreSQL `READ COMMITTED` mode).
2. Worker 1 inserts the initial record and flushes.
3. Worker 2 attempts insertion and encounters an `IntegrityError` on the composite unique index `ix_hist_cat_comp_topo_proto`.
4. Worker 2's inner savepoint catches the `IntegrityError`, rolls back the sub-savepoint, and retries the loop.
5. On the retry iteration, `SELECT ... FOR UPDATE` finds Worker 1's newly committed record, acquires an exclusive row lock, appends Worker 2's `run_id`, and safely updates the aggregate.
6. **Result:** Exactly 1 partition record exists; both observations are incorporated; zero dropped evidence.

---

## 7. Public Service Interfaces and CLI

```python
# Evaluate single run eligibility across the 7 gates
def evaluate_run_eligibility(
    db: Session,
    run: ExperimentalRun,
    evaluator_type: str = "AUTOMATED",
) -> EligibilityEvaluation

# Apply exact mathematical update under row lock with atomic upsert retry
def apply_historical_update(
    db: Session,
    run: ExperimentalRun,
    topology_signature: str,
    max_retries: int = 5,
) -> HistoricalPerformanceRecord

# Process single run with clean savepoint isolation and status reporting
def process_run_for_historical_store(
    db: Session,
    run_id: Union[UUID, str],
    evaluator_type: str = "AUTOMATED",
) -> HistoricalUpdateResult

# Process batch of runs with aggregation summary
def process_historical_updates(
    db: Session,
    batch_id: Optional[Union[UUID, str]] = None,
    run_ids: Optional[List[Union[UUID, str]]] = None,
    evaluator_type: str = "AUTOMATED",
) -> HistoricalBatchSummary
```

---

## 8. Test Strategy & Verification Evidence

The worker implementation is validated by 25 unit, integration, and multi-session concurrency tests in [test_historical_worker.py](file:///d:/AETHER/backend/tests/test_historical_worker.py):

| Test Category | Test Name | Behavior Verified |
| :--- | :--- | :--- |
| **M-05 Latency** | `test_m05_timestamp_derived_latency` | Latency calculated strictly from `(completed_at - started_at)`. |
| **M-05 Latency** | `test_m05_missing_timestamp_rejection` | Missing `started_at` or `completed_at` rejected at Gate 5. |
| **M-05 Latency** | `test_m05_non_positive_duration_rejection` | Clock inversion / non-positive duration rejected at Gate 5. |
| **M-05 Latency** | `test_m05_legacy_wall_clock_cannot_override_timestamps` | Legacy `performance_measurement.wall_clock_ms` ignored; timestamps govern. |
| **M-06 Tokens** | `test_m06_token_sum_across_multiple_agent_invocations` | Tokens summed across all `AgentExecutionRecord`s via `calculate_token_consumption()`. |
| **M-06 Tokens** | `test_m06_retries_and_repeated_invocations_included` | Loops and retries in `AgentExecutionRecord` fully captured in token sum. |
| **M-06 Tokens** | `test_m06_legacy_total_tokens_cannot_override_agent_executions` | Legacy `performance_measurement.total_tokens` ignored; agent records govern. |
| **M-06 Tokens** | `test_m06_missing_or_incomplete_tokens_rejected` | Partial / missing Ollama token telemetry rejected per Doc 15 §5.1. |
| **Telemetry Provenance** | `test_telemetry_eligibility_and_aggregation_identity` | Eligibility checking and historical aggregation extract identical metrics. |
| **Eligibility & Decisions** | `test_decision_1_gate_4_task_success_false_admitted` | `task_success=False` with `eval_status='SUCCESS'` is admitted; `success_rate=0.0%`. |
| **Eligibility & Decisions** | `test_decision_1_gate_4_evaluator_status_failed_rejected` | Evaluator `status='FAILED'` is rejected even if run is completed. |
| **Eligibility & Decisions** | `test_gate_4_operational_status_not_completed_rejected` | Operational statuses `FAILED`, `TIMED_OUT`, `ABANDONED` are rejected. |
| **Eligibility & Decisions** | `test_decision_2_gate_6_missing_team_selection_decision_rejected` | Group C run without `TeamSelectionDecision` is rejected; agent log heuristics blocked. |
| **Eligibility & Decisions** | `test_decision_3_gate_3_no_phase_3_legacy_fallback` | Missing `evaluation_results` rejected even if Phase 3 PM exists. |
| **Eligibility & Decisions** | `test_gate_1_condition_group_a_and_b_rejected` | Group A and Group B runs rejected; Group C admitted. |
| **Eligibility & Decisions** | `test_gate_2_split_held_out_rejected` | `HELD_OUT` tasks rejected; `CALIBRATION` tasks admitted. |
| **Eligibility & Decisions** | `test_gate_3_evaluator_type_human_and_adjudicated_rejected` | `HUMAN` and `ADJUDICATED` evaluations rejected. |
| **Eligibility & Decisions** | `test_gate_7_duplicate_prevention_idempotency` | Duplicate run returns `ALREADY_PROCESSED` without inflating counts. |
| **Data Integrity** | `test_mixed_success_rate_calculation` | Mixed run outcomes (1 success, 1 failure) produce authentic 50.0% success rate. |
| **Data Integrity** | `test_all_failed_success_rate_calculation` | 2 failed runs produce authentic 0.0% success rate. |
| **Data Integrity** | `test_topology_signature_partitioning` | Distinct topologies partition into separate historical aggregate records. |
| **Transaction Safety** | `test_savepoint_error_rollback_and_subsequent_run_recovery` | Injected SQL error rolls back cleanly; subsequent run in same session succeeds. |
| **Transaction Safety** | `test_batch_level_transaction_behavior` | Mixed batch accurately aggregates counts and permits clean caller commit. |
| **Concurrency** | `test_concurrent_first_record_creation_multi_session` | Two independent DB sessions concurrently create new partition; both incorporated ($N=2$). |
| **Concurrency** | `test_concurrent_updates_to_existing_partition` | Two independent sessions concurrently update existing partition under row locks. |

### Verification Metrics:
- **Historical Worker Test Suite:** 25 passed in 0.67s.
- **Full Backend Regression Suite:** 131 passed in 1.34s (0 failures, 0 errors, 100% pass rate).

---

## 9. Non-Negotiable Safety Checklist

1. **Database Safety:** `aether_db` row counts remain untouched (5 tasks, 5 runs, 3 conditions; rev `bee8c24b9098`); zero migrations executed against `aether_db`.
2. **Frozen Document Integrity:** Frozen specifications `docs/1*.md` remain 100% unmodified.
3. **Synthetic Manifest Check:** `metadata/scheduled_manifest_v1.0.json` strictly absent (`os.path.exists == False`).
4. **Git Cleanliness:** Zero files staged (`git diff --cached` empty). No commits or pushes made.


---

## 10. Authoritative M-05 Telemetry and Execution Timestamp Semantics

### 10.1 Execution Timestamp Semantics
In backend/routes/tasks.py:
- time.perf_counter() is strictly used for monotonic elapsed-duration measurement only, providing sub-millisecond precision immune to operating-system wall-clock shifts, NTP synchronizations, or daylight savings adjustments.
- started_at is the authentic UTC calendar-time anchor, captured at execution start using datetime.now(timezone.utc).
- completed_at is derived deterministically by adding the monotonic elapsed duration to that calendar-time anchor: completed_at = started_at + timedelta(seconds=elapsed_sec).
- Invariant: The resulting timestamp interval strictly preserves measured elapsed duration:
  (completed_at - started_at).total_seconds() * 1000 == elapsed_ms.
- completed_at is therefore NOT an independently sampled wall-clock completion reading.

### 10.2 Authoritative M-05 Sourcing and Pure Provenance
In both backend/evaluation/aggregator.py (extract_run_latency_agg) and backend/evaluation/historical_worker.py (extract_run_latency):
- Exclusivity: Derived exclusively from ExperimentalRun.started_at and ExperimentalRun.completed_at.
- Zero Legacy Fallback: The legacy fallback to PerformanceMeasurement.wall_clock_ms has been completely eliminated. Legacy measurements cannot override valid timestamps, and cannot rescue missing timestamps.
- Fail-Closed Availability: If either started_at or completed_at is missing (None), duration is non-positive (<= 0), or duration rounds to <= 0, M-05 is treated as strictly unavailable (None). No silent substitution or alternative telemetry fallback is permitted.
- Harmonized Timeout Policy: Both services enforce integer millisecond rounding (round(diff_s * 1000)) and the frozen 180,000 ms timeout ceiling cap (TIMEOUT_CEILING_MS = 180_000).
