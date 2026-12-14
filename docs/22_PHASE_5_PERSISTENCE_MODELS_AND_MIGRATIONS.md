# Phase 5 — Persistence Models and Alembic Migrations Implementation

**Document ID:** `AETHER-PH5-DOC-22`  
**Task:** Phase 5, Task 5.4.2.2 — SQLAlchemy Models and Alembic Migrations Implementation  
**Baseline Git Commit:** `e99fbca9700f643fe772b0f8e5075b972f5f1245`  
**Status:** IMPLEMENTED AND EMPIRICALLY VERIFIED  
**Authoritative References:** Documents 12, 13, 14, 15, 16, 17, 18, 19, 20, 21  

---

## 1. Executive Summary & Scope

This document records the complete implementation and empirical verification of the **Evaluation Persistence and Relational Schema Layer** designed in Document 21 (`docs/21_PHASE_5_PERSISTENCE_AND_AGGREGATION_DESIGN.md`).

In strict compliance with Task 5.4.2.2 instructions and frozen Phase 5 specifications:
1. **Models Implemented:** Added `ExperimentBatch`, `EvaluationResult`, and `TaskEvaluationAggregate` to `backend/models.py`; updated `ExperimentalRun` with `batch_id` foreign key; updated `PerformanceMeasurement` with `rubric_relevance` ($D_4$) column.
2. **Strict Single-Batch Aggregation Identity:** `task_evaluation_aggregates` implements `UNIQUE (task_id, condition_id)`. In accordance with Decision 1 (Task 5.4.2.1.1), `batch_id` was **not** added to this table or its unique key.
3. **Linear Alembic Migrations:** Created 4 reversible migrations in `backend/alembic/versions/` (`c1a8f3b20001` through `c4d8f3b20004`), forming a strict linear DAG from `bee8c24b9098`. Every migration script enforces `SET lock_timeout = '5s'` for DDL lock acquisition safety.
4. **Isolated Migration Testing:** Migrations were tested strictly against the isolated test database `aether_test_db:5433` (tested upgrade, downgrade, and re-upgrade). Zero migrations were executed against `aether_db`.
5. **Empirical Row Integrity:** Development database `aether_db` row counts remain exactly untouched (5 tasks, 5 runs, 3 conditions).
6. **Default-Safe Test Suite:** All 81 unit and integration tests passed in 0.97s under default-safe test isolation.

---

## 2. Implemented SQLAlchemy Models & Schema Architecture

All entity definitions are centralized in `backend/models.py`.

### 2.1 `ExperimentBatch` (`experiment_batches`)
- **Purpose:** Authoritative root entity for batch lifecycle tracking, dispatch freezing, and schedule reconciliation.
- **Table Definition:**
  ```python
  class ExperimentBatch(Base):
      __tablename__ = "experiment_batches"

      id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
      name = Column(String(128), nullable=False)
      description = Column(Text, nullable=True)
      status = Column(String(32), nullable=False, default="OPEN")  # OPEN, FINALIZING, FINALIZED
      created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
      finalization_started_at = Column(DateTime(timezone=True), nullable=True)
      finalized_at = Column(DateTime(timezone=True), nullable=True)
      finalized_by = Column(String(128), nullable=True)
      audit_metadata = Column(JSONB, nullable=True)

      runs = relationship("ExperimentalRun", back_populates="batch")

      __table_args__ = (
          CheckConstraint("status IN ('OPEN', 'FINALIZING', 'FINALIZED')", name="ck_batch_status"),
          Index("ix_experiment_batches_status", "status"),
      )
  ```

### 2.2 `EvaluationResult` (`evaluation_results`)
- **Purpose:** Store for offline versioned evaluation records across `AUTOMATED`, `HUMAN`, and `ADJUDICATED` evaluations.
- **Relational Protections vs Application-Level Immutability:**
  - *PostgreSQL Engine Enforcements:*
    - `run_id`: Foreign key referencing `experimental_runs.id` with **`ON DELETE RESTRICT`**. Prevents accidental deletion of parent experimental runs from destroying empirical evaluation evidence.
    - `(run_id, evaluator_type, evaluation_sequence)`: Composite unique index enforcing physical sequence isolation per evaluator type at the database level. Duplicate insertions with identical sequence fail with `IntegrityError` (`23505`).
    - Check constraints enforce positive sequence (`evaluation_sequence >= 1`), valid evaluator types (`AUTOMATED`, `HUMAN`, `ADJUDICATED`), and valid statuses (`SUCCESS`, `INCOMPLETE`, `FAILED`).
  - *Application-Level Append-Only Enforcement:*
    - The evaluation persistence layer implements strictly insert-only routines (`INSERT INTO evaluation_results ...`) with monotonically allocated sequences.
    - There are zero update or delete endpoints or repository methods.
  - *Absence of Database-Level Trigger:*
    - The schema does **not** install a PostgreSQL `BEFORE UPDATE OR DELETE` trigger on `evaluation_results`. Direct SQL mutation via raw SQL or external database clients is not technically blocked by a database trigger. Immutability is maintained through architectural convention and composite sequence constraints.
- **Table Definition:**
  ```python
  class EvaluationResult(Base):
      __tablename__ = "evaluation_results"

      id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
      run_id = Column(UUID(as_uuid=True), ForeignKey("experimental_runs.id", ondelete="RESTRICT"), nullable=False, index=True)
      evaluator_type = Column(String(32), nullable=False)
      evaluation_sequence = Column(Integer, nullable=False)
      rubric_version = Column(String(32), nullable=False, default="v1.0")
      model_name = Column(String(64), nullable=True)
      model_prompt_version = Column(String(32), nullable=True)
      evaluator_id = Column(String(128), nullable=True)
      evaluation_timestamp = Column(DateTime(timezone=True), default=utcnow, nullable=False)

      rubric_correctness = Column(Float, nullable=True)
      rubric_completeness = Column(Float, nullable=True)
      rubric_coherence = Column(Float, nullable=True)
      rubric_relevance = Column(Float, nullable=True)
      rubric_quality_score = Column(Float, nullable=True)

      constraint_success = Column(Boolean, nullable=True)
      constraint_score = Column(Float, nullable=True)
      constraint_details = Column(JSONB, nullable=True)

      pipeline_completion = Column(Boolean, nullable=False, default=True)
      task_success = Column(Boolean, nullable=True)
      task_success_reason = Column(String(128), nullable=True)
      telemetry_snapshot = Column(JSONB, nullable=True)

      status = Column(String(32), nullable=False, default="SUCCESS")
      error_message = Column(Text, nullable=True)
      created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

      run = relationship("ExperimentalRun", back_populates="evaluations")

      __table_args__ = (
          CheckConstraint("evaluator_type IN ('AUTOMATED', 'HUMAN', 'ADJUDICATED')", name="ck_eval_type"),
          CheckConstraint("status IN ('SUCCESS', 'INCOMPLETE', 'FAILED')", name="ck_eval_status"),
          CheckConstraint("evaluation_sequence >= 1", name="ck_eval_sequence_positive"),
          Index("ix_eval_results_run_type_seq", "run_id", "evaluator_type", "evaluation_sequence", unique=True),
          Index("ix_eval_results_run_type_status", "run_id", "evaluator_type", "status"),
      )
  ```

### 2.3 `TaskEvaluationAggregate` (`task_evaluation_aggregates`)
- **Purpose:** Incrementally updated cell aggregate entity ($N=60 \times 3 = 180$ cells).
- **Single-Batch Unique Key:** `UNIQUE (task_id, condition_id)`. In strict accordance with Decision 1, `batch_id` is excluded.
- **Foreign Keys:** `task_id` referencing `tasks.id` with `ondelete="CASCADE"`; `condition_id` referencing `experimental_conditions.id`.
- **5-State Accounting Counts:** Exactly stores `successful_evaluations_count`, `failed_evaluations_count`, `indeterminate_evaluations_count`, `unobserved_runs_count`, and `abandoned_runs_count`.
- **Summary Metrics:** TSR, Coverage, quality/latency/token means and standard deviations, and $J_{\text{eff}}$ (capped at 10.0).

### 2.4 Modifications to Existing Entities
1. **`ExperimentalRun`:**
   - Added column `batch_id = Column(UUID(as_uuid=True), ForeignKey("experiment_batches.id", ondelete="SET NULL"), nullable=True, index=True)`.
   - Added relationship `batch = relationship("ExperimentBatch", back_populates="runs")`.
   - Added relationship `evaluations = relationship("EvaluationResult", back_populates="run", passive_deletes=True)`.
2. **`PerformanceMeasurement`:**
   - Added column `rubric_relevance = Column(Float, nullable=True)` ($D_4$ relevance anchor).
3. **`Task`:**
   - Added relationship `aggregates = relationship("TaskEvaluationAggregate", back_populates="task", cascade="all, delete-orphan")`.
4. **`ExperimentalCondition`:**
   - Added relationship `aggregates = relationship("TaskEvaluationAggregate", back_populates="condition")`.

---

## 3. Relationships & Foreign Key Deletion Semantics

| Parent Entity | Child Entity | Foreign Key Column | On Delete Action | Formal Scientific Rationale |
| :--- | :--- | :--- | :--- | :--- |
| `experimental_runs` | `evaluation_results` | `run_id` | **`RESTRICT`** | Preserves empirical provenance; deleting an experimental run is blocked if evaluation results exist. |
| `experiment_batches` | `experimental_runs` | `batch_id` | **`SET NULL`** | Deleting a batch record disassociates runs without deleting primary execution records. |
| `tasks` | `task_evaluation_aggregates` | `task_id` | **`CASCADE`** | Deleting a benchmark task cascades to remove its summary aggregates. |
| `experimental_conditions` | `task_evaluation_aggregates` | `condition_id` | **`NO ACTION`** | Standard relational integrity; conditions cannot be dropped while aggregates reference them. |

---

## 4. Alembic Migration Sequence & Lineage

The Alembic revision graph was expanded from `bee8c24b9098` into a strict, linear, reversible DAG:

```
d7ab4a61601e (create initial 8 research tables)
      |
      v
bee8c24b9098 (add source_run_ids to historical_performance_records)
      |
      v
c1a8f3b20001 (add rubric_relevance to performance_measurements)
      |
      v
c2b8f3b20002 (create experiment_batches and add batch_id to experimental_runs)
      |
      v
c3c8f3b20003 (create evaluation_results)
      |
      v
c4d8f3b20004 (create task_evaluation_aggregates) [HEAD]
```

### Detailed Revision Specifications:

1. **`c1a8f3b20001` (`backend/alembic/versions/c1a8f3b20001_add_rubric_relevance_to_performance_.py`):**
   - Down revision: `bee8c24b9098`
   - DDL: `ALTER TABLE performance_measurements ADD COLUMN rubric_relevance FLOAT`
   - Guard: `SET lock_timeout = '5s';`
   - Downgrade: `op.drop_column('performance_measurements', 'rubric_relevance')`
2. **`c2b8f3b20002` (`backend/alembic/versions/c2b8f3b20002_create_experiment_batches_and_add_batch_id.py`):**
   - Down revision: `c1a8f3b20001`
   - DDL: `CREATE TABLE experiment_batches (...)`; `ALTER TABLE experimental_runs ADD COLUMN batch_id UUID REFERENCES experiment_batches(id) ON DELETE SET NULL`
   - Guard: `SET lock_timeout = '5s';`
   - Downgrade: Drops foreign key, drops `batch_id`, drops index, drops `experiment_batches` table.
3. **`c3c8f3b20003` (`backend/alembic/versions/c3c8f3b20003_create_evaluation_results.py`):**
   - Down revision: `c2b8f3b20002`
   - DDL: `CREATE TABLE evaluation_results (...)` with `ON DELETE RESTRICT` on `run_id`, unique index on `(run_id, evaluator_type, evaluation_sequence)`.
   - Guard: `SET lock_timeout = '5s';`
   - Downgrade: Drops indices and drops `evaluation_results` table.
4. **`c4d8f3b20004` (`backend/alembic/versions/c4d8f3b20004_create_task_evaluation_aggregates.py`):**
   - Down revision: `c3c8f3b20003`
   - DDL: `CREATE TABLE task_evaluation_aggregates (...)` with `ON DELETE CASCADE` on `task_id`, unique index on `(task_id, condition_id)`.
   - Guard: `SET lock_timeout = '5s';`
   - Downgrade: Drops indices and drops `task_evaluation_aggregates` table.

---

## 5. Upgrade & Downgrade Reversibility Verification

Migrations were tested against the dedicated test database (`aether_test_db:5433`):

1. **Initial State:** `aether_test_db` stamped with baseline revision `bee8c24b9098`.
2. **Upgrade Test:** `alembic upgrade head` executed cleanly:
   - Upgraded `bee8c24b9098` $\to$ `c1a8f3b20001` (add rubric_relevance).
   - Upgraded `c1a8f3b20001` $\to$ `c2b8f3b20002` (create experiment_batches + add batch_id).
   - Upgraded `c2b8f3b20002` $\to$ `c3c8f3b20003` (create evaluation_results).
   - Upgraded `c3c8f3b20003` $\to$ `c4d8f3b20004` (create task_evaluation_aggregates).
   - Result: Successful.
3. **Downgrade Test:** `alembic downgrade bee8c24b9098` executed cleanly:
   - Downgraded `c4d8f3b20004` $\to$ `c3c8f3b20003`.
   - Downgraded `c3c8f3b20003` $\to$ `c2b8f3b20002`.
   - Downgraded `c2b8f3b20002` $\to$ `c1a8f3b20001`.
   - Downgraded `c1a8f3b20001` $\to$ `bee8c24b9098`.
   - Result: Successful and 100% reversible.
4. **Re-Upgrade Test:** `alembic upgrade head` executed cleanly to restore head at `c4d8f3b20004`.
5. **Development Database Isolation:** `aether_db` was **never** migrated or touched; its Alembic version remains untouched at `bee8c24b9098`.

### 5.1 Destructive Downgrade Safety Warning
- **Evidence Loss Risk:** Downgrading Migration 3 (`c3c8f3b20003`) executes `DROP TABLE evaluation_results;`. This table contains primary empirical evaluation observations.
- **Operational Rule:** Reversible migration downgrade testing is strictly authorized and verified only against the isolated test database `aether_test_db`. Destructive downgrades must **never** be executed against development or production databases after empirical data collection has begun without explicit project-owner authorization and a verified, independent offline backup. No downgrade commands were executed against `aether_db`.

### 5.2 Development Database (`aether_db`) Compatibility & Status
- **Current Alembic Revision:** `aether_db` remains strictly at baseline revision `bee8c24b9098`.
- **Runtime Schema Mismatch:** The SQLAlchemy models in `backend/models.py` expect columns introduced by migrations `c1a8f3b20001` (`rubric_relevance` on `performance_measurements`) and `c2b8f3b20002` (`batch_id` on `experimental_runs`).
- **Operational Restriction:** Any query involving `ExperimentalRun` or `PerformanceMeasurement` executed against the unmigrated `aether_db` will fail with PostgreSQL `UndefinedColumn` errors (`column experimental_runs.batch_id does not exist` and `column performance_measurements.rubric_relevance does not exist`). Consequently, the live development application must **not** be started against `aether_db` while it requires those new model fields.
- **Migration Authorization:** Migration of `aether_db` requires a separate, explicit project-owner authorization. No development database migration is authorized by this documentation task, and `alembic upgrade head` must **not** be executed against `aether_db` without such authorization.

---

## 6. Test Suite Coverage & Verification Results

A dedicated suite of 9 unit and integration tests was implemented in `backend/tests/test_persistence_models.py`.

```powershell
.venv\Scripts\pytest.exe backend\tests -v
```

### Full Test Suite Results:
- **`backend/tests/test_persistence_models.py`:**
  - `test_models_import_and_metadata`: **PASSED** (all 11 models registered).
  - `test_experiment_batch_lifecycle_and_constraints`: **PASSED** (valid transitions succeed, invalid status rejected).
  - `test_experimental_run_batch_id_and_set_null`: **PASSED** (batch deletion sets `run.batch_id = NULL`).
  - `test_evaluation_result_append_only_and_sequence_uniqueness`: **PASSED** (duplicate sequence per evaluator type rejected).
  - `test_evaluation_result_constraints_and_validation`: **PASSED** (bad type, bad status, non-positive sequence rejected).
  - `test_evaluation_result_on_delete_restrict`: **PASSED** (`ON DELETE RESTRICT` blocks parent run deletion).
  - `test_task_evaluation_aggregate_uniqueness_and_cascade`: **PASSED** (unique `(task_id, condition_id)` enforced; task deletion cascades).
  - `test_performance_measurement_rubric_relevance`: **PASSED** (`rubric_relevance` persists and retrieves accurately).
  - `test_alembic_migration_chain_integrity`: **PASSED** (6 revisions, linear chain, `SET lock_timeout = '5s'` verified).
- **Existing Regressions:**
  - `backend/tests/test_database_isolation.py`: 18/18 **PASSED**
  - `backend/tests/test_evaluation_unit.py`: 36/36 **PASSED**
  - `backend/tests/test_baseline_pipeline.py`: 11/11 **PASSED**
  - `backend/tests/test_foundation.py`: 7/7 **PASSED**
- **Total:** **81 passed in 0.97s (100% passing)**.

---

## 7. Empirical Database Integrity Verification

Row counts in both databases were verified using application configuration (`backend.config.get_settings()`):
- **Development Database (`aether_db:5433`):**
  - `tasks`: 5
  - `experimental_runs`: 5
  - `experimental_conditions`: 3
  - `alembic_version`: `bee8c24b9098`
  - *Status:* Exactly unchanged; zero test writes; zero migrations applied.
- **Test Database (`aether_test_db:5433`):**
  - `tasks`: 0
  - `experimental_runs`: 0
  - `experimental_conditions`: 0
  - `alembic_version`: `c4d8f3b20004`
  - *Status:* Clean; savepoint rollback preserved zero residual rows across test runs.

---

## 8. Known Limitations & Strictly Deferred Work

In strict accordance with Task 5.4.2.2 boundaries:
1. **Batch Finalizer Service:** Deferred to Task 5.4.3 (`backend/evaluation/finalizer.py`).
2. **Evaluation Aggregation Service:** Deferred to Task 5.4.3 (`backend/evaluation/aggregator.py`).
3. **Historical Performance Update Worker:** Deferred to Task 5.4.4 (`backend/evaluation/historical_worker.py`).
4. **API Endpoints:** Evaluation REST endpoints (`/api/evaluation/*`) deferred to Task 5.4.5.
5. **Scheduled Manifest:** `metadata/scheduled_manifest_v1.0.json` remains **ABSENT**; its generation and cryptographic freezing constitute a formal prerequisite prior to Task 5.4.3 following authentic 60-task catalog seeding.
6. **Frozen Specifications:** Documents 12 through 18 remain 100% untouched.

---

## 9. Independent Audit Verdict & Operational Readiness Conditions

The independent technical audit (Document 23) reviewed the implementation and rendered a verdict of:

# **PASS WITH CONDITIONS**

The binding conditions are formally closed and recorded as mandatory operational requirements:
1. **Development Database Migration Authorization:** `aether_db` migration (`alembic upgrade head`) requires a separate, explicit project-owner authorization. Queries on `ExperimentalRun` and `PerformanceMeasurement` fail against the unmigrated `aether_db` schema, so the development application must not be started against `aether_db` until authorized and migrated. No migration of `aether_db` was performed or authorized during this task.
2. **Acknowledgment of Application-Enforced Append-Only Semantics:** Immutability of `evaluation_results` is guaranteed by application-level architecture (insert-only execution paths, monotonic sequence increments, absence of update/delete APIs) and relational composite sequence uniqueness (`run_id, evaluator_type, evaluation_sequence`), not by an active database-level `BEFORE UPDATE OR DELETE` trigger. Direct SQL mutation via external database superuser clients is not blocked by database triggers.
3. **Downgrade Safety Restriction:** Downgrading migration 3 drops the `evaluation_results` table, causing permanent loss of empirical evaluation evidence. Reversible downgrade testing is permitted only on isolated test databases (`aether_test_db`). Destructive downgrade operations must be strictly prohibited after benchmark data collection begins, unless backed by an explicit project-owner authorization and a verified backup.
4. **Scheduled Manifest Prerequisite:** `metadata/scheduled_manifest_v1.0.json` remains strictly absent until the authentic 60-task benchmark catalog is finalized and seeded in the database.


