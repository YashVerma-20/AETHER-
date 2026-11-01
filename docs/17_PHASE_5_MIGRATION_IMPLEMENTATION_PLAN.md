# Phase 5 — Migration Implementation Plan

## Document Metadata
- **Document ID:** `docs/17_PHASE_5_MIGRATION_IMPLEMENTATION_PLAN.md`
- **Phase:** Phase 5 — Evaluation and Metrics Engine
- **Task Reference:** Task 5.2 — Test Harness and Migration Preparation
- **Author:** AETHER Research & Development Team (Antigravity)
- **Status:** Draft / Implementation Plan
- **Baseline Git Checkpoint:** `793ae78c7bfedcd7433dacf350116371dfa07220`
- **Database Engine:** PostgreSQL 17 (Dedicated AETHER Cluster on TCP port 5433)
- **Migration Framework:** Alembic (`backend/alembic/`)
- **Authoritative Architecture:** `docs/15_PHASE_5_EVALUATION_ENGINE_ARCHITECTURE.md`

---

## 1. Existing Database Schema Inspection

The AETHER database foundation was established in Phase 3 under `backend/models.py` and materialized via Alembic migrations in `backend/alembic/versions/`.

### 1.1 Existing Alembic Migration History
1. `d7ab4a61601e_create_initial_8_research_tables.py`
   - Created the 8 foundational tables: `experimental_conditions`, `tasks`, `experimental_runs`, `agent_execution_records`, `performance_measurements`, `team_selection_decisions`, `decision_explanations`, `historical_performance_records`.
2. `bee8c24b9098_add_source_run_ids_to_historical_.py`
   - Added column `source_run_ids` (JSONB, non-nullable) to `historical_performance_records` for empirical run traceability.

### 1.2 Inspection of Verified Phase 3 Tables
| Existing Table | Primary Key | Key Foreign Keys & Constraints | Current Scope in Phase 4 |
|---|---|---|---|
| `tasks` | `id` (UUID) | Unique index on `task_key`; indexes on `category`, `complexity_level`, `protocol_split`. | Holds 60 benchmark research tasks. |
| `experimental_conditions` | `id` (String 32) | Primary key string: `GROUP_A`, `GROUP_B`, `GROUP_C`. | Defines the three treatment policies. |
| `experimental_runs` | `id` (UUID) | FK `task_id` -> `tasks.id`; FK `condition_id` -> `experimental_conditions.id`. Unique index `ix_runs_task_condition_runnum` on `(task_id, condition_id, run_number)`. | Persists execution runs ($R=1..3$). |
| `agent_execution_records` | `id` (UUID) | FK `run_id` -> `experimental_runs.id` (CASCADE). Index on `agent_name`. | Captures per-node execution telemetry. |
| `performance_measurements` | `id` (UUID) | FK `run_id` -> `experimental_runs.id` (CASCADE, UNIQUE). 1-to-1 with run. | Inline reviewer agent quality & latency. |
| `team_selection_decisions` | `id` (UUID) | FK `run_id` -> `experimental_runs.id` (CASCADE, UNIQUE); FK `task_id`; FK `condition_id`. | Topology selection record. |
| `decision_explanations` | `id` (UUID) | FK `decision_id` -> `team_selection_decisions.id` (CASCADE, UNIQUE). | Traceability rationale for H4. |
| `historical_performance_records` | `id` (UUID) | Unique index `ix_hist_cat_comp_topo_proto` on `(task_category, complexity_level, topology_signature, protocol_origin)`. | Group C calibration experience aggregates. |

---

## 2. Database Compatibility Matrix

The following matrix compares proposed structures from [`docs/15_PHASE_5_EVALUATION_ENGINE_ARCHITECTURE.md`](file:///d:/AETHER/docs/15_PHASE_5_EVALUATION_ENGINE_ARCHITECTURE.md) against the actual repository models:

| Proposed Structure | Existing Equivalent | Required Change | Migration Required | Technical Risk | Mitigation Strategy |
|---|---|---|---|---|---|
| `evaluation_results` | None | Create new append-only table for versioned offline evaluation. | **Yes** (New Table) | Low | Define composite unique index on `(run_id, evaluator_type, evaluation_sequence)`. Foreign key `ON DELETE RESTRICT` on `run_id` to safeguard empirical provenance from parent run deletion. |
| `task_evaluation_aggregates` | None | Create new table for incremental task-condition summaries. | **Yes** (New Table) | Low | Define unique index on `(task_id, condition_id)`. Non-blocking upserts. Foreign key `ON DELETE CASCADE` to tasks. |
| `experiment_batches` | None | Create new table for batch lifecycle tracking (`OPEN`, `FINALIZING`, `FINALIZED`). | **Yes** (New Table) | Low | Index on `status`. Explicit enum/string check constraint. |
| `experimental_runs.batch_id` | None | Add nullable foreign key column referencing `experiment_batches.id`. | **Yes** (New Column) | Low | Nullable column allows full backwards compatibility with existing Phase 4 standalone runs. Index on `batch_id`. |
| `performance_measurements.rubric_relevance` | None | Add nullable Float column to store relevance rubric dimension. | **Yes** (New Column) | Low | In PostgreSQL 17, adding a nullable column avoids table rewrite, but still acquires an `AccessExclusiveLock` for metadata update, briefly blocking reads and writes. Mitigation: apply `SET lock_timeout = '5s'` and run during low-activity maintenance window. |
| `scheduled_replicates` manifest | Code logic | Materialize authoritative frozen manifest artifact `metadata/scheduled_manifest_v1.0.json` (540 records) verified by SHA-256 hash. Optional DB staging table. | **No** (Static Artifact / Staging) | Low | Dynamic SQL view alone rejected as sole mechanism due to catalog drift risk. Static versioned JSON artifact with cryptographic SHA-256 verification provides frozen immutability. |

---

## 3. Detailed Migration Specifications

All migrations will be authored as standard Alembic revision scripts in `backend/alembic/versions/` following the existing project structure.

### Migration 1: Add `rubric_relevance` to `performance_measurements`
- **Target Table:** `performance_measurements`
- **Operation:** `op.add_column('performance_measurements', sa.Column('rubric_relevance', sa.Float(), nullable=True))`
- **Data Type:** `Float` (IEEE 754 double precision)
- **Nullability:** `nullable=True` (preserves existing Phase 4 records without backfilling)
- **Default:** `None`
- **Existing Data Compatibility:** Fully compatible. Existing Phase 4 records retain `NULL` for `rubric_relevance` without error.
- **PostgreSQL 17 Locking Behavior & Operational Precautions:**
  - In PostgreSQL 17, adding a nullable column without a default value does not rewrite the table (`heap` rewrite avoided).
  - However, the operation acquires an **`AccessExclusiveLock`** on `performance_measurements`, which conflicts with all concurrent operations (blocking both `SELECT` and `INSERT`/`UPDATE`/`DELETE`).
  - While the metadata update itself takes less than 1 ms, the DDL command can be blocked waiting for concurrent transactions to finish, and in turn queues behind itself all subsequent queries.
  - **Operational Precautions:**
    1. Set explicit lock timeout: execute `SET lock_timeout = '5s';` immediately prior to the `ALTER TABLE` statement. If concurrent transactions prevent lock acquisition within 5 seconds, Alembic aborts cleanly rather than causing an operational connection backlog.
    2. Apply during a scheduled maintenance window when active pipeline execution workers are paused.
    3. Verify lock release immediately post-migration.
- **Rollback:** `op.drop_column('performance_measurements', 'rubric_relevance')`

### Migration 2: Create `experiment_batches` Table & Add `batch_id` to `experimental_runs`
- **Target Table 1:** `experiment_batches` (New)
  - `id`: `UUID` primary key (default `gen_random_uuid()`)
  - `name`: `String(128)`, `nullable=False`
  - `description`: `Text`, `nullable=True`
  - `status`: `String(32)`, `nullable=False`, default `'OPEN'` (Check constraint: `status IN ('OPEN', 'FINALIZING', 'FINALIZED')`)
  - `created_at`: `DateTime(timezone=True)`, `nullable=False`, server default `now()`
  - `finalization_started_at`: `DateTime(timezone=True)`, `nullable=True`
  - `finalized_at`: `DateTime(timezone=True)`, `nullable=True`
  - `finalized_by`: `String(128)`, `nullable=True`
  - `audit_metadata`: `JSONB`, `nullable=True`
  - **Index:** `op.create_index('ix_experiment_batches_status', 'experiment_batches', ['status'])`
- **Target Table 2:** `experimental_runs` (Column addition)
  - `op.add_column('experimental_runs', sa.Column('batch_id', postgresql.UUID(as_uuid=True), nullable=True))`
  - **Foreign Key:** `op.create_foreign_key('fk_runs_batch_id', 'experimental_runs', 'experiment_batches', ['batch_id'], ['id'], ondelete='SET NULL')`
  - **Index:** `op.create_index('ix_runs_batch_id', 'experimental_runs', ['batch_id'])`
- **Existing Data Compatibility:** Existing runs have `batch_id = NULL` (treated as standalone/legacy runs).
- **Rollback:**
  - `op.drop_constraint('fk_runs_batch_id', 'experimental_runs', type_='foreignkey')`
  - `op.drop_index('ix_runs_batch_id', 'experimental_runs')`
  - `op.drop_column('experimental_runs', 'batch_id')`
  - `op.drop_index('ix_experiment_batches_status', 'experiment_batches')`
  - `op.drop_table('experiment_batches')`

### Migration 3: Create `evaluation_results` Table
- **Target Table:** `evaluation_results` (New, Append-Only)
  - `id`: `UUID` primary key (default `gen_random_uuid()`)
  - `run_id`: `UUID`, `nullable=False` (FK -> `experimental_runs.id`, `ondelete='RESTRICT'`)
  - **Foreign Key Rationale (`ON DELETE RESTRICT`):** Append-only evaluation records represent primary scientific observations and provenance. While child operational execution telemetry (`agent_execution_records`) may cascade with parent runs during developmental cleanups, evaluation records must be permanently protected from accidental parent run deletion. Using `ON DELETE RESTRICT` (or `NO ACTION`) ensures PostgreSQL rejects any attempt to delete an `experimental_runs` record if associated evaluation results exist, maintaining research auditability and preventing silent loss of experimental evaluation history.
  - `evaluator_type`: `String(32)`, `nullable=False` (Check constraint: `evaluator_type IN ('AUTOMATED', 'HUMAN', 'ADJUDICATED')`)
  - `evaluation_sequence`: `Integer`, `nullable=False`
  - `rubric_version`: `String(32)`, `nullable=False`, default `'v1.0'`
  - `model_name`: `String(64)`, `nullable=True`
  - `model_prompt_version`: `String(32)`, `nullable=True`
  - `evaluator_id`: `String(128)`, `nullable=True`
  - `evaluation_timestamp`: `DateTime(timezone=True)`, `nullable=False`, server default `now()`
  - `rubric_correctness`: `Float`, `nullable=True`
  - `rubric_completeness`: `Float`, `nullable=True`
  - `rubric_coherence`: `Float`, `nullable=True`
  - `rubric_relevance`: `Float`, `nullable=True`
  - `rubric_quality_score`: `Float`, `nullable=True`
  - `constraint_success`: `Boolean`, `nullable=True`
  - `constraint_score`: `Float`, `nullable=True`
  - `constraint_details`: `JSONB`, `nullable=True`
  - `pipeline_completion`: `Boolean`, `nullable=True`
  - `task_success`: `Boolean`, `nullable=True`
  - `task_success_reason`: `String(128)`, `nullable=True`
  - `telemetry_snapshot`: `JSONB`, `nullable=True`
  - `status`: `String(32)`, `nullable=False`, default `'SUCCESS'` (Check constraint: `status IN ('SUCCESS', 'INCOMPLETE', 'FAILED')`)
  - `error_message`: `Text`, `nullable=True`
  - `created_at`: `DateTime(timezone=True)`, `nullable=False`, server default `now()`
- **Indexes & Unique Constraints:**
  - `op.create_index('ix_eval_results_run_type_seq', 'evaluation_results', ['run_id', 'evaluator_type', 'evaluation_sequence'], unique=True)`
  - `op.create_index('ix_eval_results_run_type_status', 'evaluation_results', ['run_id', 'evaluator_type', 'status'])`
- **Rollback:**
  - `op.drop_index('ix_eval_results_run_type_status', 'evaluation_results')`
  - `op.drop_index('ix_eval_results_run_type_seq', 'evaluation_results')`
  - `op.drop_table('evaluation_results')`

### Migration 4: Create `task_evaluation_aggregates` Table
- **Target Table:** `task_evaluation_aggregates` (New)
  - `id`: `UUID` primary key (default `gen_random_uuid()`)
  - `task_id`: `UUID`, `nullable=False` (FK -> `tasks.id`, `ondelete='CASCADE'`)
  - `condition_id`: `String(32)`, `nullable=False` (FK -> `experimental_conditions.id`)
  - `scheduled_repetitions`: `Integer`, `nullable=False`, default 3
  - `observed_repetitions`: `Integer`, `nullable=False`, default 0
  - `completed_repetitions`: `Integer`, `nullable=False`, default 0
  - `failed_count`: `Integer`, `nullable=False`, default 0
  - `timed_out_count`: `Integer`, `nullable=False`, default 0
  - `in_progress_count`: `Integer`, `nullable=False`, default 0
  - `batch_finalized`: `Boolean`, `nullable=False`, default False
  - `operational_completion_rate`: `Float`, `nullable=False`, default 0.0
  - `successful_evaluations_count`: `Integer`, `nullable=False`, default 0
  - `failed_evaluations_count`: `Integer`, `nullable=False`, default 0
  - `indeterminate_evaluations_count`: `Integer`, `nullable=False`, default 0
  - `unobserved_runs_count`: `Integer`, `nullable=False`, default 0
  - `abandoned_runs_count`: `Integer`, `nullable=False`, default 0
  - `evaluable_runs_count`: `Integer`, `nullable=False`, default 0
  - `task_success_rate`: `Float`, `nullable=True`
  - `evaluation_coverage`: `Float`, `nullable=True`
  - `mean_quality`: `Float`, `nullable=True`
  - `std_quality`: `Float`, `nullable=True`
  - `mean_latency_ms`: `Float`, `nullable=True`
  - `std_latency_ms`: `Float`, `nullable=True`
  - `mean_total_tokens`: `Float`, `nullable=True`
  - `std_total_tokens`: `Float`, `nullable=True`
  - `efficiency_index_j_eff`: `Float`, `nullable=True`
  - `aggregation_status`: `String(32)`, `nullable=False`, default `'UNAVAILABLE'`
  - `pareto_eligible`: `Boolean`, `nullable=False`, default False
  - `telemetry_completeness`: `JSONB`, `nullable=True`
  - `last_calculated_at`: `DateTime(timezone=True)`, `nullable=False`, server default `now()`
- **Indexes & Unique Constraints:**
  - `op.create_index('ix_task_eval_aggregates_task_cond', 'task_evaluation_aggregates', ['task_id', 'condition_id'], unique=True)`
- **Rollback:**
  - `op.drop_index('ix_task_eval_aggregates_task_cond', 'task_evaluation_aggregates')`
  - `op.drop_table('task_evaluation_aggregates')`

---

### 3.5 Scheduled Manifest Architecture and Trade-off Analysis
To ensure exact reconciliation of all 540 scheduled experimental repetitions during batch finalization, the system requires an authoritative reference manifest $\mathcal{M}_{\text{scheduled}}$.

#### 3.5.1 Trade-off Analysis of Manifest Representations
Three representations were evaluated:
1. **Dynamic SQL View (`tasks CROSS JOIN conditions ...`):**
   - *Pros:* Zero storage overhead; automatically reflects all tasks and conditions in the database.
   - *Cons:* **Rejected as the sole manifest mechanism.** Because `tasks` and `conditions` tables are mutable, any catalog mutation (e.g. adding a pilot task, deactivating a task, or modifying conditions) dynamically shifts the view output, violating the requirement of a frozen, immutable 540-repetition benchmark schedule.
2. **Dedicated Database Table (`scheduled_replicates`):**
   - *Pros:* Enables native SQL joins, foreign key enforcement to tasks and conditions, and relational indexing.
   - *Cons:* Requires a separate database migration, schema maintenance, and risk of database-specific drift across environments.
3. **Version-Controlled Static Manifest Artifact (`metadata/scheduled_manifest_v1.0.json`):**
   - *Pros:* **Recommended primary source of truth.** Completely immutable, frozen under Git revision control, independent of database catalog modifications, and cryptographically verified via a published SHA-256 hash. Can be loaded into memory or staged into a temporary table during batch reconciliation.

#### 3.5.2 Manifest Specification
- **Primary Source of Truth:** `metadata/scheduled_manifest_v1.0.json` (version-controlled static JSON artifact; confirmed not excluded by `.gitignore`).
- **Artifact Status:** Future planning prerequisite. The manifest does not exist at this planning baseline; its generation and cryptographic freezing constitute a formal prerequisite prior to experimental batch execution.
- **Task ID Authenticity:** All 60 `task_id` UUID values must be sourced exclusively from the finalized benchmark task catalog in the `tasks` table. No synthetic, placeholder, or fabricated task IDs may be used.
- **Manifest Version:** `v1.0`
- **Expected Repetition Count:** Exactly 540 records ($60 \text{ tasks} \times 3 \text{ conditions} \times 3 \text{ replicates}$).
- **Unique Triple Identity:** Every entry must possess a strictly unique tuple `(task_id, condition_id, replicate_index)` where `replicate_index \in \{1, 2, 3\}` and `condition_id \in \{\text{'GROUP\_A'}, \text{'GROUP\_B'}, \text{'GROUP\_C'}\}`.
- **Generation & Freezing Lifecycle:** The manifest is generated, canonically sorted, and frozen under Git revision control prior to experimental dispatch. Once generated, it is immutable and protected from accidental modification.
- **Cryptographic Integrity Verification:** The file header specifies `manifest_version`, `created_at`, `total_replicates`, and `sha256_hash`. The Evaluation Orchestrator computes the reproducible SHA-256 hash over the canonical JSON replicate array upon load to verify that no task or condition has been altered, injected, or removed.
- **Optional Database Staging Table:** If relational SQL queries require an in-database manifest, a read-only staging table `scheduled_replicates` can be populated directly from `metadata/scheduled_manifest_v1.0.json` during the migration process.

---

## 4. Migration Execution & Safety Protocol

### 4.1 Pre-Migration Repository and Database Checks
Before applying migrations in a future task:
1. Verify git working tree is clean on `main`.
2. Verify live connectivity to PostgreSQL 17 on port 5433 using `GET /health/database` or `backend/database.py:check_database_connection`.
3. Verify current Alembic migration head matches `bee8c24b9098` via `alembic current`.

### 4.2 Database Backup Requirements
Prior to applying any DDL changes to PostgreSQL:
```bash
# Execute local schema and data dump to a secure, git-ignored backup directory
pg_dump -h 127.0.0.1 -p 5433 -U aether_user -d aether_db -F c -b -v -f "backups/pre_phase5_backup_$(date +%Y%m%d_%H%M%S).dump"
```
*Note: Credentials must be supplied via `.env` / `pgpass`, never hard-coded in commands or commit logs.*

### 4.3 Proposed Migration Order & Foreign Key Hierarchy
The migrations must execute in strict dependency order:
```
Migration 1: performance_measurements.rubric_relevance (Standalone column addition)
     ↓
Migration 2: experiment_batches table & experimental_runs.batch_id FK (Batch tracking foundation)
     ↓
Migration 3: evaluation_results table (Depends on experimental_runs)
     ↓
Migration 4: task_evaluation_aggregates table (Depends on tasks & experimental_conditions)
```

### 4.4 Migration Verification Procedures
After applying migrations via `alembic upgrade head`:
1. Execute `alembic current` and verify new head revision.
2. Query `information_schema.tables` and `information_schema.columns` to verify:
   - Column `rubric_relevance` on `performance_measurements`.
   - Tables `experiment_batches`, `evaluation_results`, `task_evaluation_aggregates`.
   - Column `batch_id` on `experimental_runs`.
3. Verify all unique constraints and indexes via `pg_indexes`.
4. Run regression suite (`pytest backend/tests/test_foundation.py backend/tests/test_baseline_pipeline.py`) to confirm zero regressions on existing models and queries.

---

## 5. Migration Acceptance Criteria
A migration task is accepted if and only if:
1. All 4 migration scripts generate and upgrade without error on PostgreSQL 17.
2. Downgrades execute cleanly back to baseline `bee8c24b9098` without orphan tables or constraint leaks.
3. Existing Phase 4 execution records remain 100% intact with zero data loss.
4. Foreign Key Protection: Attempting to delete an `experimental_runs` record that has associated `evaluation_results` records is blocked by PostgreSQL foreign key constraint (`ON DELETE RESTRICT`), raising an `IntegrityError` and preserving immutable evaluation provenance. (Deleting a task still cleanly deletes associated `task_evaluation_aggregates` via `ON DELETE CASCADE` as aggregates are derived summaries).
5. All regression tests pass without modification to existing test assertions.

