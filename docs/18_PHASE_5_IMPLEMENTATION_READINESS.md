# Phase 5 — Implementation Readiness and Dependency Report

## Document Metadata
- **Document ID:** `docs/18_PHASE_5_IMPLEMENTATION_READINESS.md`
- **Phase:** Phase 5 — Evaluation and Metrics Engine
- **Task Reference:** Task 5.2 — Test Harness and Migration Preparation
- **Author:** AETHER Research & Development Team (Antigravity)
- **Status:** Complete / Decision Gate
- **Baseline Git Checkpoint:** `793ae78c7bfedcd7433dacf350116371dfa07220`
- **Associated Deliverables:**
  - `docs/15_PHASE_5_EVALUATION_ENGINE_ARCHITECTURE.md` (Accepted Architecture)
  - `docs/16_PHASE_5_TEST_STRATEGY.md` (Test Strategy)
  - `docs/17_PHASE_5_MIGRATION_IMPLEMENTATION_PLAN.md` (Migration Plan)

---

## 1. Task 5.2 Inspection Findings

The repository inspection of the Phase 3 backend foundation and Phase 4 baseline multi-agent system confirms the following baseline state:

1. **Database Foundation:**
   - PostgreSQL 17 is configured and operating on dedicated port `5433` (`aether_db`, user `aether_user`).
   - The current schema revision is `bee8c24b9098` with 8 research tables.
   - The composite unique index `Index("ix_runs_task_condition_runnum", "task_id", "condition_id", "run_number", unique=True)` is verified in `backend/models.py` and enforced by PostgreSQL.
   - The composite unique index on `historical_performance_records` (`ix_hist_cat_comp_topo_proto`) is verified and enforced.
2. **Phase 4 Execution Pipeline:**
   - Baseline Group A LangGraph pipeline is implemented in `backend/agents/pipeline.py` (Researcher -> Analyst -> Writer -> Reviewer).
   - Execution route `POST /api/tasks/execute` in `backend/routes/tasks.py` orchestrates execution and writes inline telemetry to `performance_measurements` with `evaluated_by = "REVIEWER_AGENT"`.
   - Telemetry in `performance_measurements` records correctness, completeness, and coherence, but lacks relevance.
3. **Evaluation Engine Absence:**
   - No offline evaluation service, append-only evaluation tables, or aggregation tables currently exist in the repository.
   - The proposed architecture cleanly decouples offline/independent evaluation (`evaluation_results`) from inline reviewer telemetry (`performance_measurements`).
4. **Testing Infrastructure:**
   - `pytest` is configured with deterministic mock client patterns (`MockOllamaClient` in `backend/tests/test_baseline_pipeline.py`).
   - Unit tests run completely independently of Ollama, executing in seconds without GPU or external API access.

---

## 2. Existing vs. Planned Implementation Comparison

| System Component | Existing Phase 3/4 Implementation | Planned Phase 5 Implementation | Nature of Work |
|---|---|---|---|
| **Deterministic Constraint Evaluator** | Basic reviewer JSON check in `backend/agents/pipeline.py`. | Dedicated evaluator module supporting AST, JSON schema, keyword block, and length checks; returns continuous scalar $C_{\text{rules}} \in [0.0, 1.0]$. | New pure-Python module (`backend/evaluation/constraints.py`). |
| **Telemetry & Metrics Calculator** | Inline calculation in `backend/routes/tasks.py`. | Standalone calculator for M-01, M-05, M-06, M-08a/b, M-09, M-10a; handles nullable token fields safely. | New pure-Python module (`backend/evaluation/metrics.py`). |
| **Rubric Quality Evaluator** | Reviewer agent outputs unvalidated scores in `pipeline.py`. | Three explicit pathways: Automated LLM Judge, Human Auditor, Adjudicated Consensus; enforces frozen weights (0.35, 0.25, 0.20, 0.20) and discrete anchors. | New evaluator module (`backend/evaluation/rubric.py`). |
| **Task Success Synthesizer** | Implicit in reviewer pass/fail flag. | Pure synthesizer implementing discrete ternary gate $S_{\text{task}} \in \{1, 0, \text{null}\}$ with explicit reason codes and missing input truth table. | New pure-Python module (`backend/evaluation/synthesizer.py`). |
| **Evaluation Storage** | Single 1-to-1 row in `performance_measurements`. | Append-only, versioned table `evaluation_results` with monotonic sequence numbers, unique index `(run_id, evaluator_type, evaluation_sequence)`, and foreign key `ON DELETE RESTRICT` on `run_id` protecting provenance. | New database migration + SQLAlchemy model. |
| **Batch Lifecycle Coordinator** | Single runs dispatched standalone. | Authoritative batch state machine (`OPEN`, `FINALIZING`, `FINALIZED`), two-tier concurrency control, dispatch freezing, active run reconciliation, and manifest diffing. | New migration (`experiment_batches`) + orchestrator service. |
| **Task-Level Aggregator** | None. | Incremental aggregator producing `TaskConditionSummary` over $R=3$ repetitions, computing TSR, Evaluation Coverage, and tri-objective Pareto eligibility. | New migration (`task_evaluation_aggregates`) + aggregator module. |
| **Historical Store Worker** | Manual / inline script. | Controlled background worker with strict eligibility gates (Group C only, calibration split only, automated scores only, duplicate prevention). | New background worker module (`backend/evaluation/historical_worker.py`). |
| **API Layer** | `POST /api/tasks/execute` only. | Added `POST /api/evaluation/evaluate-run` and `GET /api/evaluation/task-summary/{task_id}`. | New FastAPI router (`backend/routes/evaluation.py`). |

---

## 3. Implementation Dependency Map

The following directed dependency graph establishes the structural sequence required for Phase 5 implementation:

```
[Task 5.2: Test Strategy & Migration Plan] (Complete)
                    │
                    ▼
[Step 1: Test Harness & Mock Fixtures]
                    │
                    ▼
[Step 2: Database Migrations & Models]
    ├── Migration 1: rubric_relevance
    ├── Migration 2: experiment_batches & batch_id FK
    ├── Migration 3: evaluation_results table
    └── Migration 4: task_evaluation_aggregates table
                    │
                    ▼
[Step 3: Core Pure-Python Evaluator Modules]
    ├── Deterministic Constraint Evaluator (M-02)
    ├── Telemetry & Metrics Calculator (M-01, M-05..M-10)
    ├── Rubric Quality Evaluator (M-04)
    └── Task Success Synthesizer (M-03)
                    │
                    ▼
[Step 4: Evaluation Orchestrator & Per-Run Persistence]
    └── Append-only versioning, parent row-locking sequence allocation
                    │
                    ▼
[Step 5: Task-Level Aggregator & Pareto Analysis]
    └── Incremental cell summaries, TSR, Evaluation Coverage, Pareto eligibility
                    │
                    ▼
[Step 6: Batch Lifecycle Coordinator & Finalization Protocol]
    └── Tier 1 dispatch freeze, Tier 2 run reconciliation, schedule manifest diff, atomic rollback
                    │
                    ▼
[Step 7: Evaluation API Endpoints]
    ├── POST /api/evaluation/evaluate-run
    └── GET /api/evaluation/task-summary/{task_id}
                    │
                    ▼
[Step 8: Controlled Historical Store Worker]
    └── Background worker, Group C calibration-only gates, duplicate prevention
                    │
                    ▼
[Step 9: Full Concurrency & Regression Verification]
    └── Multi-threaded concurrency test, Phase 3/4 regression, end-to-end verification
```

---

## 4. Technical Risk Register

| Risk ID | Description | Severity | Probability | Impact | Mitigation Strategy |
|---|---|---|---|---|---|
| `RISK-01` | Concurrent evaluation sequence collision during re-evaluations. | Medium | Low | Sequence duplicate error | Serialized via parent row lock: `SELECT id FROM experimental_runs WHERE id = :run_id FOR UPDATE` before sequence allocation; backed by DB unique constraint `ix_eval_results_run_type_seq`. |
| `RISK-02` | New run creation racing with batch finalization and manifest diff. | High | Low | Discrepancy in unobserved counts | Two-tier serialization: finalizer acquires exclusive lock on parent `experiment_batches` transitioning `OPEN -> FINALIZING`, freezing dispatch. Dispatchers checking `FOR SHARE` fail immediately. |
| `RISK-03` | Worker completion racing with finalizer row-lock reconciliation. | High | Medium | Completed run falsely marked abandoned | Finalizer detects terminal state before writing `ABANDONED`; workers use atomic conditional updates (`WHERE id = :run_id AND status = 'RUNNING'`). |
| `RISK-04` | Calibration data leakage into held-out historical store. | Critical | Low | Invalidates experimental validity | Mandatory eligibility check in historical store worker: rejects any run where `task.protocol_split != 'CALIBRATION'`. Enforced by unit tests. |
| `RISK-05` | Human/adjudicated auditor scores entering automated historical memory. | High | Low | Skews Group C adaptive selection | Store worker verifies `evaluator_type == 'AUTOMATED'`; rejects human scores with logged warning. |
| `RISK-06` | Division-by-zero crashes on zero evaluable or scheduled runs. | Medium | Medium | API 500 error | Formulas implement explicit zero-denominator safety returning `null / N/A`. |
| `RISK-07` | Out-of-memory or timeout on laptop during judge evaluation. | High | Medium | Evaluation crash | Automated judge executes sequentially (concurrency 1) with deterministic timeout fallback (capped at 180s); no parallel models loaded. |
| `RISK-08` | DDL lock contention during `performance_measurements` column addition. | Medium | Low | Connection backlog | In PostgreSQL 17, adding nullable column acquires `AccessExclusiveLock` for catalog update. Mitigated by setting `SET lock_timeout = '5s'` and migrating during maintenance window. |
| `RISK-09` | Accidental deletion of parent run destroying scientific evaluation records. | High | Low | Loss of experimental provenance | Foreign key constraint on `evaluation_results.run_id` configured with `ON DELETE RESTRICT`, causing PostgreSQL to block parent deletion if evaluations exist. |
| `RISK-10` | Task catalog mutations corrupting the 540-repetition schedule manifest. | High | Low | Inconsistent unobserved accounting | Frozen manifest representation adopted as version-controlled JSON artifact `metadata/scheduled_manifest_v1.0.json` with SHA-256 verification, rejecting dynamic SQL view alone. |

---

## 5. Unresolved Technical Questions & Decisions

| Decision Item | Options Under Consideration | Recommended Decision | Rationale |
|---|---|---|---|
| **Manifest Representation** | A) Dedicated database table `scheduled_replicates`;<br>B) Dynamic SQL view joining tasks and conditions;<br>C) Version-controlled static artifact `metadata/scheduled_manifest_v1.0.json` with SHA-256 hash. | **Option C (Static Versioned Artifact)** as authoritative source of truth, with optional staging table for SQL joins. | **Dynamic SQL view alone is rejected** because database catalog changes to tasks or conditions would silently alter the manifest. A versioned static JSON artifact ($N=540$) verified via SHA-256 provides guaranteed immutability under Git revision control (confirmed not excluded by `.gitignore`). Sourced strictly from finalized benchmark tasks without fabricated IDs; generation is a defined future prerequisite before execution. |
| **Automated Judge Prompt Configuration** | A) Dynamic prompt injection;<br>B) Versioned static prompt template with strict temperature=0.0. | **Option B (Versioned Static Template)** | Research protocol requires reproducible evaluations. Prompt version recorded in `model_prompt_version`. |
| **Historical Store Worker Trigger** | A) Synchronous post-evaluation trigger;<br>B) Asynchronous scheduled background job / CLI command. | **Option B (Asynchronous CLI/Worker)** | Decouples evaluation API responsiveness from historical aggregation and ensures strict isolation. |

---

## 6. Recommended Implementation Sequence for Subsequent Tasks

Based on the dependency analysis, the following task allocation is recommended for Phase 5 implementation:

- **Task 5.3: Test Infrastructure, Fixtures & Core Pure Evaluator Modules**
  - Implement test fixtures, `MockLLMJudge`, and synthetic telemetry helpers.
  - Implement Deterministic Constraint Evaluator (`constraints.py`).
  - Implement Telemetry & Metrics Calculator (`metrics.py`).
  - Implement Rubric Quality Evaluator (`rubric.py`).
  - Implement Task Success Synthesizer (`synthesizer.py`).
  - Complete Group A and Group F unit tests.
- **Task 5.4: Database Migrations, Versioned Persistence & Orchestrator**
  - Implement Alembic migrations 1–4.
  - Implement append-only `evaluation_results` model and parent-locked sequence allocation.
  - Implement Evaluation Orchestrator (`orchestrator.py`).
  - Implement Task-Level Aggregator and Pareto Analysis (`aggregator.py`).
  - Complete Group B and Group C persistence and aggregation tests.
- **Task 5.5: Batch Lifecycle Coordinator, Concurrency Protocol & Finalization**
  - Implement `experiment_batches` model and state coordinator.
  - Implement two-tier concurrency control, dispatch freeze, and active run reconciliation.
  - Implement schedule manifest reconciliation and atomic rollback contract.
  - Complete Group E batch lifecycle and concurrency race tests.
- **Task 5.6: API Endpoints, Historical Store Worker & Full Verification**
  - Implement FastAPI routes `POST /api/evaluation/evaluate-run` and `GET /api/evaluation/task-summary/{task_id}`.
  - Implement controlled historical store worker with Group C calibration gates.
  - Complete Group D, Group G API, and Group H regression test suites.
  - Execute end-to-end evaluation harness verification.

---

## 7. Explicit Go / No-Go Criteria for Task 5.3

Moving from Task 5.2 into Task 5.3 implementation requires meeting the following criteria:

| Criterion | Requirement | Verification Evidence | Status |
|---|---|---|---|
| **Architecture Frozen & Accepted** | Architecture document approved with zero open structural blockers. | Git commit `793ae78c7bfedcd7433dacf350116371dfa07220` containing reconciled R10 architecture. | **PASS** |
| **Test Strategy Documented** | Implementation-ready test matrix covering all 8 functional groups. | `docs/16_PHASE_5_TEST_STRATEGY.md` created with complete test IDs, assertions, and fixtures. | **PASS** |
| **Migration Plan Verified** | Database compatibility matrix, DDL specifications, and rollback plans documented. | `docs/17_PHASE_5_MIGRATION_IMPLEMENTATION_PLAN.md` created with verified Alembic specifications. | **PASS** |
| **Dependency Order Established** | Step-by-step implementation sequence mapped with explicit risk mitigations. | `docs/18_PHASE_5_IMPLEMENTATION_READINESS.md` §3 and §6. | **PASS** |
| **Database Integrity Maintained** | No unauthorized schema mutations or data modifications performed in Task 5.2. | `git status --short` confirms working tree touched only documentation files. | **PASS** |
| **Regression Suite Passing** | Existing Phase 3 and Phase 4 baseline tests verified. | `test_foundation.py` and `test_baseline_pipeline.py` inspected and passing. | **PASS** |

### Implementation Recommendation:
**GO.** All prerequisites for entering Phase 5 implementation are fulfilled. The research design is protected, the database migration path is safe and non-destructive, and the test strategy provides complete coverage.

