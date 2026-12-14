# Phase 5 — Evaluation Persistence & Aggregation Implementation Design

**Document ID:** `AETHER-PH5-DOC-21`  
**Task:** Phase 5, Task 5.4.2.1 — Evaluation Persistence and Aggregation Implementation Design  
**Baseline Git Commit:** `e99fbca9700f643fe772b0f8e5075b972f5f1245`  
**Status:** SPECIFICATION-COMPLIANT IMPLEMENTATION DESIGN (Design & Inspection Only)  
**Authoritative References:** Documents 12, 13, 14, 15, 16, 17, 18, 19, 20  

---

## 1. Executive Summary & Specification Scope

This document defines the formal implementation design for the **Evaluation Persistence and Aggregation Layer** of the AETHER Evaluation Engine (Phase 5).

The primary research contribution of AETHER is **performance-aware, explainable, history-informed agent-team selection and evaluation**. The persistence and aggregation layer is the relational anchor of this contribution. It bridges the pure mathematical evaluation primitives established in Task 5.3 (`backend/evaluation/`) with persistent PostgreSQL storage, ensuring:
1. **Append-Only Immutability:** Versioned evaluation results are never overwritten, updated, or silently mutated.
2. **Deterministic Sequence Allocation:** Concurrent evaluation requests serialize via parent-run row locking.
3. **5-State Mutually Exclusive Accounting:** Exactly accounts for all 540 scheduled repetitions ($N_{\text{scheduled}} = N_{\text{successful}} + N_{\text{failed}} + N_{\text{indeterminate}} + N_{\text{unobserved}} + N_{\text{abandoned}}$).
4. **Authoritative Batch Finalization:** Establishes a 3-state batch lifecycle (`OPEN`, `FINALIZING`, `FINALIZED`) with dispatch freeze and atomic rollback semantics.
5. **Strict Research Protocol Boundaries:** Enforces strict provenance gates preventing human, adjudicated, or held-out test data from contaminating Group C historical calibration memory.
6. **Task 5.4.1.2 Test Isolation Compliance:** All future database-backed tests run strictly under the default-safe isolation fixtures (`test_db_session`, `test_client`, `aether_test_db:5433`).

In strict accordance with Task 5.4.2.1 constraints, **this deliverable is design and inspection only**. No SQLAlchemy models, Alembic migrations, database schemas, or API endpoints are created or modified during this task.

---

## 2. Existing Architecture & Implementation Mapping

Task 5.3 established pure mathematical evaluation primitives in `backend/evaluation/` with zero database or network dependencies. The persistence and aggregation layer operationalizes these modules:

| Subsystem / Function | Module | Task 5.3 Implementation State | Task 5.4.2 Persistence & Aggregation Responsibility | Authoritative Citation |
| :--- | :--- | :--- | :--- | :--- |
| **Deterministic Constraint Evaluator (M-02)** | `backend/evaluation/constraints.py` | `evaluate_constraints()` pure function evaluating AST, JSON, word limits, sections. | Invoked by orchestrator; persists `constraint_success`, `constraint_score`, `constraint_details` to `evaluation_results`. | Doc 15 §3.2; Doc 13 §2 |
| **Rubric Quality Evaluator (M-04)** | `backend/evaluation/rubric.py` | `evaluate_composite_quality()` pure function with frozen weights (0.35, 0.25, 0.20, 0.20) and discrete anchors. | Invoked for automated/human review; persists dimension anchors and composite score `rubric_quality_score` to `evaluation_results`. | Doc 15 §3.3; Doc 14 §2 |
| **Telemetry & Metrics Calculator** | `backend/evaluation/metrics.py` | Pure telemetry calculators for M-01, M-05, M-06, M-07a/b, M-08a/b. | Invoked across runs; persists M-01 in `evaluation_results` and calculates cell aggregates (`mean_latency_ms`, `mean_total_tokens`, `J_eff`, Pareto eligibility) in `task_evaluation_aggregates`. | Doc 15 §3.4; Doc 13 §1, 5 |
| **Task Success Synthesizer (M-03)** | `backend/evaluation/synthesizer.py` | `synthesize_task_success()` pure ternary operational gate ($S_{\text{task}} \in \{1, 0, \text{null}\}$). | Generates `task_success` and `task_success_reason` stored directly on each `evaluation_results` record. | Doc 15 §3.5; Doc 12 §4.1 |
| **Task-Level Aggregator** | Planned: `backend/evaluation/aggregator.py` | Not implemented in Task 5.3 (pure math only). | Aggregates $R=3$ repetitions per $(t, c)$ cell, tallies 5-state accounting, computes TSR/Coverage, and populates `task_evaluation_aggregates`. | Doc 15 §3.6; Doc 16 Group C |
| **Batch Finalizer & Reconciler** | Planned: `backend/evaluation/finalizer.py` | Not implemented in Task 5.3. | Freezes batch dispatch, reconciles against `metadata/scheduled_manifest_v1.0.json`, transitions active runs to `ABANDONED`, verifies accounting identity. | Doc 15 §3.5.2; Doc 17 §3.2, §3.5 |
| **Historical Store Worker** | Planned: `backend/evaluation/historical_worker.py` | Not implemented in Task 5.3. | Periodically queries eligible evaluation results (Group C calibration only), updating `historical_performance_records` and `source_run_ids`. | Doc 15 §5; Doc 16 Group D |

---

## 3. Relational Schema & Entity-Relationship Design

The persistence model introduces three new database tables and adds two foreign-key columns to existing tables.

```mermaid
erDiagram
    TASKS ||--o{ EXPERIMENTAL_RUNS : "prescribes (N=60)"
    TASKS ||--o{ TASK_EVALUATION_AGGREGATES : "summarizes (N=60)"
    EXPERIMENTAL_CONDITIONS ||--o{ EXPERIMENTAL_RUNS : "treats (GROUP_A,B,C)"
    EXPERIMENTAL_CONDITIONS ||--o{ TASK_EVALUATION_AGGREGATES : "summarizes"
    EXPERIMENT_BATCHES ||--o{ EXPERIMENTAL_RUNS : "groups (540 runs)"
    EXPERIMENTAL_RUNS ||--o{ EVALUATION_RESULTS : "evaluates (append-only, RESTRICT)"
    EXPERIMENTAL_RUNS ||--o| PERFORMANCE_MEASUREMENTS : "telemetry"
    EXPERIMENTAL_RUNS ||--o| TEAM_SELECTION_DECISIONS : "topology"
    HISTORICAL_PERFORMANCE_RECORDS ||--o{ EXPERIMENTAL_RUNS : "provenance (source_run_ids)"

    EXPERIMENT_BATCHES {
        uuid id PK
        varchar_128 name
        text description
        varchar_32 status "OPEN | FINALIZING | FINALIZED"
        timestamptz created_at
        timestamptz finalization_started_at
        timestamptz finalized_at
        varchar_128 finalized_by
        jsonb audit_metadata
    }

    EXPERIMENTAL_RUNS {
        uuid id PK
        uuid task_id FK
        varchar_32 condition_id FK
        integer run_number "1..3"
        uuid batch_id FK "nullable, SET NULL"
        varchar_32 status "PENDING | RUNNING | COMPLETED | FAILED | ABANDONED"
        varchar_64 model_id
    }

    EVALUATION_RESULTS {
        uuid id PK
        uuid run_id FK "ON DELETE RESTRICT"
        varchar_32 evaluator_type "AUTOMATED | HUMAN | ADJUDICATED"
        integer evaluation_sequence "1, 2, 3..."
        varchar_32 rubric_version "v1.0"
        varchar_64 model_name
        varchar_32 model_prompt_version
        varchar_128 evaluator_id
        timestamptz evaluation_timestamp
        float rubric_correctness
        float rubric_completeness
        float rubric_coherence
        float rubric_relevance
        float rubric_quality_score
        boolean constraint_success
        float constraint_score
        jsonb constraint_details
        boolean pipeline_completion
        boolean task_success "null if indeterminate"
        varchar_128 task_success_reason
        jsonb telemetry_snapshot
        varchar_32 status "SUCCESS | INCOMPLETE | FAILED"
        text error_message
        timestamptz created_at
    }

    TASK_EVALUATION_AGGREGATES {
        uuid id PK
        uuid task_id FK "ON DELETE CASCADE"
        varchar_32 condition_id FK
        integer scheduled_repetitions "default 3"
        integer observed_repetitions
        integer completed_repetitions
        integer failed_count
        integer timed_out_count
        integer in_progress_count
        boolean batch_finalized "default False"
        float operational_completion_rate
        integer successful_evaluations_count "N_successful"
        integer failed_evaluations_count "N_failed"
        integer indeterminate_evaluations_count "N_indeterminate"
        integer unobserved_runs_count "N_unobserved"
        integer abandoned_runs_count "N_abandoned"
        integer evaluable_runs_count "N_evaluable"
        float task_success_rate "TSR"
        float evaluation_coverage "Coverage"
        float mean_quality
        float std_quality
        float mean_latency_ms
        float std_latency_ms
        float mean_total_tokens
        float std_total_tokens
        float efficiency_index_j_eff "capped at 10.0"
        varchar_32 aggregation_status "COMPLETE | PARTIAL | UNAVAILABLE"
        boolean pareto_eligible "default False"
        jsonb telemetry_completeness
        timestamptz last_calculated_at
    }
```

### 3.1 Entity Specifications

#### 1. `experiment_batches` (New Table)
- **Purpose:** Authoritative root for experimental batch lifecycle tracking, dispatch freezing, and reconciliation.
- **Columns:**
  - `id`: `UUID` primary key (`gen_random_uuid()`).
  - `name`: `String(128)`, non-nullable.
  - `description`: `Text`, nullable.
  - `status`: `String(32)`, non-nullable, default `'OPEN'`. Check constraint: `status IN ('OPEN', 'FINALIZING', 'FINALIZED')`.
  - `created_at`: `DateTime(timezone=True)`, non-nullable, server default `now()`.
  - `finalization_started_at`: `DateTime(timezone=True)`, nullable.
  - `finalized_at`: `DateTime(timezone=True)`, nullable.
  - `finalized_by`: `String(128)`, nullable (operator or orchestrator ID).
  - `audit_metadata`: `JSONB`, nullable (stores reconciliation summary, SHA-256 hash, accounting verification details).
- **Supported References:** Document 15 §3.5.2, §10; Document 17 §3.2.

#### 2. `experimental_runs.batch_id` (Column Addition)
- **Purpose:** Links execution replicates to an authoritative batch.
- **Definition:** `batch_id`: `UUID`, nullable (preserves backwards compatibility with standalone runs). Foreign key referencing `experiment_batches(id)` with `ON DELETE SET NULL`.
- **Supported References:** Document 15 §10; Document 17 §3.2.

#### 3. `performance_measurements.rubric_relevance` (Column Addition)
- **Purpose:** Adds fourth rubric dimension anchor ($D_4$) to existing inline measurement table.
- **Definition:** `rubric_relevance`: `Float`, nullable.
- **Supported References:** Document 14 §2; Document 17 §3.1.

#### 4. `evaluation_results` (New Table, Append-Only)
- **Purpose:** Immutable store for offline versioned evaluation results across all evaluator types (`AUTOMATED`, `HUMAN`, `ADJUDICATED`).
- **Columns:** Detailed in Section 4.0 of Document 15 (see table schema below).
- **Foreign Key on `run_id`:** Must specify `ON DELETE RESTRICT`. Evaluation records represent primary empirical observations; deleting an experimental run must be blocked by the relational engine to preserve research provenance.
- **Supported References:** Document 15 §4.0, §4.1; Document 17 §3.3.

#### 5. `task_evaluation_aggregates` (New Table)
- **Purpose:** Holds incrementally updated task-condition cell aggregates ($N=60 \times 3 = 180$ cells).
- **Foreign Keys:** `task_id` referencing `tasks(id)` (`ON DELETE CASCADE`), `condition_id` referencing `experimental_conditions(id)`.
- **Unique Constraint:** Composite unique index on `(task_id, condition_id)`.
- **Supported References:** Document 15 §3.6; Document 17 §3.4.

---

## 4. Constraints, Indexes & PostgreSQL 17 Optimizations

### 4.1 Index Architecture

| Table | Index Name | Indexed Columns | Constraint / Type | Purpose |
| :--- | :--- | :--- | :--- | :--- |
| `experiment_batches` | `ix_experiment_batches_status` | `(status)` | B-Tree | Fast filtering of `OPEN` / `FINALIZING` batches during dispatch checks. |
| `experimental_runs` | `ix_runs_batch_id` | `(batch_id)` | B-Tree | Efficient batch-level run retrieval during reconciliation. |
| `evaluation_results` | `ix_eval_results_run_type_seq` | `(run_id, evaluator_type, evaluation_sequence)` | **UNIQUE B-Tree** | Enforces sequence uniqueness and physical isolation per evaluator type at the DB level. (Doc 15 §4.1). |
| `evaluation_results` | `ix_eval_results_run_type_status` | `(run_id, evaluator_type, status)` | Composite B-Tree | Accelerates independent latest valid result selection query (§4.1). |
| `task_evaluation_aggregates` | `ix_task_eval_aggregates_task_cond` | `(task_id, condition_id)` | **UNIQUE B-Tree** | Enforces single aggregate row per experimental cell; enables idempotent upserts. (Doc 17 §3.4). |

### 4.2 PostgreSQL 17 DDL Locking Language & Mitigation
- Adding `rubric_relevance` to `performance_measurements` acquires an `AccessExclusiveLock`. Although table rewrite is avoided for nullable columns in PostgreSQL 17, the DDL command queues behind concurrent active transactions.
- **Mitigation:** The migration script must execute `SET lock_timeout = '5s';` immediately prior to `ALTER TABLE`. If lock acquisition exceeds 5 seconds, Alembic cleanly rolls back instead of blocking worker connections. (Doc 17 §3.1).

---

## 5. Transaction Boundaries & Concurrency Control

### 5.1 Append-Only Evaluation Sequence Allocation Algorithm
In PostgreSQL, `SELECT MAX(...) FOR UPDATE` is invalid SQL because aggregate functions cannot accept row-level locking clauses. Concurrency is serialized via parent-run row locking:

```
[Incoming Evaluation Request (run_id, evaluator_type)]
                        |
                        v
         BEGIN EXCLUSIVE DB TRANSACTION
                        |
                        v
       Step 1: Acquire Exclusive Parent Lock
  SELECT id FROM experimental_runs WHERE id = :run_id FOR UPDATE;
                        |
                        v
       Step 2: Allocate Next Monotonic Sequence
  SELECT COALESCE(MAX(evaluation_sequence), 0) + 1
  FROM evaluation_results
  WHERE run_id = :run_id AND evaluator_type = :evaluator_type;
                        |
                        v
       Step 3: Insert New Immutable Record
  INSERT INTO evaluation_results (id, run_id, evaluator_type, evaluation_sequence, ...)
  VALUES (gen_random_uuid(), :run_id, :evaluator_type, :next_seq, ...);
                        |
                        v
         COMMIT TRANSACTION (Releases Lock)
```

#### Collision Recovery Strategy
If an uncoordinated concurrent transaction attempts insertion with the same sequence, the composite unique constraint `ix_eval_results_run_type_seq` raises a `UniqueViolation` (SQLSTATE `23505`). The orchestrator catches this error, rolls back the sub-transaction, and retries sequence allocation up to **3 times** with exponential backoff ($25\text{ms}, 50\text{ms}, 100\text{ms}$). If all retries fail, it raises HTTP 409 Conflict. (Doc 15 §4.1).

### 5.2 Independent Latest-Valid-Result Selection (Zero Cross-Type Substitution)
Evaluator types are isolated partitions. Reporting and analysis queries must select latest valid results strictly per type:

```sql
-- Authoritative Query: Latest successful result per evaluator type
SELECT *
FROM evaluation_results
WHERE run_id = :run_id
  AND evaluator_type = :evaluator_type
  AND status = 'SUCCESS'
ORDER BY evaluation_sequence DESC
LIMIT 1;
```

**Non-Negotiable Rule:** `AUTOMATED`, `HUMAN`, and `ADJUDICATED` scores must **never** be coalesced, averaged, or substituted. Automated benchmark reports consume exclusively `AUTOMATED` records; human auditor reliability studies consume exclusively `HUMAN` and `ADJUDICATED` records. (Doc 15 §4.1).

---

## 6. Batch Lifecycle State Machine & Finalization Algorithm

The batch lifecycle enforces strict serialization between replicate dispatch, worker completion, and schedule reconciliation:

```mermaid
stateDiagram-v2
    [*] --> OPEN : Batch Creation
    OPEN --> FINALIZING : Finalization Triggered (Dispatch Frozen)
    FINALIZING --> FINALIZED : Atomic Reconciliation & Accounting Commit
    FINALIZING --> OPEN : Finalization Failure (Transaction Rollback)
    FINALIZED --> [*] : Immutably Sealed Benchmark
```

### 6.1 Two-Tier Batch Finalization Algorithm
1. **Tier 1 — Batch Lock & Dispatch Freeze:**
   - Transaction begins.
   - Acquires exclusive lock on batch:
     ```sql
     SELECT id, status FROM experiment_batches WHERE id = :batch_id FOR UPDATE;
     ```
   - Checks `status == 'OPEN'`. If `FINALIZING` or `FINALIZED`, aborts with error.
   - Sets `status = 'FINALIZING'` and `finalization_started_at = now()`.
   - **Effect:** New replicate creation requests checking batch status fail immediately with HTTP 409 Conflict (`BatchClosedError`). Worker dispatch is frozen.
2. **Tier 2 — Active Run Resolution (Row-Level Locking):**
   - Finalizer scans for non-terminal runs:
     ```sql
     SELECT id FROM experimental_runs
     WHERE batch_id = :batch_id AND status IN ('PENDING', 'RUNNING')
     FOR UPDATE;
     ```
   - Transitions all unresolved active runs to terminal state `ABANDONED` with execution reason `ABANDONED_EXECUTION_UNRESOLVED_AT_FINALIZATION`.
   - **Worker Race Resolution:**
     - *Worker Wins:* If worker committed `COMPLETED` before row lock was acquired, row status is already terminal; finalizer leaves it untouched.
     - *Finalizer Wins:* If finalizer committed `ABANDONED`, late worker update finds row in `ABANDONED` and is rejected with audit logging. (Doc 15 §3.5.2).
3. **Tier 3 — Frozen Schedule Manifest Reconciliation:**
   - *(Prerequisite Note: `metadata/scheduled_manifest_v1.0.json` is absent during initial design and must be generated and cryptographically frozen as a formal prerequisite prior to Task 5.4.3 execution; see §14.2).*
   - Loads frozen manifest $\mathcal{M}_{\text{scheduled}}$ (`metadata/scheduled_manifest_v1.0.json`, $N=540$).
   - Outer-joins manifest triples `(task_id, condition_id, replicate_index)` against recorded `experimental_runs`.
   - Manifest entries with no execution record are identified unambiguously as unobserved replicates ($N_{\text{unobserved}}$).
4. **Tier 4 — 5-State Accounting Verification:**
   - Validates the fundamental experimental identity across all cells:
     $$N_{\text{scheduled\_runs}} = N_{\text{successful}} + N_{\text{failed}} + N_{\text{indeterminate}} + N_{\text{unobserved}} + N_{\text{abandoned}}$$
   - Evaluates evaluable subset: $N_{\text{evaluable}} = N_{\text{successful}} + N_{\text{failed}}$.
   - If sum does not equal $N_{\text{scheduled}}$ ($540$ overall, $3$ per cell), transaction raises `AccountingMismatchError`.
5. **Tier 5 — Atomic Commit or Rollback:**
   - *On Success:* Updates `status = 'FINALIZED'`, `finalized_at = now()`, records reconciliation details in `audit_metadata`, and commits. Batch is sealed.
   - *On Failure:* **Atomic transaction rollback.** Batch status reverts to `OPEN` (never `FINALIZED`). Failure details are logged to an independent audit record. Idempotent retries are fully supported. (Doc 15 §3.5.2).

---

## 7. Task-Level Aggregation, Null Handling, and Pareto Analysis

### 7.1 Aggregation Formulas & Incremental Execution
The Task-Level Aggregator (`task_condition_summary`) computes metrics incrementally over available replicates:

| Metric | Mathematical Definition | Null / Edge Case Handling | Citation |
| :--- | :--- | :--- | :--- |
| **Operational Completion Rate** | $\text{OCR} = \frac{N_{\text{completed}}}{N_{\text{scheduled\_runs}}}$ | Always defined ($N_{\text{scheduled}} = 3$). Returns float in $[0.0, 1.0]$. | Doc 15 §3.6 |
| **Task Success Rate (TSR)** | $\text{TSR} = \frac{N_{\text{successful}}}{N_{\text{evaluable}}} \times 100\%$ | If $N_{\text{evaluable}} = 0$, returns `null` (never 0.0% or division by zero). | Doc 15 §3.6; Doc 13 §3 |
| **Evaluation Coverage** | $C_{\text{eval}} = \frac{N_{\text{evaluable}}}{N_{\text{scheduled\_runs}}} \times 100\%$ | If $N_{\text{scheduled}} = 0$, returns `null`. Both unobserved and abandoned runs reduce coverage. | Doc 15 §3.6 |
| **Mean Quality ($\bar{Q}_{\text{out}}$)** | $\frac{1}{k}\sum_{j=1}^k Q_j$ for $Q_j \neq \text{null}$ | If 0 completed runs with quality scores, returns `null`. | Doc 15 §3.6 |
| **Mean Latency ($\bar{T}_{\text{task}}$)** | $\frac{1}{k}\sum_{j=1}^k \text{latency}_j$ | If 0 completed runs with latency, returns `null`. Capped at 180,000 ms timeout ceiling. | Doc 15 §3.6; Doc 13 §5 |
| **Mean Tokens ($\bar{C}_{\text{task}}$)** | $\frac{1}{k}\sum_{j=1}^k \text{tokens}_j$ | If 0 completed runs with tokens, returns `null`. Distinguishes 0 tokens from missing tokens. | Doc 15 §3.6; Doc 13 §5 |
| **Efficiency Index ($J_{\text{eff}}$)** | $\bar{Q}_{\text{task}} \times \left(\frac{T_{\text{ref}}}{\bar{T}_{\text{task}}}\right)$, $T_{\text{ref}} = 30000\text{ms}$ | If $\bar{Q}$ or $\bar{T}$ is null, returns `null`. Hard capped at $10.0$. | Doc 15 §3.6; Doc 13 §5 |

### 7.2 Pareto Eligibility vs. Pareto Dominance Separation
These two concepts must **never be conflated**:

1. **Pareto Eligibility (Cell-Level Property):**
   - Stored on `task_evaluation_aggregates.pareto_eligible`.
   - A cell is eligible for ordinary tri-objective comparison **if and only if**:
     1. `aggregation_status == 'COMPLETE'` (all 3 repetitions completed).
     2. All three objective means ($\bar{Q}_{\text{task}}, \bar{T}_{\text{task}}, \bar{C}_{\text{task}}$) are strictly non-null.
   - If either condition fails, `pareto_eligible = False`. The cell remains in operational reliability analyses, but is excluded from continuous Pareto comparison and classified as `UNAVAILABLE_DUE_TO_INCOMPLETE_DATA`. (Doc 15 §3.7).
2. **Pareto Dominance (Cross-Condition Relation on Task $i$):**
   - Condition $X$ dominates Condition $Y$ on task $i$ ($X \succ_i Y$) iff **both** cells are Pareto-eligible, and:
     $$( \bar{Q}_X \ge \bar{Q}_Y \land \bar{T}_X \le \bar{T}_Y \land \bar{C}_X \le \bar{C}_Y ) \land ( \bar{Q}_X > \bar{Q}_Y \lor \bar{T}_X < \bar{T}_Y \lor \bar{C}_X < \bar{C}_Y )$$
   - Objectives: maximize quality ($\uparrow$), minimize latency ($\downarrow$), minimize tokens ($\downarrow$).
   - A single repetition does not establish dominance; dominance operates strictly on task-level means over $R=3$ replicates. (Doc 15 §3.7; Doc 12 §3.1).

---

## 8. Historical Store Update Safeguards & Gate Execution

Updates to `historical_performance_records` are performed by a controlled background worker and are **never an automatic side effect of evaluation**. (Doc 15 §5).

### 8.1 Seven Mandatory Eligibility Gates (All Must Pass)

```
[Candidate Evaluation Result]
             |
             v
   Gate 1: Condition Check ----------> run.condition_id == 'GROUP_C'
             | (Pass)
             v
   Gate 2: Split Check --------------> task.protocol_split == 'CALIBRATION'
             | (Pass)
             v
   Gate 3: Provenance Check ---------> evaluator_type == 'AUTOMATED'
             | (Pass)
             v
   Gate 4: Status Check -------------> status == 'SUCCESS'
             | (Pass)
             v
   Gate 5: Telemetry Completeness ---> latency, tokens, quality all non-null
             | (Pass)
             v
   Gate 6: Foreign Key Integrity ----> Valid run_id FK to experimental_runs
             | (Pass)
             v
   Gate 7: Idempotency Check --------> run_id NOT in aggregate source_run_ids
             | (Pass)
             v
   [INCREMENTAL HISTORICAL AGGREGATE UPDATE APPLIED]
```

#### Rejection Rules:
- If **any** gate fails, the record is skipped, a warning is logged with the specific failure reason, and **zero database modifications are made**.
- `HUMAN` and `ADJUDICATED` scores are strictly blocked from entering historical memory (prevents subjective auditor feedback loops).
- `HELD_OUT` partition outcomes are strictly blocked (prevents evaluation data leakage into adaptive team selection). (Doc 15 §5.1, §5.2).

---

## 9. Final Research Dataset Contract

- `FINAL_DATASET` is **not** an evaluator type and is **not** accepted by any API endpoint.
- It is a derived, offline, read-only scientific artifact assembled by an analysis script after all runs, automated evaluations, and human audits are complete.
- It aggregates the latest valid `AUTOMATED`, `HUMAN`, and `ADJUDICATED` evaluations per run into an immutable static dataset (CSV/Parquet) for publication and hypothesis testing (H1–H5).
- It is not stored in `evaluation_results` and does not interact with the evaluation service. (Doc 15 §4.2).

---

## 10. Test Strategy & Database Isolation Alignment

In strict accordance with Task 5.4.1.2 safety rules:
1. **Default-Safe Enforcement:** The test suite relies on the central pytest guard (`block_development_engine_under_pytest` in `backend/tests/conftest.py`). Any attempt to connect to `aether_db` during testing instantly raises `DatabaseSafetyError`.
2. **Mandatory Test Fixtures:**
   - All unit/integration tests for persistence and aggregation must declare `test_db_session: Session`.
   - All API tests must use `test_client: TestClient` (which binds `app.dependency_overrides[get_db] = lambda: test_db_session`).
   - Ad-hoc `create_engine(...)` targeting development credentials is strictly prohibited.
3. **Implementation-Ready Test Mapping:**

| Test Group | Target Tests | Core Invariants Verified | Citations |
| :--- | :--- | :--- | :--- |
| **Group B** | `TEST-PERSIST-01` to `07` | Append-only immutability, sequential numbering, parent row locking (`FOR UPDATE`), unique constraint, `ON DELETE RESTRICT` blocking parent run deletion. | Doc 16 §2 (Group B) |
| **Group C** | `TEST-AGGR-01` to `06` | Incremental aggregation, 3/3 complete vs partial, null telemetry handling, Pareto eligibility gating, $J_{\text{eff}}$ calculation. | Doc 16 §2 (Group C) |
| **Group D** | `TEST-ISOL-01` to `06` | Group A/B historical retrieval absence, Group C calibration-only filter, 7 historical worker eligibility gates, duplicate prevention in `source_run_ids`. | Doc 16 §2 (Group D) |
| **Group E** | `TEST-BATCH-01` to `11` | Batch lifecycle (`OPEN`, `FINALIZING`, `FINALIZED`), dispatch freeze, worker race resolution, manifest reconciliation ($N=540$), atomic rollback leaves batch `OPEN`. | Doc 16 §2 (Group E) |
| **Group F** | `TEST-ACCT-01` to `05` | Mutually exclusive 5-state accounting identity ($N_{\text{sched}} = 540$), TSR evaluable denominator, coverage calculation, zero-denominator safety. | Doc 16 §2 (Group F) |
| **Group G** | `TEST-API-01` to `06` | `POST /api/evaluation/evaluate-run`, `GET /api/evaluation/task-summary/{task_id}`, 409 human duplicate conflict, schema validation. | Doc 16 §2 (Group G) |

---

## 11. Migration Ordering & Rollback Strategy

Migrations must be applied in strict linear sequence following existing Alembic revisions (`d7ab4a61601e` -> `bee8c24b9098`):

```
[Migration 1: rubric_relevance]
  - Target: performance_measurements
  - Operational Guard: SET lock_timeout = '5s'
                 |
                 v
[Migration 2: experiment_batches & batch_id]
  - Target: experiment_batches (New) + experimental_runs.batch_id (FK, SET NULL)
                 |
                 v
[Migration 3: evaluation_results]
  - Target: evaluation_results (New, Append-Only)
  - Key Constraint: ON DELETE RESTRICT on run_id
  - Unique Index: (run_id, evaluator_type, evaluation_sequence)
                 |
                 v
[Migration 4: task_evaluation_aggregates]
  - Target: task_evaluation_aggregates (New)
  - Key Constraint: ON DELETE CASCADE on task_id
  - Unique Index: (task_id, condition_id)
```

### Rollback Strategy:
- Each migration script implements an exact, fully verified `downgrade()` function dropping constraints, indexes, columns, and tables in reverse dependency order.
- Rolling back Migration 4 leaves Migration 3 intact; rolling back Migration 3 leaves experimental runs and batches intact. (Doc 17 §3.1–§3.4).

---

## 12. Unresolved Design Decisions & Architectural Recommendations

In compliance with project instructions, details not explicitly frozen in Documents 12–18 were initially documented as open architectural considerations. Following the independent design audit, these have been formally resolved in Section 14:

1. **Multi-Batch Aggregation Scoping:** Formally resolved in §14.1 (Decision 1). The schema implements `UNIQUE (task_id, condition_id)` strictly per Document 17 without `batch_id`.
2. **Historical Worker Trigger Mechanism:** Formally resolved in §14.3 (Decision 3). Deferred to Task 5.4.4.
3. **Database Staging Table vs In-Memory Manifest Loading:** Formally resolved in §14.3 (Decision 3). In-memory loading remains proposed; final decision deferred to Task 5.4.3 without adding a staging table to Task 5.4.2.2 migrations.

---

## 13. Traceability Matrix to Frozen Specifications

| Design Element | Frozen Document Citation | Status |
| :--- | :--- | :---: |
| Append-only evaluation results schema | Doc 15 §4.0, §4.1; Doc 17 §3.3 | **Preserved Exactly** |
| `ON DELETE RESTRICT` on `evaluation_results.run_id` | Doc 17 §3.3; Doc 16 Group B (`TEST-PERSIST-07`) | **Preserved Exactly** |
| Parent-run row locking (`FOR UPDATE`) for sequence allocation | Doc 15 §4.1 | **Preserved Exactly** |
| Unique sequence constraint `(run_id, evaluator_type, evaluation_sequence)` | Doc 15 §4.1; Doc 17 §3.3 | **Preserved Exactly** |
| Independent latest-valid-result selection (zero cross-type substitution) | Doc 15 §4.1 | **Preserved Exactly** |
| Authoritative batch lifecycle (`OPEN`, `FINALIZING`, `FINALIZED`) | Doc 15 §3.5.2, §10; Doc 17 §3.2 | **Preserved Exactly** |
| Batch finalization failure rollback leaves batch `OPEN` | Doc 15 §3.5.2 (R10 revision) | **Preserved Exactly** |
| Active run transition to `ABANDONED` at finalization boundary | Doc 15 §3.5.2 | **Preserved Exactly** |
| 5-State accounting identity ($N_{\text{sched}} = N_{\text{succ}} + N_{\text{fail}} + N_{\text{indet}} + N_{\text{unobs}} + N_{\text{aban}}$) | Doc 15 §3.5.2, §3.6; Doc 16 Group F | **Preserved Exactly** |
| TSR evaluable denominator ($N_{\text{evaluable}} = N_{\text{successful}} + N_{\text{failed}}$) | Doc 15 §3.6; Doc 13 §3 | **Preserved Exactly** |
| Strict separation of Pareto eligibility from Pareto dominance | Doc 15 §3.7; Doc 12 §3.1 | **Preserved Exactly** |
| Efficiency index $J_{\text{eff}}$ formula and 10.0 ceiling | Doc 15 §3.6; Doc 13 §5 | **Preserved Exactly** |
| 7 eligibility gates for Group C historical memory update | Doc 15 §5.1, §5.2 | **Preserved Exactly** |
| `FINAL_DATASET` as derived offline read-only artifact | Doc 15 §4.2 | **Preserved Exactly** |
| Linear migration sequence (Migrations 1 to 4) | Doc 17 §3.1–§3.4 | **Preserved Exactly** |
| `SET lock_timeout = '5s'` for PostgreSQL 17 DDL lock | Doc 17 §3.1 | **Preserved Exactly** |
| Frozen 540-record manifest (`metadata/scheduled_manifest_v1.0.json`) | Doc 17 §3.5 | **Future Experimental Prerequisite (Absent)** |
| Default-safe database test isolation fixtures (`test_db_session`, `test_client`) | Doc 20 §3.3, §3.4 | **Preserved Exactly** |

---

## 14. Formal Design Decision Closure & Implementation Boundaries (Task 5.4.2.1.1)

Pursuant to the independent design audit of Document 21, the following design decisions and operational prerequisites are formally resolved and closed prior to Task 5.4.2.2 (SQLAlchemy model and Alembic migration implementation):

### 14.1 Decision 1: Aggregation Identity (`task_evaluation_aggregates`)
- **Resolution:** For the current Phase 5 single-batch benchmark, `task_evaluation_aggregates` must implement:
  ```sql
  UNIQUE (task_id, condition_id)
  ```
- **Constraint Mandate:** `batch_id` shall **NOT** be added to this unique key or table schema in Task 5.4.2.2.
- **Formal Rationale:**
  1. The Phase 5 experimental design evaluates exactly one controlled benchmark batch consisting of 60 authentic tasks $\times$ 3 conditions $\times$ 3 repetitions = 540 scheduled runs.
  2. Frozen Document 17 §3.4 explicitly specifies the `(task_id, condition_id)` composite unique index.
  3. Multi-batch comparative benchmarking is outside the active implementation scope. Any future multi-batch expansion represents a separate schema evolution subject to independent architectural review and migration planning.
- **Specification Status:** Document 17 remains untouched and authoritative.

### 14.2 Decision 2: Scheduled Manifest Prerequisite (`metadata/scheduled_manifest_v1.0.json`)
- **Status Classification:** **ABSENT — FUTURE EXPERIMENTAL PREREQUISITE**.
- **Audit Finding:** The independent audit verified that `metadata/scheduled_manifest_v1.0.json` does not currently exist in the repository or filesystem, and the `tasks` catalog currently contains development test rows rather than the finalized 60 benchmark tasks.
- **Generation & Freezing Lifecycle:**
  1. The manifest must **NOT** be created during Task 5.4.2.1.1 or Task 5.4.2.2.
  2. No SHA-256 digest is claimed or calculated at this stage.
  3. The manifest must be generated only after the authentic 60-task catalog has been fully finalized and seeded in the database.
- **Acceptance Gate for Task 5.4.3 (Batch Finalizer):** Before the Task 5.4.3 batch finalizer implementation can be accepted, the manifest must:
  - Contain all 60 authentic task IDs (zero synthetic or placeholder IDs).
  - Represent all 3 experimental conditions (`GROUP_A`, `GROUP_B`, `GROUP_C`).
  - Represent exactly 3 repetitions per task-condition cell ($R \in \{1, 2, 3\}$).
  - Contain exactly 540 scheduled run identities.
  - Be canonically serialized (sorted by task, condition, replicate).
  - Have a published, reproducible SHA-256 cryptographic digest.
  - Be committed and frozen under Git revision control prior to experimental dispatch.

### 14.3 Decision 3: Deferred Implementation Choices
- **Historical Worker Execution Trigger:**
  - **Resolution:** Deferred to Task 5.4.4 (Historical Worker Implementation).
  - **Scope Boundary:** No CLI command, cron automation, or administrative API endpoint shall be implemented in Task 5.4.2.2.
- **Manifest Loading Strategy:**
  - **Resolution:** In-memory canonical JSON loading remains the primary proposed approach.
  - **Scope Boundary:** Final operational selection is deferred to Task 5.4.3. No manifest staging table shall be introduced to the database schema in Task 5.4.2.2 unless a separately reviewed and justified requirement emerges.

### 14.4 Security, Report Hygiene & Credential Protection Mandate
- **Strict Prohibition:** Plaintext database credentials, passwords, tokens, and raw connection strings must **NEVER** appear in:
  - Terminal commands or shell transcripts.
  - Antigravity completion reports or user messages.
  - Architecture documents, specifications, or markdown artifacts.
  - Project logbooks (`ANTIGRAVITY_MASTER_LOG.md`, `CHANGELOG.md`, `PHASE_PROGRESS.md`).
  - Git commits or staged files.
- **Operational Requirement:** All future maintenance scripts, test fixtures, and CLI executions must resolve database URLs programmatically through environment-based application configuration (`backend.config.settings.DATABASE_URL` and `settings.TEST_DATABASE_URL`).
- **Audit Note:** No claims of password rotation shall be made unless independently verified by empirical command execution.

