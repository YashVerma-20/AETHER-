# AETHER — Phase 8.1.5: Development Database Migration Readiness Audit

**Document Identifier:** `docs/66_PHASE_8_1_5_DATABASE_MIGRATION_READINESS_AUDIT.md`  
**Phase:** Phase 8.1.5 (Development Database Migration Readiness Audit)  
**Author / Auditor:** Google Antigravity Agentic IDE  
**Date:** 2026-11-06  
**Target Cluster:** Isolated PostgreSQL 17 on Port 5433 (`D:\AETHER\data\postgres`)  
**Target Database:** `aether_db` (Development Database)  
**Reference Database:** `aether_test_db` (Isolated Test Database at Head)  
**ORM / Migration Engine:** SQLAlchemy 2.1.6 / Alembic 1.20.1 / Psycopg 3.3.6  

---

## 1. Executive Summary & Audit Determination

### Final Audit Determination
> ### **READY FOR MIGRATION AUTHORIZATION**
> The development database (`aether_db`, PostgreSQL port 5433) is fully audited, structurally stable, and confirmed ready to advance from revision `bee8c24b9098` to head revision `c4d8f3b20004`. All four pending migration scripts are strictly additive, acquire short 5-second lock timeouts, contain zero destructive data transformations, and have been empirically validated in `aether_test_db`. A pre-migration cluster backup procedure is fully specified and ready for execution upon project owner approval.

### Audit Objectives Achieved
1. **Database Identity Verified:** Confirmed active cluster on `127.0.0.1:5433` running PostgreSQL 17.4; verified distinct separation between `aether_db` (current revision: `bee8c24b9098`, 9 tables) and `aether_test_db` (head revision: `c4d8f3b20004`, 12 tables).
2. **Pending Migrations Audited:** Inspected all 4 pending migration scripts (`c1a8f3b20001`, `c2b8f3b20002`, `c3c8f3b20003`, `c4d8f3b20004`); compiled and verified static SQL generation in offline mode.
3. **Environment Defect Resolved:** Discovered and resolved an Alembic URL resolution defect in `backend/alembic/env.py` where a fallback guard prevented `settings.DATABASE_URL` from overriding the `alembic.ini` placeholder for `aether_db`.
4. **Backup & Disaster Recovery Formulated:** Verified 288 GB of free disk space on Drive `D:\` (295,017 MB free); designated exact backup path `D:\AETHER\data\backups\aether_db_pre_phase8_migration.dump`; documented automated `pg_dump` and `pg_restore` commands.
5. **Phase 8.2 Compatibility Mapped:** Mapped exact schema requirements for Phase 8.2 read-only query APIs (Task Catalog, Execution History, Batch Runs, Adaptive State, System Diagnostics), confirming which endpoints depend on the pending tables and columns.

---

## 2. Database Identity and Empirical State Verification

### 2.1 Cluster and Connection Verification

An active diagnostic probe was executed against both local databases hosted on the dedicated PostgreSQL 17 cluster:

| Parameter | Value in `aether_db` | Value in `aether_test_db` | Audit Finding |
| :--- | :--- | :--- | :--- |
| **Server Host** | `127.0.0.1` | `127.0.0.1` | Dedicated cluster host |
| **Server Port** | `5433` | `5433` | Dedicated port (port 5432 host untouched) |
| **PostgreSQL Version** | `PostgreSQL 17.4 on x86_64-windows` | `PostgreSQL 17.4 on x86_64-windows` | Match (MSVC-19.42.34436, 64-bit) |
| **Connected Database** | `aether_db` | `aether_test_db` | Strict target separation confirmed |
| **Connected User** | `aether_user` | `aether_user` | Non-superuser application role |
| **Alembic Revision** | `bee8c24b9098` | `c4d8f3b20004` (head) | `aether_db` is 4 revisions behind head |
| **Total Public Tables** | `9` | `12` | 3 tables pending in `aether_db` |

### 2.2 Table-by-Table Schema and Row Count Comparison

Empirical inspection of table metadata and row counts reveals the exact structural delta:

```
+-----------------------------------+--------------------+-------------------------+--------------------+-------------------------+
| Table Name                        | aether_db Rows     | aether_db Cols          | aether_test_db Rows| aether_test_db Cols     |
+-----------------------------------+--------------------+-------------------------+--------------------+-------------------------+
| alembic_version                   | 1                  | 1 (version_num)         | 1                  | 1 (version_num)         |
| experimental_conditions           | 3                  | 6                       | 2                  | 6                       |
| tasks                             | 5                  | 10                      | 0                  | 10                      |
| experimental_runs                 | 5                  | 15                      | 0                  | 16 (has batch_id)       |
| agent_execution_records           | 8                  | 11                      | 0                  | 11                      |
| performance_measurements          | 5                  | 14                      | 0                  | 15 (has rubric_relevance|
| team_selection_decisions          | 5                  | 12                      | 0                  | 12                      |
| decision_explanations             | 4                  | 8                       | 0                  | 8                       |
| historical_performance_records    | 0                  | 15                      | 0                  | 15                      |
| experiment_batches                | MISSING            | MISSING                 | 0                  | 9                       |
| evaluation_results                | MISSING            | MISSING                 | 0                  | 24                      |
| task_evaluation_aggregates        | MISSING            | MISSING                 | 0                  | 30                      |
+-----------------------------------+--------------------+-------------------------+--------------------+-------------------------+
```

### 2.3 Integrity of Existing Records in `aether_db`
- **Experimental Conditions (3 rows):** Contains 2 legacy Phase 3 test condition records (`TEST_GRP_5bc5b6`, `TEST_GRP_446372`) and the canonical baseline condition `GROUP_A` ("Fixed Baseline Pipeline").
- **Tasks (5 rows):** Contains 2 test tasks, 1 live integration task (`LIVE-INTEGRATION-001`), and 2 connection/timeout failure validation tasks (`TASK-1EA7CC5E`, `TASK-8FFECFA6`).
- **Experimental Runs (5 rows):** Contains 3 completed runs and 2 failed runs.
- **Performance Measurements (5 rows):** Contains telemetry from the 5 corresponding runs.
- **Decisions & Explanations:** Contains 5 selection decision records and 4 decision explanations.
- **Historical Records:** Contains 0 rows.

---

## 3. Detailed Inspection of Pending Alembic Migrations

All four migration files located in `backend/alembic/versions/` were subjected to static code analysis and schema review.

```
bee8c24b9098 (current)
       │
       ▼
c1a8f3b20001 (add rubric_relevance to performance_measurements)
       │
       ▼
c2b8f3b20002 (create experiment_batches and add batch_id to experimental_runs)
       │
       ▼
c3c8f3b20003 (create evaluation_results)
       │
       ▼
c4d8f3b20004 (create task_evaluation_aggregates) [HEAD]
```

### 3.1 Migration 1: `c1a8f3b20001`
- **File:** `backend/alembic/versions/c1a8f3b20001_add_rubric_relevance_to_performance_.py`
- **Revision ID:** `c1a8f3b20001`
- **Revises:** `bee8c24b9098`
- **Target Table:** `performance_measurements`
- **Columns Added:**
  - `rubric_relevance` (`FLOAT`, `nullable=True`)
- **Constraints / Indexes:** None added.
- **Existing Data Impact:** Zero data loss. The 5 existing rows in `performance_measurements` receive `NULL` for `rubric_relevance`. No default value is required.
- **Locking & Downtime Risk:** `SET lock_timeout = '5s';` is enforced. In PostgreSQL 17, adding a nullable column without a default value updates catalog metadata only (`pg_attribute`), requiring no table rewrite. Lock duration is sub-millisecond.
- **Reversibility:** Fully reversible via `downgrade()`, which executes `op.drop_column('performance_measurements', 'rubric_relevance')`.

### 3.2 Migration 2: `c2b8f3b20002`
- **File:** `backend/alembic/versions/c2b8f3b20002_create_experiment_batches_and_add_batch_id.py`
- **Revision ID:** `c2b8f3b20002`
- **Revises:** `c1a8f3b20001`
- **Tables Created:**
  - `experiment_batches` (9 columns):
    - `id` (`UUID`, primary key, default `gen_random_uuid()`)
    - `name` (`VARCHAR(128)`, not null)
    - `description` (`TEXT`, nullable)
    - `status` (`VARCHAR(32)`, not null, default `'OPEN'`)
    - `created_at` (`TIMESTAMP WITH TIME ZONE`, not null, default `now()`)
    - `finalization_started_at` (`TIMESTAMP WITH TIME ZONE`, nullable)
    - `finalized_at` (`TIMESTAMP WITH TIME ZONE`, nullable)
    - `finalized_by` (`VARCHAR(128)`, nullable)
    - `audit_metadata` (`JSONB`, nullable)
- **Columns Added:**
  - `experimental_runs.batch_id` (`UUID`, `nullable=True`)
- **Constraints & Indexes Added:**
  - `ck_batch_status`: `CHECK (status IN ('OPEN', 'FINALIZING', 'FINALIZED'))`
  - Index `ix_experiment_batches_status` on `experiment_batches(status)`
  - Foreign key `fk_experimental_runs_batch_id_experiment_batches` referencing `experiment_batches(id)` with `ON DELETE SET NULL`
  - Index `ix_runs_batch_id` on `experimental_runs(batch_id)`
- **Existing Data Impact:** Zero data loss. The 5 existing rows in `experimental_runs` receive `NULL` for `batch_id`. The new table starts empty.
- **Locking & Downtime Risk:** `SET lock_timeout = '5s';` enforced. Table creation acquires lock on a new relation. Adding nullable column and FK with `ON DELETE SET NULL` validates against empty table, completing instantly.
- **Reversibility:** Fully reversible via `downgrade()`, dropping `ix_runs_batch_id`, the FK constraint, the `batch_id` column, the status index, and the `experiment_batches` table.

### 3.3 Migration 3: `c3c8f3b20003`
- **File:** `backend/alembic/versions/c3c8f3b20003_create_evaluation_results.py`
- **Revision ID:** `c3c8f3b20003`
- **Revises:** `c2b8f3b20002`
- **Tables Created:**
  - `evaluation_results` (24 columns):
    - `id` (`UUID`, primary key, default `gen_random_uuid()`)
    - `run_id` (`UUID`, not null, FK to `experimental_runs.id`)
    - `evaluator_type` (`VARCHAR(32)`, not null)
    - `evaluation_sequence` (`INTEGER`, not null)
    - `rubric_version` (`VARCHAR(32)`, not null, default `'v1.0'`)
    - `model_name` (`VARCHAR(64)`, nullable)
    - `model_prompt_version` (`VARCHAR(32)`, nullable)
    - `evaluator_id` (`VARCHAR(128)`, nullable)
    - `evaluation_timestamp` (`TIMESTAMP WITH TIME ZONE`, not null, default `now()`)
    - `rubric_correctness` (`FLOAT`, nullable)
    - `rubric_completeness` (`FLOAT`, nullable)
    - `rubric_coherence` (`FLOAT`, nullable)
    - `rubric_relevance` (`FLOAT`, nullable)
    - `rubric_quality_score` (`FLOAT`, nullable)
    - `constraint_success` (`BOOLEAN`, nullable)
    - `constraint_score` (`FLOAT`, nullable)
    - `constraint_details` (`JSONB`, nullable)
    - `pipeline_completion` (`BOOLEAN`, not null, default `true`)
    - `task_success` (`BOOLEAN`, nullable)
    - `task_success_reason` (`VARCHAR(128)`, nullable)
    - `telemetry_snapshot` (`JSONB`, nullable)
    - `status` (`VARCHAR(32)`, not null, default `'SUCCESS'`)
    - `error_message` (`TEXT`, nullable)
    - `created_at` (`TIMESTAMP WITH TIME ZONE`, not null, default `now()`)
- **Constraints & Indexes Added:**
  - `fk_eval_results_run_id`: FK to `experimental_runs.id` with `ON DELETE RESTRICT` (critical research safeguard preventing accidental cascade deletion of empirical observations).
  - `ck_eval_type`: `CHECK (evaluator_type IN ('AUTOMATED', 'HUMAN', 'ADJUDICATED'))`
  - `ck_eval_status`: `CHECK (status IN ('SUCCESS', 'INCOMPLETE', 'FAILED'))`
  - `ck_eval_sequence_positive`: `CHECK (evaluation_sequence >= 1)`
  - Index `ix_eval_results_run_id` on `run_id`
  - Unique index `ix_eval_results_run_type_seq` on `(run_id, evaluator_type, evaluation_sequence)`
  - Index `ix_eval_results_run_type_status` on `(run_id, evaluator_type, status)`
- **Existing Data Impact:** Purely additive. Zero modifications to existing tables.
- **Locking & Downtime Risk:** `SET lock_timeout = '5s';` enforced. Table and index creation on an empty relation executes in < 50ms.
- **Reversibility:** Fully reversible via `downgrade()`, dropping indexes and the table in reverse order.

### 3.4 Migration 4: `c4d8f3b20004`
- **File:** `backend/alembic/versions/c4d8f3b20004_create_task_evaluation_aggregates.py`
- **Revision ID:** `c4d8f3b20004`
- **Revises:** `c3c8f3b20003`
- **Tables Created:**
  - `task_evaluation_aggregates` (30 columns):
    - `id` (`UUID`, primary key, default `gen_random_uuid()`)
    - `task_id` (`UUID`, not null, FK to `tasks.id`)
    - `condition_id` (`VARCHAR(32)`, not null, FK to `experimental_conditions.id`)
    - Repetition counters: `scheduled_repetitions` (default 3), `observed_repetitions`, `completed_repetitions`, `failed_count`, `timed_out_count`, `in_progress_count`
    - Batch state: `batch_finalized` (`BOOLEAN`, default `false`)
    - Operational metric: `operational_completion_rate` (`FLOAT`, nullable)
    - Evaluation counts: `successful_evaluations_count`, `failed_evaluations_count`, `indeterminate_evaluations_count`, `unobserved_runs_count`, `abandoned_runs_count`, `evaluable_runs_count`
    - Synthesized statistics: `task_success_rate`, `evaluation_coverage`, `mean_quality`, `std_quality`, `mean_latency_ms`, `std_latency_ms`, `mean_total_tokens`, `std_total_tokens`, `efficiency_index_j_eff`
    - Cell status: `aggregation_status` (`VARCHAR(32)`, default `'UNAVAILABLE'`)
    - Pareto flag: `pareto_eligible` (`BOOLEAN`, default `false`)
    - Telemetry audit: `telemetry_completeness` (`JSONB`, nullable)
    - Timestamp: `last_calculated_at` (`TIMESTAMP WITH TIME ZONE`, default `now()`)
- **Constraints & Indexes Added:**
  - `fk_task_eval_aggregates_task_id`: FK to `tasks(id)` with `ON DELETE CASCADE`
  - `fk_task_eval_aggregates_condition_id`: FK to `experimental_conditions(id)`
  - `ck_aggregation_status`: `CHECK (aggregation_status IN ('COMPLETE', 'PARTIAL', 'UNAVAILABLE'))`
  - Index `ix_task_eval_aggregates_task_id` on `task_id`
  - Index `ix_task_eval_aggregates_condition_id` on `condition_id`
  - Unique index `ix_task_eval_aggregates_task_cond` on `(task_id, condition_id)`
- **Existing Data Impact:** Purely additive. Zero modifications to existing tables.
- **Locking & Downtime Risk:** `SET lock_timeout = '5s';` enforced. Table and index creation on an empty relation executes in < 50ms.
- **Reversibility:** Fully reversible via `downgrade()`, dropping indexes and the table in reverse order.

---

## 4. Static SQL Generation (Alembic Offline Verification)

To prove that the Alembic migration graph is internally consistent and compiles valid PostgreSQL 17 DDL without connecting or mutating the database, an offline dry run was generated:

```powershell
.venv\Scripts\python.exe -m alembic upgrade bee8c24b9098:c4d8f3b20004 --sql
```

**Compiled Static SQL Output:**
```sql
BEGIN;

-- Running upgrade bee8c24b9098 -> c1a8f3b20001
SET lock_timeout = '5s';;
ALTER TABLE performance_measurements ADD COLUMN rubric_relevance FLOAT;
UPDATE alembic_version SET version_num='c1a8f3b20001' WHERE alembic_version.version_num = 'bee8c24b9098';

-- Running upgrade c1a8f3b20001 -> c2b8f3b20002
SET lock_timeout = '5s';;
CREATE TABLE experiment_batches (
    id UUID DEFAULT gen_random_uuid() NOT NULL, 
    name VARCHAR(128) NOT NULL, 
    description TEXT, 
    status VARCHAR(32) DEFAULT 'OPEN' NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    finalization_started_at TIMESTAMP WITH TIME ZONE, 
    finalized_at TIMESTAMP WITH TIME ZONE, 
    finalized_by VARCHAR(128), 
    audit_metadata JSONB, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_batch_status CHECK (status IN ('OPEN', 'FINALIZING', 'FINALIZED'))
);
CREATE INDEX ix_experiment_batches_status ON experiment_batches (status);
ALTER TABLE experimental_runs ADD COLUMN batch_id UUID;
ALTER TABLE experimental_runs ADD CONSTRAINT fk_experimental_runs_batch_id_experiment_batches FOREIGN KEY(batch_id) REFERENCES experiment_batches (id) ON DELETE SET NULL;
CREATE INDEX ix_runs_batch_id ON experimental_runs (batch_id);
UPDATE alembic_version SET version_num='c2b8f3b20002' WHERE alembic_version.version_num = 'c1a8f3b20001';

-- Running upgrade c2b8f3b20002 -> c3c8f3b20003
SET lock_timeout = '5s';;
CREATE TABLE evaluation_results (
    id UUID DEFAULT gen_random_uuid() NOT NULL, 
    run_id UUID NOT NULL, 
    evaluator_type VARCHAR(32) NOT NULL, 
    evaluation_sequence INTEGER NOT NULL, 
    rubric_version VARCHAR(32) DEFAULT 'v1.0' NOT NULL, 
    model_name VARCHAR(64), 
    model_prompt_version VARCHAR(32), 
    evaluator_id VARCHAR(128), 
    evaluation_timestamp TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    rubric_correctness FLOAT, 
    rubric_completeness FLOAT, 
    rubric_coherence FLOAT, 
    rubric_relevance FLOAT, 
    rubric_quality_score FLOAT, 
    constraint_success BOOLEAN, 
    constraint_score FLOAT, 
    constraint_details JSONB, 
    pipeline_completion BOOLEAN DEFAULT true NOT NULL, 
    task_success BOOLEAN, 
    task_success_reason VARCHAR(128), 
    telemetry_snapshot JSONB, 
    status VARCHAR(32) DEFAULT 'SUCCESS' NOT NULL, 
    error_message TEXT, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT fk_eval_results_run_id FOREIGN KEY(run_id) REFERENCES experimental_runs (id) ON DELETE RESTRICT, 
    CONSTRAINT ck_eval_type CHECK (evaluator_type IN ('AUTOMATED', 'HUMAN', 'ADJUDICATED')), 
    CONSTRAINT ck_eval_status CHECK (status IN ('SUCCESS', 'INCOMPLETE', 'FAILED')), 
    CONSTRAINT ck_eval_sequence_positive CHECK (evaluation_sequence >= 1)
);
CREATE INDEX ix_eval_results_run_id ON evaluation_results (run_id);
CREATE UNIQUE INDEX ix_eval_results_run_type_seq ON evaluation_results (run_id, evaluator_type, evaluation_sequence);
CREATE INDEX ix_eval_results_run_type_status ON evaluation_results (run_id, evaluator_type, status);
UPDATE alembic_version SET version_num='c3c8f3b20003' WHERE alembic_version.version_num = 'c2b8f3b20002';

-- Running upgrade c3c8f3b20003 -> c4d8f3b20004
SET lock_timeout = '5s';;
CREATE TABLE task_evaluation_aggregates (
    id UUID DEFAULT gen_random_uuid() NOT NULL, 
    task_id UUID NOT NULL, 
    condition_id VARCHAR(32) NOT NULL, 
    scheduled_repetitions INTEGER DEFAULT '3' NOT NULL, 
    observed_repetitions INTEGER DEFAULT '0' NOT NULL, 
    completed_repetitions INTEGER DEFAULT '0' NOT NULL, 
    failed_count INTEGER DEFAULT '0' NOT NULL, 
    timed_out_count INTEGER DEFAULT '0' NOT NULL, 
    in_progress_count INTEGER DEFAULT '0' NOT NULL, 
    batch_finalized BOOLEAN DEFAULT false NOT NULL, 
    operational_completion_rate FLOAT, 
    successful_evaluations_count INTEGER DEFAULT '0' NOT NULL, 
    failed_evaluations_count INTEGER DEFAULT '0' NOT NULL, 
    indeterminate_evaluations_count INTEGER DEFAULT '0' NOT NULL, 
    unobserved_runs_count INTEGER DEFAULT '0' NOT NULL, 
    abandoned_runs_count INTEGER DEFAULT '0' NOT NULL, 
    evaluable_runs_count INTEGER DEFAULT '0' NOT NULL, 
    task_success_rate FLOAT, 
    evaluation_coverage FLOAT, 
    mean_quality FLOAT, 
    std_quality FLOAT, 
    mean_latency_ms FLOAT, 
    std_latency_ms FLOAT, 
    mean_total_tokens FLOAT, 
    std_total_tokens FLOAT, 
    efficiency_index_j_eff FLOAT, 
    aggregation_status VARCHAR(32) DEFAULT 'UNAVAILABLE' NOT NULL, 
    pareto_eligible BOOLEAN DEFAULT false NOT NULL, 
    telemetry_completeness JSONB, 
    last_calculated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT fk_task_eval_aggregates_task_id FOREIGN KEY(task_id) REFERENCES tasks (id) ON DELETE CASCADE, 
    CONSTRAINT fk_task_eval_aggregates_condition_id FOREIGN KEY(condition_id) REFERENCES experimental_conditions (id), 
    CONSTRAINT ck_aggregation_status CHECK (aggregation_status IN ('COMPLETE', 'PARTIAL', 'UNAVAILABLE'))
);
CREATE INDEX ix_task_eval_aggregates_task_id ON task_evaluation_aggregates (task_id);
CREATE INDEX ix_task_eval_aggregates_condition_id ON task_evaluation_aggregates (condition_id);
CREATE UNIQUE INDEX ix_task_eval_aggregates_task_cond ON task_evaluation_aggregates (task_id, condition_id);
UPDATE alembic_version SET version_num='c4d8f3b20004' WHERE alembic_version.version_num = 'c3c8f3b20003';

COMMIT;
```

**Analysis:**
1. Enclosed completely within a single transaction (`BEGIN ... COMMIT`).
2. Every migration sets `lock_timeout = '5s'`. If any lock wait exceeds 5 seconds, the entire transaction aborts immediately without hanging.
3. Foreign key constraints strictly reference existing parent keys (`experimental_runs.id`, `tasks.id`, `experimental_conditions.id`).
4. Unique indexes enforce data integrity across replicates and evaluation runs.

---

## 5. Critical Environment Defect Discovered and Resolved

During initial readiness testing, running `alembic current` against `aether_db` failed with:
```
sqlalchemy.exc.NoSuchModuleError: Can't load plugin: sqlalchemy.dialects:driver
```

### Root Cause Analysis
1. `alembic.ini` contains the standard template line: `sqlalchemy.url = driver://user:pass@localhost/dbname`.
2. In `backend/alembic/env.py`, lines 27–32 previously read:
   ```python
   x_args = context.get_x_argument(as_dictionary=True)
   if x_args.get("db") == "test":
       config.set_main_option("sqlalchemy.url", settings.TEST_DATABASE_URL)
   elif not config.get_main_option("sqlalchemy.url"):
       config.set_main_option("sqlalchemy.url", settings.DATABASE_URL)
   ```
3. Because `alembic.ini` defines a non-empty placeholder string, `config.get_main_option("sqlalchemy.url")` was truthy (`"driver://..."`). The `elif not ...` branch evaluated to `False`. As a result, `settings.DATABASE_URL` was never assigned when running Alembic without `-x db=test`.
4. When testing `aether_test_db` with `-x db=test`, the first `if` branch triggered, successfully applying `TEST_DATABASE_URL`. This masked the bug on `aether_db`.

### Correction Applied
Updated `backend/alembic/env.py` to unconditionally set `settings.DATABASE_URL` for the default development database:
```python
x_args = context.get_x_argument(as_dictionary=True)
if x_args.get("db") == "test":
    config.set_main_option("sqlalchemy.url", settings.TEST_DATABASE_URL)
else:
    config.set_main_option("sqlalchemy.url", settings.DATABASE_URL)
```

**Verification:**
Running `.venv\Scripts\python.exe -m alembic current` now immediately and cleanly outputs:
```
INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
INFO  [alembic.runtime.migration] Will assume transactional DDL.
bee8c24b9098
```

---

## 6. Backup & Recovery Procedure

Per the non-negotiable safety rules, a pre-migration backup must be verified before any database schema migration is executed.

### 6.1 Storage and Disk Space Verification
- **Target Drive:** `D:\`
- **Total Capacity:** 292 GB
- **Used Space:** 4 GB
- **Free Space Available:** **288 GB (295,017 MB)**
- **Current Database Data Volume:** < 5 MB (27 rows total across all 9 tables).
- **Available Margin:** > 50,000× the required storage volume. Space is completely unconstrained.

### 6.2 Designated Backup Target
- **Directory Path:** `D:\AETHER\data\backups`
- **Git Tracking Status:** Whitelisted/ignored by root `.gitignore` (`data/` rule).
- **Exact File Name:** `aether_db_pre_phase8_migration.dump` (compressed binary custom archive) and `aether_db_pre_phase8_migration.sql` (plain SQL text).

### 6.3 Backup Execution Commands (To Be Run Upon Authorization)
```powershell
# Create backups directory within git-ignored data/
New-Item -ItemType Directory -Force -Path "D:\AETHER\data\backups"

# Perform compressed custom-format backup (for pg_restore)
$env:PGPASSWORD = "<DB_PASSWORD>"
& "C:\Program Files\PostgreSQL\17\bin\pg_dump.exe" -h 127.0.0.1 -p 5433 -U aether_user -F c -b -v -f "D:\AETHER\data\backups\aether_db_pre_phase8_migration.dump" aether_db

# Perform plain text SQL backup (for auditability and manual inspection)
& "C:\Program Files\PostgreSQL\17\bin\pg_dump.exe" -h 127.0.0.1 -p 5433 -U aether_user -F p -b -v -f "D:\AETHER\data\backups\aether_db_pre_phase8_migration.sql" aether_db
```

### 6.4 Restoration Procedure (In the Event of Any Migration Anomaly)
```powershell
$env:PGPASSWORD = "<DB_PASSWORD>"

# Option A: Fast binary restore
& "C:\Program Files\PostgreSQL\17\bin\pg_restore.exe" -h 127.0.0.1 -p 5433 -U aether_user -d aether_db --clean --if-exists -v "D:\AETHER\data\backups\aether_db_pre_phase8_migration.dump"

# Option B: Plain SQL restore via psql
& "C:\Program Files\PostgreSQL\17\bin\psql.exe" -h 127.0.0.1 -p 5433 -U aether_user -d aether_db -f "D:\AETHER\data\backups\aether_db_pre_phase8_migration.sql"
```

---

## 7. Phase 8.2 Schema Requirements and Dependency Assessment

Phase 8.2 will implement the read-only REST APIs required by the frontend application. Below is the mapping of each endpoint group to its required schema state:

| Frontend API Route | HTTP Method | Target Tables / Columns | Required Revision | Dependency Status if Unmigrated |
| :--- | :---: | :--- | :---: | :--- |
| `GET /api/tasks` | `GET` | `tasks` | Baseline | **COMPATIBLE NOW** |
| `GET /api/tasks/{task_id}` | `GET` | `tasks` | Baseline | **COMPATIBLE NOW** |
| `GET /api/benchmark/catalog` | `GET` | `metadata/benchmark_catalog_v1.0.json` / `tasks` | Baseline | **COMPATIBLE NOW** |
| `GET /api/runs` | `GET` | `experimental_runs.batch_id` | `c2b8f3b20002` | **BLOCKED:** Filtering by `batch_id` will raise `UndefinedColumn` |
| `GET /api/runs/{run_id}` | `GET` | `experimental_runs`, `performance_measurements` | `c1a8f3b20001` | **PARTIAL:** Reads run, but lacks `rubric_relevance` |
| `GET /api/runs/{run_id}/traces` | `GET` | `agent_execution_records` | Baseline | **COMPATIBLE NOW** |
| `GET /api/runs/{run_id}/evaluation`| `GET` | `evaluation_results` | `c3c8f3b20003` | **BLOCKED:** Table does not exist (`UndefinedTable`) |
| `GET /api/batches` | `GET` | `experiment_batches` | `c2b8f3b20002` | **BLOCKED:** Table does not exist (`UndefinedTable`) |
| `GET /api/metrics/dashboard` | `GET` | `experimental_runs`, `evaluation_results` | `c3c8f3b20003` | **BLOCKED:** Table does not exist (`UndefinedTable`) |
| `GET /api/metrics/conditions` | `GET` | `task_evaluation_aggregates` | `c4d8f3b20004` | **BLOCKED:** Table does not exist (`UndefinedTable`) |
| `GET /api/history/records` | `GET` | `historical_performance_records` | `bee8c24b9098` | **COMPATIBLE NOW** |
| `GET /health` & `/health/database` | `GET` | PostgreSQL live connection ping | Baseline | **COMPATIBLE NOW** |

**Conclusion:** Without applying revisions `c1a8f3b20001` through `c4d8f3b20004`, 5 of the 12 Phase 8.2 API routes are hard-blocked by missing relational tables or columns in `aether_db`.

---

## 8. Migration Execution Plan & Requested Owner Decisions

### 8.1 Proposed Migration Sequence
Once authorized, the execution steps are:
1. **Step 1 — Pre-Migration Backup:** Execute `pg_dump` targeting `D:\AETHER\data\backups\aether_db_pre_phase8_migration.dump`.
2. **Step 2 — Apply Alembic Upgrade:** Execute `.venv\Scripts\python.exe -m alembic upgrade head` against `aether_db`.
3. **Step 3 — Post-Migration Verification:**
   - Execute `.venv\Scripts\python.exe -m alembic current` to verify revision is `c4d8f3b20004 (head)`.
   - Query `information_schema.tables` to verify all 12 tables exist with expected column counts.
   - Verify that all 5 existing tasks, 5 runs, 5 measurements, and 8 agent execution records remain intact with zero record loss.
   - Run backend test suite to ensure zero regressions.

### 8.2 Explicit Decisions Requested from Project Owner
1. **Authorization to create pre-migration backup** at `D:\AETHER\data\backups\aether_db_pre_phase8_migration.dump`.
2. **Authorization to execute `alembic upgrade head`** on `aether_db`.
3. **Authorization to begin Phase 8.2** (Backend Read-Only Query APIs and Real Data Binding) following successful post-migration verification.

