# AETHER --- Changelog

Meaningful project changes are recorded here in concise form. Detailed
work-session history belongs in `ANTIGRAVITY_MASTER_LOG.md`.

## \[Unreleased\]

### Added --- 2026-10-30
 
 -   Prepared Stage A documentation pack for AETHER.
 -   Added Antigravity workspace instructions and
     safety/testing/architecture rules.
 -   Added project master reference, initial requirements, target
     architecture, technology stack, and 12-phase roadmap.
 -   Added master development log, phase tracker, and changelog.
 -   Initialized Git repository and synchronized documentation baseline to
     GitHub remote (`origin/main` at `9e06cac`).
 -   Configured isolated Python virtual environment at `.venv/` (Python 3.13.1,
     pip 26.2.2).
 -   Created root `.gitignore` to exclude `.venv/`, caches, and secrets.
 -   Updated `INSTALLATION.md` with Python venv instructions.
 -   Completed Phase 1 Research and Requirements specifications:
     - Formulated formal system requirements (`docs/01_PROJECT_REQUIREMENTS.md`) with FR-001–FR-012, NFR-001–NFR-009, and traceability matrix.
     - Formulated comprehensive research design (`docs/05_RESEARCH_DESIGN.md`) with RQ1–RQ5, H1–H5, experimental groups A, B, and C, control variables, and metrics M-01–M-08.
     - Defined complete agent specifications (`docs/06_AGENT_SPECIFICATIONS.md`) for Researcher, Analyst, Writer, and Reviewer, including state schemas and pruning rules.
     - Established risk and assumptions register (`docs/07_RISK_AND_ASSUMPTIONS_REGISTER.md`) with mitigations for host memory, thermal variation, and cold-start.
     - Updated project master reference (`docs/00_PROJECT_MASTER_REFERENCE.md`) and phase tracker (`docs/logs/PHASE_PROGRESS.md`).
 -   Refined Phase 1 Research Methodology & Governance:
     - Added Literature Review & Related Work in `docs/05_RESEARCH_DESIGN.md` citing AutoGen, MetaGPT, ChatDev, FrugalGPT, RouteLLM, Generative Agents, MemGPT, Reflexion, and AgentBench with genuine URLs.
     - Refined statistical methodology: 3 repeated runs per task ($N=60, R=3, 540$ runs total), paired Wilcoxon signed-rank / Student's t-test, Shapiro-Wilk normality tests, 95% CIs, effect sizes (Cohen's $d$, Cliff's delta), and execution order randomization.
     - Replaced arbitrary composite Pareto metric with dual-objective Pareto dominance and baseline-normalized index ($J_{\text{pareto}}$).
     - Explicitly marked H3 performance targets ($\ge 30\%$ latency, $\ge 35\%$ tokens, $\le 0.05$ quality degradation) as provisional targets subject to Phase 4 baseline calibration.
     - Refined H5 to eliminate monotonic improvement assumptions, modeling transition entropy, regression tracking, and baseline comparisons.
     - Hardened Group C safeguards: $N \ge 5$ confidence threshold, variance dampening, temporal separation, train/test task partitioning, and separation of objective telemetry from subjective scores.
     - Audited all metrics M-01 through M-08 (clarified agent utilization index $0.25 - 1.50$, split decision record completeness from human understandability, and treated zero failures as aspirational rather than assumed).
 -   Final Phase 1 Methodology Consistency Audit:
     - Formally distinguished 60 task-level experimental units from 540 repeated execution runs ($N=60, R=3$), establishing task-mean aggregation and Linear Mixed-Effects Models (LMM) to account for task-level clustering.
     - Documented exact mathematical assumptions for statistical power ($1-\beta \approx 0.82$ for medium effect $d \ge 0.38$ on $N=60$ paired task means) and declared explicit limitations for small effects.
     - Defined explicit protocols for Group C: Protocol 1 (Frozen-History Held-Out Evaluation on 40 calibration / 20 held-out tasks) to prevent data leakage, and Protocol 2 (Online Continual Adaptation) with strict temporal sequencing.
     - Formalized heuristic confidence weighting ($w_{\text{conf}}$) with variance dampening floor, clarifying it as a bounded engineering discount function rather than calibrated statistical probability.
     - Renamed Metric M-05 to Agent Invocation Ratio ($\eta_{\text{invocations}}$) and decoupled it from unique team size.
     - Verified all 9 cited academic literature entries and updated requirements traceability matrix.

-   Completed Phase 2 Development Environment and Local LLM Feasibility:
     - Verified local Ollama v0.40.13 service running on `http://127.0.0.1:11434`.
     - Confirmed Python 3.13.1 isolated virtual environment (`.venv`) functionality.
     - Followed Qwen-first directive: Evaluated 14B candidates vs 7B on Intel Core i5-13550H / 16 GB RAM host.
     - Downloaded and empirically benchmarked `qwen2.5:7b` (Q4_K_M, 4.7 GB disk footprint).
     - Measured empirical memory: 5.1 GB active RAM in Ollama runner, leaving 2.44 GB free physical RAM during active inference.
     - Measured CPU inference speeds: 7.33–8.24 tokens/sec with verified capabilities across structured JSON extraction, step-by-step logical reasoning, and reviewer constraint checking.
     - Created `docs/08_LOCAL_ENVIRONMENT_SETUP.md` (environment and runtime safety guide).
     - Created `docs/09_LLM_FEASIBILITY_REPORT.md` (feasibility analysis and working model justification).
 -   Phase 2 Evidence Validation Audit:
     - Audited Qwen model series: Clarified that `qwen3` series was NOT TESTED as Ollama currently serves production open weights under `qwen2.5`. Future `qwen3` re-evaluation scheduled for subsequent milestones.
     - Explicitly distinguished verified empirical measurements (`qwen2.5:7b`) from unexecuted registry metadata and memory projections (`qwen2.5:14b` and `deepseek-r1:14b` marked as NOT TESTED).
     - Clarified RAM measurements: 5.76 GB free before model load, 5.1 GB active model allocation in Ollama, leaving ~2.44 GB of free physical RAM during active generation (correcting previous overestimate of >5.5 GB headroom during inference).
     - Marked multi-agent pipeline latency projections (20–45s) as unverified theoretical estimates to be measured empirically in Phase 4.
  -   Completed Phase 3 Backend Foundation and Database:
      - Initialized isolated local PostgreSQL 17 cluster in `D:\AETHER\data\postgres` on port `5433` (`scram-sha-256`, `shared_buffers = 64MB`, `max_connections = 30`), preserving host's primary PostgreSQL service on port 5432 untouched.
      - Configured dedicated application database `aether_db` and role `aether_user`.
      - Updated `.gitignore` to exclude `data/` cluster directory and `*.log` files; established safe `.env.example` and local `.env`.
      - Installed and pinned Phase 3 dependencies in `requirements.txt` (`fastapi==0.162.0`, `uvicorn==0.54.0`, `sqlalchemy==2.1.6`, `alembic==1.20.1`, `psycopg[binary]==3.3.6`, `pydantic==2.14.2`, `pydantic-settings==2.16.2`, `pytest==9.2.0`, `httpx==0.28.1`, `pytest-asyncio==1.4.1`).
      - Architected modular backend package under `backend/`: `config.py` (pydantic-settings), `database.py` (engine and session pool), `models.py` (SQLAlchemy models for 8 research entities), `schemas.py` (Pydantic models), `routes/health.py` (live health & DB connectivity verification), and `main.py` (lifespan and CORS).
      - Configured Alembic migrations in `backend/alembic/` and applied initial migration `d7ab4a61601e` establishing all 8 core research tables in `aether_db`.
      - Implemented research schema safeguards: task-level experimental units ($N=60$) distinct from replicate runs ($R=3$); model configuration provenance; nullable token metrics; separation of objective telemetry from subjective rubric scores; explainability linkages; and protocol origin tagging in historical records.
      - Created comprehensive automated test suite `backend/tests/test_foundation.py` verifying startup, health endpoints, live PostgreSQL connectivity, session lifecycle, model cascades, and graceful 503 error handling on database downtime (6/6 tests passing).
      - Authored comprehensive database documentation in `docs/10_DATABASE_SCHEMA.md` and updated `docs/08_LOCAL_ENVIRONMENT_SETUP.md`.
  -   Phase 3 Security, Traceability, and Schema Audit:
      - Rotated exposed PostgreSQL passwords for both `postgres` superuser and `aether_user` using high-entropy random secrets, verifying connectivity without revealing credentials.
      - Stripped hardcoded development password fallback from `backend/config.py` so credentials must load strictly from `.env`.
      - Inspected Git commit history: confirmed `.env` was never committed; confirmed default placeholder was committed in `3355c34` and subsequently neutralized.
      - Confirmed and tested database-level unique constraint on `experimental_runs(task_id, condition_id, run_number)` via automated test `test_experimental_runs_uniqueness_enforcement`.
      - Added `source_run_ids` (JSONB) to `historical_performance_records` via Alembic migration `bee8c24b9098` for complete bi-directional auditability back to contributing experimental runs.
      - Documented held-out data leakage prevention protocols in `docs/10_DATABASE_SCHEMA.md`.
      - Corrected unsupported "zero memory risk" claims in documentation, framing RAM constraints accurately around active monitoring.
      - Expanded test suite to 7 automated tests (7/7 passing).
  -   Completed Phase 4 Baseline Multi-Agent System (Group A):
      - Installed and pinned `langgraph==1.2.19` and `langchain-core==1.7.3` in `requirements.txt`.
      - Built four specialized agent modules (`Researcher`, `Analyst`, `Writer`, `Reviewer`) with dedicated system prompts and structured Pydantic schemas in `backend/agents/`.
      - Implemented LangGraph StateGraph pipeline enforcing deterministic sequential flow: `START -> Researcher -> Analyst -> Writer -> Reviewer -> END`.
      - Built robust JSON parsing and error-handling utilities (`safe_json_parse`) gracefully handling raw Markdown or malformed syntax without terminating the pipeline.
      - Integrated pipeline with FastAPI backend at `POST /api/tasks/execute`, returning full trace summaries, measured timings, and tokens.
      - Mapped complete database persistence to PostgreSQL under Group A (`Task`, `ExperimentalRun`, `AgentExecutionRecord`s, `PerformanceMeasurement`, `TeamSelectionDecision`, `DecisionExplanation`).
      - Created comprehensive test suite in `backend/tests/test_baseline_pipeline.py` (17 tests covering graph order, error handling, timeouts, API validation, DB persistence, and regression checks; all 17 passing).
      - Conducted real live local Ollama integration runs against `qwen2.5:7b` on CPU, capturing actual wall-clock latencies (89.32s and 136.81s) and token telemetry.
      - Documented complete architecture and findings in `docs/11_PHASE_4_BASELINE_REPORT.md`.

### Status

-   Phase 1 (Research & Specification), Phase 2 (Environment & Local LLM), Phase 3 (Backend Foundation & Database), and Phase 4 (Baseline Multi-Agent System) COMPLETED AND VERIFIED.
-   Dedicated local PostgreSQL 17 cluster active on port 5433 with conservative 64MB shared buffers.
-   `qwen2.5:7b` confirmed as verified local working model.
-   Zero commercial API costs incurred (₹0 budget preserved).
-   Phase 5 (Evaluation and Metrics Engine) pending explicit authorization.







  -   Completed Phase 5 Planning and Specification (Evaluation and Metrics Engine):
      - Created comprehensive technical specification in `docs/12_PHASE_5_EVALUATION_SPECIFICATION.md` defining engine architecture, LLM-as-a-judge bias mitigations, human double-blind protocol, data leakage prevention, proposed `task_evaluation_aggregates` schema, API contracts, and implementation dependency breakdown (Tasks 5.1–5.7).
      - Created formal metric dictionary in `docs/13_PHASE_5_METRIC_DICTIONARY.md` formalizing all 12 metrics across Categories A–F (Success, Quality, Efficiency, Teaming, Robustness, Actionability).
      - Created evaluation rubric in `docs/14_PHASE_5_EVALUATION_RUBRIC.md` specifying explicit scoring anchors (0.00, 0.25, 0.50, 0.75, 1.00), objective vs. subjective measurement matrix, deterministic constraint validator rules, and Krippendorff's alpha (>= 0.70) inter-rater reliability protocol.
      - Confirmed Phase 5 code implementation remains pending explicit authorization.

  -   Revised Phase 5 Planning and Specification following independent review:
      - Separated task success into component metrics: pipeline completion ($R_{\text{pipeline}}$), deterministic constraint compliance ($C_{\text{rules}}$), subjective quality ($Q_{\text{out}}$), and operational task success ($S_{\text{task}}$), marking 0.85 and 0.70 thresholds as provisional pending calibration validation.
      - Corrected human validation sampling calculation to 108 runs (20% of 540 total planned executions across Groups A, B, and C) with full stratification across 4 domains, 3 complexity levels, and 3 groups.
      - Separated dual-objective Pareto dominance ($\min T_{\text{wall}}, \max Q_{\text{out}}$) from baseline-normalized efficiency scoring ($J_{\text{eff}} = Q / \hat{T}$).
      - Partitioned Reviewer collaboration actionability into immediately active components (defect detection, citation validity) and deferred components (post-revision defect resolution deferred to Phase 6 cyclic workflow).
      - Completed database compatibility audit reconciling proposed metrics directly against existing SQLAlchemy models in `backend/models.py`.
      - Strengthened LLM evaluator bias mitigations: field-isolated target content evaluation, length-neutral prompt, temperature 0.0, seed 42, and formal Krippendorff alpha ($\ge 0.70$) project acceptance threshold.
      - Fully revised `docs/12_PHASE_5_EVALUATION_SPECIFICATION.md`, `docs/13_PHASE_5_METRIC_DICTIONARY.md`, and `docs/14_PHASE_5_EVALUATION_RUBRIC.md`.

  -   Completed Phase 5 Final Methodological Corrections:
      - Formulated distinct agreement calculations: ordinal Krippendorff's alpha ($\alpha_{\text{ord}} \ge 0.70$) for human inter-rater reliability, and weighted Cohen's kappa ($\kappa_w \ge 0.65$), Spearman's $\rho$, and MAE ($\le 0.125$) for LLM-versus-human agreement.
      - Expanded Pareto dominance to tri-objective space: simultaneously optimizing Quality ($\uparrow$), Latency ($\downarrow$), and Token Consumption ($\downarrow$) at the task-level experimental unit.
      - Formulated calibration freezing protocol for normalized efficiency ($J_{\text{eff}}$), anchoring task-specific reference latencies ($T_{\text{ref}}$) to Group A calibration data to prevent held-out data leakage.
      - Disambiguated Unique-Agent Utilization Ratio ($U_{\text{agents}} = |T_{\text{unique}}| / 4.0$) from Total Agent Invocation Count ($K_{\text{total}}$).
      - Defined Reviewer defect detection precision ($P_{\text{reviewer}}$) and recall ($R_{\text{reviewer}}$) with ground-truth reference standards, classifying the boolean issue-presence flag as diagnostic telemetry only.
      - Completed database reconciliation: resolved immediate storage of $Q_{\text{relevance}}$ in existing JSONB payload and planned dedicated column migration for Task 5.4.

  -   Completed Phase 5 Final Acceptance Audit (Documentation Only):
      - Disambiguated human consensus into adjudicated discrete ordinal consensus (for linear-weighted Cohen's kappa) and continuous average consensus (for Spearman's rho and MAE).
      - Replaced zero-denominator defaults for defect precision and recall with N/A, documenting raw TP, FP, FN counts and sample summarization rules.
      - Established the 12-cell calibration coverage matrix across the 40 calibration tasks ($N_{\text{cal}} \ge 3$ tasks per cell, 9–12 baseline runs per cell) with frozen reference latency rules.
      - Defined handling of failed runs, timeouts, partial traces, and missing tokens in task-level aggregations and Pareto dominance without data deletion.
      - Confirmed `rubric_relevance` as a dedicated nullable database column in the planned Task 5.4 migration with strict separation from constraint telemetry.
      - Clarified the 108-run sampling structure as 12 independent task units $\times$ 3 conditions $\times$ 3 technical repetitions, avoiding pseudoreplication.
      - Preserved the Phase 4 checkpoint `2bd2de5` and confirmed zero code implementation or schema migration occurred.

  -   Completed Phase 5 Final Statistical Clarifications (Documentation Only):
      - Explicitly characterized the frozen Group A reference latency as an empirical calibration estimate from 3–4 independent task-level experimental units per cell, reporting standard deviations and sample sizes without unsupported statistical power claims.
      - Defined the exact 108-run human audit sampling rule: selecting exactly one task unit from each of the 12 domain-complexity cells ($12 \text{ tasks} \times 3 \text{ conditions} \times 3 \text{ technical repetitions} = 108 \text{ runs}$), preserving the task as the paired experimental unit without pseudoreplication.
      - Revised Pareto treatment of operational failures: excluded incomplete cells ($N_{\text{comp}} = 0$) from ordinary continuous Pareto dominance without artificial value assignments, reporting operational failures under reliability metrics and tracking unavailable comparison counts.
      - Verified consistency across all three Phase 5 planning documents, preserving the approved 60-task, 3-condition, 3-repetition experimental design and checkpoint `2bd2de5`.

  -   Completed Phase 5 Final Documentation Freeze:
      - Defined calibration cell standard deviation strictly across the independent task-level mean latencies ($N_{\text{cal}} \in \{3, 4\}$ per cell), preventing pseudoreplication and explicitly characterizing estimates as empirical calibration baselines with uncertainty limitations.
      - Established a reproducible pseudo-random selection protocol for the 108-run human audit: selecting exactly one task unit per domain-complexity cell using pinned seed 20261031 and freezing task IDs prior to inspecting evaluation outcomes, including all 9 executions per task.
      - Preserved Phase 4 checkpoint `2bd2de5` and confirmed zero code implementation or schema migration occurred.

  -   Completed Phase 5 Freeze Integrity Verification:
      - Verified `data/human_audit_selected_tasks.json`: file is currently absent (not yet generated, as Phase 5 implementation is pending); verified that line 31 of `.gitignore` (`data/`) currently ignores this path. Documented minimum safe correction for authorization: adding `!data/human_audit_selected_tasks.json` exception or using tracked `metadata/` path upon Task 5.6 CLI execution.
      - Documented complete RNG specification: standard Python 3.13.1 `random.Random` (Mersenne Twister `MT19937`), seed `20261031`, and lexicographic ASCII sorting by `task_key`.
      - Confirmed audit population encompasses the complete 60-task benchmark suite (40 calibration + 20 held-out tasks), sampling both regimes without protocol contamination.
      - Preserved Phase 4 checkpoint `2bd2de5` and verified zero code implementation or database migration occurred.

### 2026-11-01 — Phase 5 Evaluation Engine Architecture Final Corrections (R2)
- Corrected composite rubric formula to frozen weighted formula (Q_out = 0.35*corr + 0.25*comp + 0.20*coh + 0.20*rel).
- Separated Pareto eligibility from Pareto dominance; incomplete cells excluded from dominance comparisons.
- Redesigned evaluation results as append-only immutable records with evaluation_sequence.
- Removed FINAL_DATASET from evaluation API; defined as separate offline analysis.
- Tightened historical store eligibility with 7-check verification table.
- Separated metric responsibilities: M-01 (Telemetry), M-02 (Constraint), M-03 (Task Success Synthesizer), M-04 (Rubric Evaluator).
- Architecture document: `docs/15_PHASE_5_EVALUATION_ENGINE_ARCHITECTURE.md` (R2).
- No application code, migrations, or dependencies changed.

### 2026-11-01 — Phase 5 Evaluation Engine Architecture Final Review Corrections (R3)
- Replaced unsafe aggregate locking with PostgreSQL-safe parent row lock on `experimental_runs` for concurrent sequence allocation.
- Defined explicit indeterminate outcome for M-03 when output quality is unavailable (no silent pass/fail).
- Specified strict independent latest-valid-result selection partitioned by `(run_id, evaluator_type)` with zero cross-type substitution.
- Documented in `docs/15_PHASE_5_EVALUATION_ENGINE_ARCHITECTURE.md` (R3).
- No application code, migrations, or dependencies changed.

### 2026-11-01 — Phase 5 Evaluation Engine Architecture Final Clarification (R4)
- Extended M-03 missing-input behavior to handle null `C_rules` with distinct indeterminate reason code (`INDETERMINATE_MISSING_CONSTRAINT_EVALUATION`) while preserving pipeline termination precedence.
- Added Evaluation Coverage ($N_{evaluable} / N_{eligible\_runs} \times 100\%$) co-reported alongside TSR over evaluable runs, keeping indeterminate evaluations transparent.
- Documented in `docs/15_PHASE_5_EVALUATION_ENGINE_ARCHITECTURE.md` (R4).
- No application code, migrations, or dependencies changed.

### 2026-11-01 — Phase 5 Evaluation Engine Architecture Final Denominator Clarification (R5)
- Anchored Evaluation Coverage denominator to prescribed design schedule $N_{\text{scheduled\_runs}}$ ($R=3$ replicates per cell).
- Formulated strict mutually exclusive accounting identity: $N_{\text{scheduled\_runs}} = N_{\text{successful}} + N_{\text{failed}} + N_{\text{indeterminate}} + N_{\text{unobserved}}$.
- Defined identification and reporting of unobserved runs without silent omission or failure misattribution.
- Preserved TSR over evaluable runs ($N_{\text{successful}} / N_{\text{evaluable}} \times 100\%$) co-reported with Evaluation Coverage.
- Documented in `docs/15_PHASE_5_EVALUATION_ENGINE_ARCHITECTURE.md` (R5).
- No application code, migrations, or dependencies changed.

### 2026-11-01 — Phase 5 Evaluation Engine Architecture Scheduled Replicate Identity Clarification (R6)
- Defined stable scheduled-repetition identity `(task_id, condition_id, replicate_index)` ($R=3$, 540 total scheduled runs) associated with `experimental_runs.run_number` and unique index `ix_runs_task_condition_runnum`.
- Specified schedule manifest $\mathcal{M}_{\text{scheduled}}$ design and identified future schema support for manifest persistence.
- Corrected outcome classification into 5 mutually exclusive lifecycle states: `UNOBSERVED`, `IN_PROGRESS`, `INDETERMINATE`, `SUCCESS`, `FAILED`.
- Specified `IN_PROGRESS` lifecycle before and after batch finalization boundary: active monitoring prior to boundary; transition to `ABANDONED_EXECUTION_UNRESOLVED_AT_FINALIZATION` under $N_{\text{unobserved}}$ at boundary without misattribution as an agent failure.
- Applied accounting identity $N_{\text{scheduled\_runs}} = N_{\text{successful}} + N_{\text{failed}} + N_{\text{indeterminate}} + N_{\text{unobserved}}$ strictly post-finalization.
- Preserved all frozen research protocol metrics, thresholds, and weights.
- Documented in `docs/15_PHASE_5_EVALUATION_ENGINE_ARCHITECTURE.md` (R6).
- No application code, migrations, or dependencies changed.

### 2026-11-01 — Phase 5 Evaluation Engine Architecture Final Lifecycle Accounting Correction (R7)
- Corrected abandoned-run classification by defining `N_abandoned` separately from `N_unobserved`.
- Established five mutually exclusive final accounting categories: `SUCCESS`, `FAILED`, `INDETERMINATE`, `UNOBSERVED`, and `ABANDONED`.
- Enforced post-finalization accounting identity: `N_scheduled_runs = N_successful + N_failed + N_indeterminate + N_unobserved + N_abandoned`.
- Formally defined batch-finalization boundary trigger events, active execution verification query, audit recording, and preclusion of arbitrary timeout durations.
- Preserved zero-denominator handling (`null / N/A`) and verified that `N_unobserved` and `N_abandoned` penalize Evaluation Coverage without distorting TSR or misattributing agent failures.
- Aligned Task-Level Aggregator computed fields, Testing Strategy, and `TaskConditionSummary` DTO.
- Documented in `docs/15_PHASE_5_EVALUATION_ENGINE_ARCHITECTURE.md` (R7).
- No application code, migrations, or dependencies changed.

### 2026-11-01 — Phase 5 Evaluation Engine Architecture Final Consistency Correction (R8)
- Documented concurrency-safe batch finalization via PostgreSQL row-level locking (`SELECT ... FOR UPDATE`) and conditional atomic updates with expected prior states (`WHERE status IN ('PENDING', 'RUNNING')`).
- Handled concurrent worker completion races, rejecting late worker completions post-finalization while preventing completed terminal runs from being overwritten by `ABANDONED`.
- Corrected `TaskConditionSummary` DTO default to `batch_finalized: bool = False`, requiring explicit binding to authoritative batch state so missing state cannot silently imply finalization.
- Documented that final accounting and evaluation coverage remain non-final while a batch is open.
- Documented in `docs/15_PHASE_5_EVALUATION_ENGINE_ARCHITECTURE.md` (R8).
- No application code, migrations, or dependencies changed.

### 2026-11-01 — Phase 5 Evaluation Engine Architecture Final Batch-Level Concurrency Correction (R9)
- Documented batch-level serialization protocol to prevent execution creation from racing with finalization and manifest reconciliation.
- Defined authoritative batch lifecycle state machine: `OPEN`, `FINALIZING`, `FINALIZED`, and `FAILED_FINALIZATION`.
- Specified two-tier concurrency control: batch-level lock acquisition (`FOR UPDATE` / CAS) freezing new run creation, followed by row-level active run reconciliation.
- Specified schedule manifest reconciliation against $\mathcal{M}_{	ext{scheduled}}$ post-freeze, ensuring absent replicates are reliably classified as `UNOBSERVED` without concurrent insert races.
- Defined transaction rollback and retry semantics: complete transaction rollback on failure so partially finalized batches are never reported as finalized.
- Documented future `experiment_batches` table schema support.
- Documented in `docs/15_PHASE_5_EVALUATION_ENGINE_ARCHITECTURE.md` (R9).
- No application code, migrations, or dependencies changed.

### 2026-11-01 — Phase 5 Evaluation Engine Architecture Final Rollback Semantics Clarification (R10)
- Clarified failed batch finalization default contract: atomic transaction rollback leaves the batch `OPEN` (never `FINALIZED`).
- Removed contradictory `FAILED_FINALIZATION` state from the rolled-back transaction; failed attempts are recorded via independent audit logging.
- Confirmed that `FINALIZED` is established strictly by a successful commit of reconciliation, accounting validation, and audit persistence.
- Documented in `docs/15_PHASE_5_EVALUATION_ENGINE_ARCHITECTURE.md` (R10).
- No application code, migrations, or dependencies changed.

### 2026-11-01 — Phase 5 Evaluation Engine Architecture Final Acceptance & Reconciliation
- Reconciled Section 10 database audit classification table to include planned `experiment_batches` table and `batch_id` foreign key.
- Corrected Section 12 implementation sequence numbering to a clean sequential sequence (1 to 13).
- Confirmed authoritative batch lifecycle (OPEN, FINALIZING, FINALIZED), atomic rollback semantics, and independent audit/error record contract.
- Documented in `docs/15_PHASE_5_EVALUATION_ENGINE_ARCHITECTURE.md`.
- No application code, migrations, or dependencies changed.

### 2026-11-01 — Phase 5 Task 5.2 Test Harness and Migration Preparation
- Completed repository inspection of Phase 3 database foundation and Phase 4 baseline pipeline.
- Authored `docs/16_PHASE_5_TEST_STRATEGY.md` defining 8 test groups, fixture strategies, and hardware-conscious execution plans.
- Authored `docs/17_PHASE_5_MIGRATION_IMPLEMENTATION_PLAN.md` establishing compatibility matrix, 4 Alembic migration specifications, and rollback protocols.
- Authored `docs/18_PHASE_5_IMPLEMENTATION_READINESS.md` detailing existing vs planned functionality, dependency mapping, risk register, and go/no-go criteria.
- Verified frozen research protocols, metrics, thresholds, and experimental constraints remain intact.
- No application code, database migrations, dependencies, or database records modified.

### 2026-11-01 — Phase 5 Task 5.2 Targeted Architecture and Migration Audit
- Corrected `evaluation_results.run_id` foreign key from `ON DELETE CASCADE` to `ON DELETE RESTRICT`, permanently safeguarding empirical evaluation records against parent run deletion.
- Added PostgreSQL integration test `TEST-PERSIST-07` in `docs/16_PHASE_5_TEST_STRATEGY.md` verifying parent run deletion is blocked by foreign key constraint.
- Rejected dynamic SQL view alone for scheduled replicate manifest; established `metadata/scheduled_manifest_v1.0.json` ($N=540$, SHA-256 hash verified) as the frozen source of truth, with `TEST-BATCH-11` integrity validation.
- Corrected PostgreSQL 17 DDL locking language for `rubric_relevance` addition to document `AccessExclusiveLock` metadata lock and require `SET lock_timeout = '5s'` operational guard.
- Updated `docs/16_PHASE_5_TEST_STRATEGY.md`, `docs/17_PHASE_5_MIGRATION_IMPLEMENTATION_PLAN.md`, and `docs/18_PHASE_5_IMPLEMENTATION_READINESS.md`.
- No application code, database migrations, dependencies, or database records modified.

### 2026-11-02 — Phase 5 Task 5.3 Core Pure Evaluator Modules & Test Infrastructure
- Implemented pure evaluation package `backend/evaluation/` with zero database or network dependencies:
  - `constraints.py`: Deterministic constraint evaluator (M-02) supporting AST, JSON, word limits, and section requirements.
  - `rubric.py`: Rubric quality evaluator (M-04) with frozen weights (0.35, 0.25, 0.20, 0.20), discrete anchors, and null propagation.
  - `metrics.py`: Telemetry calculator for M-01, M-05, M-06, M-07a/b, and M-08a/b with safe null and zero-denominator handling.
  - `synthesizer.py`: Task success synthesizer (M-03) implementing ternary operational gate S_task in {1, 0, null} and outcome matrix.
  - `mock_judge.py`: Deterministic mock judge utility for repeatable unit tests.
- Implemented synthetic test fixtures in `backend/tests/fixtures/synthetic_evaluation_fixtures.py`.
- Implemented 34 pure unit tests in `backend/tests/test_evaluation_unit.py`; 100% passing alongside all 18 existing regression tests (52 total passing in 1.34s).
- Authored deliverable `docs/19_PHASE_5_CORE_EVALUATOR_IMPLEMENTATION.md`.
- No database migrations, live model execution, or API changes performed.

### 2026-11-02 — Phase 5 Task 5.3 Final Corrections & Acceptance Preparation
- Clarified M-07 scope in `docs/19_PHASE_5_CORE_EVALUATOR_IMPLEMENTATION.md`: confirmed formulas, dimensions, and 10.0 cap; documented that operational execution on cell aggregates is deferred to Task 5.4.
- Added 2 unit tests in `backend/tests/test_evaluation_unit.py`: `test_multiple_simultaneous_violations` and `test_mock_judge_malformed_response` (total: 36 unit tests, 100% passing in 0.21s).
- Corrected database isolation documentation in Document 19, distinguishing pure unit tests from legacy live-DB tests, and recorded Task 5.4 dedicated test database requirements.
- Confirmed Documents 12–18 remain untouched; Git baseline `af35b0889adc4c10bef42186d89c5f4f94bb3469` preserved.
