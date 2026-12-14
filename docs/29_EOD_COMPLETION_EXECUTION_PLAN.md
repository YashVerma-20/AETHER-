# AETHER — Emergency EOD Completion Execution Plan

**Author:** Antigravity (Assistant)  
**Date:** November 5, 2026  
**Status:** DRAFT — Awaiting Project Owner Approval  
**Git Baseline:** `e99fbca9700f643fe772b0f8e5075b972f5f1245`  
**Classification:** Strategic Engineering & Research Roadmap

---

## 1. Executive Summary

### 1.1 Core Thesis and Project Identity
AETHER (**Adaptive Evaluation and Teaming through Historical Evidence and Reasoning**) investigates:
> *"Adaptive Multi-Agent Intelligence: A Performance-Aware Framework for Dynamic Agent Collaboration and Evaluation."*

The foundational research contribution is demonstrating that history-informed dynamic agent team selection (Group C: AETHER Adaptive) statistically outperforms both fixed multi-agent configurations (Group A: Static 4-Agent Pipeline) and un-adapted static rule-based selections (Group B: Heuristic Selector) across quality, latency, token efficiency, and domain-complexity generalization without human intervention.

### 1.2 Current State of Implementation
* **Phases 1–4 (Foundations, DB Schema, Multi-Agent Baseline, Pipeline):** Substantively implemented. A fixed 4-agent LangGraph sequential pipeline (Researcher, Analyst, Writer, Reviewer) functions against local Ollama.
* **Phase 5 (Evaluation & Metrics Engine):** Computationally implemented (Metrics, Rubric, Constraints, Synthesizer, Aggregator, Persistence Services, Historical Worker, 60-Task Benchmark Catalog). **Critical Gap:** The evaluation engine is completely decoupled from the runtime execution endpoint (`backend/routes/tasks.py`), and tasks are not yet seeded in PostgreSQL.
* **Phase 6 (Adaptive Decision Engine):** **Not Implemented (0%).** Capability registry, Group B heuristic selector, and Group C history-informed Thompson sampling / Pareto selector do not exist.
* **Phase 7 (Dynamic Orchestration & Feedback):** **Not Implemented (0%).** The system can only run the hardcoded 4-agent sequential chain; dynamic subgraph execution does not exist.
* **Phase 8 (Frontend Interface):** **Not Implemented (0%).** Zero frontend code exists.
* **Phase 9 (Testing, Reliability, Security):** **Partially Implemented (35%).** Unit tests exist for evaluation and baseline; chaos testing, fault tolerance, and security hardening are missing.
* **Phase 10 (Controlled Experiments & Statistical Analysis):** **Not Implemented (0%).** The 540-run experimental execution harness, calibration freeze, and hypothesis testing scripts ($H_1$–$H_5$) do not exist.
* **Phase 11 (Demonstration & Optimization):** **Not Implemented (0%).**
* **Phase 12 (Documentation & Research Package):** **Partially Implemented (40%).** Extensive design specs exist (Docs 00–28), but experimental reporting, thesis compilation, and replication artifacts are pending experimental results.

### 1.3 Feasibility Assessment for End-of-Day (EOD)
| Scope Target | Feasible by EOD? | Explanation |
| :--- | :---: | :--- |
| **Full Phase 5–12 Completion (including 540 Ollama runs & full React UI)** | **NO** | 540 Ollama runs on local hardware at ~60–120s per run requires **9 to 18 hours of raw inference time alone**, excluding development. Building a full React frontend from scratch is high risk and tangential to the core algorithmic paper. |
| **Working End-to-End Dynamic Research Prototype (Core Contributions)** | **YES** | Implementing P0 + P1 (Phase 5 pipeline integration, Phase 6 Decision Engine, Phase 7 Dynamic Subgraphs, Execution Runner, and a representative validation batch of runs) can be completed within 6–8 hours of focused implementation. |

---

## 2. Repository and Git Safety Status

* **Branch:** `main`
* **Head Commit:** `e99fbca9700f643fe772b0f8e5075b972f5f1245`
* **Staged Changes (`git diff --cached`):** `0` files (Clean; no modifications staged).
* **Uncommitted Working-Tree Modifications:**
  * `.env.example`, `backend/alembic/env.py`, `backend/config.py`, `backend/evaluation/__init__.py`, `backend/models.py`, `backend/routes/tasks.py`, `backend/tests/test_baseline_pipeline.py`, `backend/tests/test_foundation.py`, `docs/logs/ANTIGRAVITY_MASTER_LOG.md`, `docs/logs/CHANGELOG.md`.
* **Untracked Artifacts Preserved:**
  * Phase 5 Alembic migrations (`c1`–`c4`).
  * Phase 5 evaluation modules (`aggregator.py`, `exceptions.py`, `finalizer.py`, `historical_worker.py`, `persistence.py`, `database_safety.py`).
  * Phase 5 benchmark catalog (`metadata/benchmark_catalog_v1.0.json`, `metadata/benchmark_quality_audit_v1.0.json`, `metadata/human_expert_review_template_v1.0.json`).
  * Benchmark compilation & audit scripts (`scripts/`).
  * Documentation updates (`docs/20` through `docs/28`).
* **Safety Protocols:** All uncommitted files remain strictly preserved. No destructive resets, stashes, or forced overwrites have occurred or will occur.

---

## 3. Phase-by-Phase Implementation Audit

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                                   PHASE PROGRESS MAP                                   │
├──────────────┬───────────────────────────────┬────────────┬────────────────────────────┤
│ Phase        │ Description                   │ Status     │ Completeness / Evidence    │
├──────────────┼───────────────────────────────┼────────────┼────────────────────────────┤
│ Phase 1-4    │ Foundation, DB, Agent Chain   │ COMPLETE   │ 100% (Working 4-agent)     │
│ Phase 5      │ Evaluation & Metrics Engine   │ NEAR COMPL │ 85% (Needs DB seed & wire) │
│ Phase 6      │ Adaptive Decision Engine      │ MISSING    │ 0% (Core research novelty) │
│ Phase 7      │ Dynamic Orchestration/Graph   │ MISSING    │ 0% (Dynamic team builder)  │
│ Phase 8      │ Frontend User Interface       │ MISSING    │ 0% (Zero frontend code)    │
│ Phase 9      │ Testing, Reliability, Sec     │ PARTIAL    │ 35% (Unit tests pass)      │
│ Phase 10     │ Experiments & Hypothesis Eval │ MISSING    │ 0% (Runner & stats missing)│
│ Phase 11     │ Demo & Optimization           │ MISSING    │ 0%                         │
│ Phase 12     │ Research Packaging & Docs     │ PARTIAL    │ 40% (Docs 00-28 ready)     │
└──────────────┴───────────────────────────────┴────────────┴────────────────────────────┘
```

### Detailed Breakdown:

#### Phase 5 — Evaluation and Metrics Engine (Current Status: 85%)
* **Implemented:**
  * Metric calculations ($M_1$ through $M_6$) in `backend/evaluation/metrics.py`.
  * Rubric evaluation engine ($Q$-score) in `backend/evaluation/rubric.py`.
  * Deterministic constraints checking in `backend/evaluation/constraints.py`.
  * Evaluation persistence & batch aggregations in `persistence.py` and `aggregator.py`.
  * Historical worker with 7 eligibility gates in `historical_worker.py`.
  * 60 benchmark tasks created across 12 domain-complexity cells (`metadata/benchmark_catalog_v1.0.json`).
* **Missing Items to Close Phase 5:**
  1. Database migration execution: Apply migrations `c1`–`c4` to live PostgreSQL.
  2. Benchmark task database seeding: Insert the 60 tasks from `benchmark_catalog_v1.0.json` into the `tasks` table with exact UUIDs, domain, complexity, and calibration/held-out tags.
  3. Scheduled experiment manifest: Generate `metadata/scheduled_manifest_v1.0.json` (540 ordered runs with pseudo-random seed 42) and SHA-256 seal.
  4. Runtime wiring: Invoke the evaluation engine upon task completion in `backend/routes/tasks.py`.

#### Phase 6 — Adaptive Decision Engine (Current Status: 0%)
* **Missing Components:**
  * **Agent Capability Registry:** Formal data structure defining available agents (`Researcher`, `Analyst`, `Writer`, `Reviewer`), their operational competencies, costs, and token consumption weights.
  * **Task Analysis Service:** Extracts domain, complexity indicators, and token budget constraints from incoming tasks.
  * **Group B (Heuristic Baseline Selector):** Rule-based mapping (e.g., Low complexity $\rightarrow$ 2 agents; Medium $\rightarrow$ 3 agents; High $\rightarrow$ 4 agents) without memory.
  * **Group C (History-Informed Adaptive Selector):** Queries `task_evaluation_aggregates` to calculate empirical expected composite performance $\hat{S}_{c,t}$ across candidate topologies using an exploration-exploitation mechanism (Thompson sampling or $\epsilon$-greedy / upper confidence bound) and Pareto multi-objective scoring.
  * **Decision Audit Logging:** Persists selection rationale, expected utility, explored alternatives, and fallback reasons to `team_selection_decisions` table.

#### Phase 7 — Dynamic Orchestration and Feedback (Current Status: 0%)
* **Missing Components:**
  * **Dynamic Graph Compiler:** Extends `backend/agents/pipeline.py` or introduces `backend/agents/dynamic_pipeline.py` using LangGraph to assemble arbitrary subgraphs based on the Phase 6 decision (e.g., Researcher $\rightarrow$ Analyst, Researcher $\rightarrow$ Writer, or full 4-agent chain).
  * **Context / Artifact Routing:** Manages artifact pass-through between agents dynamically without requiring all 4 nodes to be visited.
  * **Feedback Loop:** Propagates intermediate outputs and execution metrics back to the runtime monitor.

#### Phase 8 — Frontend User Interface (Current Status: 0%)
* **Missing Components:**
  * Entire `frontend/` directory is absent.
  * No UI for task submission, live agent collaboration visualization, evaluation metrics display, or historical aggregate charts.
* **Assessment:** Building a comprehensive React/Vite/Tailwind frontend from scratch would take 8–12 hours and does not contribute to the academic validation of the research hypotheses.

#### Phase 9 — Testing, Reliability, and Security (Current Status: 35%)
* **Implemented:** Baseline pipeline unit tests (`test_baseline_pipeline.py`), foundation tests (`test_foundation.py`), database isolation tests (`test_database_isolation.py`), evaluation unit tests (`test_evaluation_unit.py`), and historical worker tests (`test_historical_worker.py`).
* **Missing:** End-to-end integration tests connecting decision engine $\rightarrow$ dynamic graph $\rightarrow$ evaluation engine $\rightarrow$ historical worker; stress/chaos testing; input sanitization against prompt injection.

#### Phase 10 — Controlled Experiments and Research Analysis (Current Status: 0%)
* **Missing Components:**
  * **Batch Experiment Harness (`scripts/run_experiments.py`):** Automates sequential execution of the scheduled manifest, enforces execution intervals to prevent Ollama overheating, records checkpoints, and handles retries.
  * **Calibration Phase Freeze:** Automated trigger at Run 360 to freeze `task_evaluation_aggregates` and disable historical worker updates during held-out validation (Runs 361–540).
  * **Statistical Analysis Pipeline (`scripts/analyze_results.py`):** Computes descriptive statistics and rigorous hypothesis testing:
    * $H_1$: Quality superiority ($Q_C > Q_A, Q_B$) via paired t-tests and Wilcoxon signed-rank tests.
    * $H_2$: Latency efficiency ($L_C < L_A$).
    * $H_3$: Token efficiency ($T_C < T_A$).
    * $H_4$: Domain/complexity adaptation stability.
    * $H_5$: Zero-shot held-out generalization preservation.
    * Effect sizes (Cohen's $d$) and confidence intervals ($p < 0.05$).

#### Phase 11 — Optimization and Demonstration (Current Status: 0%)
* **Missing Components:** Demonstration CLI/script, memory caching optimization, and prompt refinement.

#### Phase 12 — Documentation and Research Submission (Current Status: 40%)
* **Implemented:** High-quality architectural documents (Docs 00–28).
* **Missing:** Comprehensive Experimental Results Report (`docs/30_EXPERIMENTAL_RESULTS_AND_STATISTICAL_ANALYSIS.md`), Academic Paper / Thesis Draft, and Replication Artifact Archive.

---

## 4. Critical Architecture and Integration Findings

### 4.1 Evaluation Pipeline Disconnection (The "Dangling Engine")
In `backend/routes/tasks.py`, `POST /api/tasks/execute` runs `app_pipeline.ainvoke(...)`, extracts outputs, and calculates simple duration. It logs legacy review results from Phase 4, but **never calls**:
1. `backend.evaluation.synthesizer.EvaluationSynthesizer`
2. `backend.evaluation.persistence.EvaluationPersistenceService`
3. `backend.evaluation.aggregator.EvaluationAggregator`
4. `backend.evaluation.historical_worker.HistoricalPerformanceWorker`

**Consequence:** Without integrating these calls, all experimental runs produce zero entries in `evaluation_results` and `task_evaluation_aggregates`, leaving Group C (Adaptive) with zero historical data to learn from.

### 4.2 Rubric Weight Formula Typo in Documentation vs. Frozen Code
* **Authoritative Code & Spec:** `docs/14_PHASE_5_EVALUATION_RUBRIC.md` §2 and `backend/evaluation/rubric.py` strictly enforce:
  $$Q = 0.35 C_{\text{corr}} + 0.25 C_{\text{comp}} + 0.20 C_{\text{coher}} + 0.20 C_{\text{relev}}$$
* **Discrepancy:** In `docs/26`, `docs/27`, and `docs/28`, the text casually quoted:
  $$Q = 0.40 C_{\text{corr}} + 0.30 C_{\text{comp}} + 0.15 C_{\text{coher}} + 0.15 C_{\text{relev}}$$
* **Resolution:** The code (`rubric.py`) matches the frozen normative specification (`docs/14`). The secondary markdown descriptions must be aligned to prevent confusion during research defense.

### 4.3 Historical Worker Gating
In `backend/evaluation/historical_worker.py`, Gate 2 enforces:
`task.protocol_split == 'CALIBRATION'`.
Runs on held-out tasks are unconditionally rejected from memory ingestion, preserving the scientific integrity of the generalization test.

### 4.4 The Frontend Reality
A complete React frontend provides zero statistical value to the research paper. For an EOD deadline, building a React frontend is a dangerous distraction. A lightweight **CLI Runner + FastAPI status endpoints + automated Markdown report generator** completely satisfies all demonstration, inspection, and verification requirements.

---

## 5. Prioritized Implementation Plan

We stratify the remaining work into four strict tiers:
* **P0: Critical Path & Correctness** — Minimum viable implementation of the core research mechanism.
* **P1: Working End-to-End Demonstration** — Automated pipeline and validation runs.
* **P2: Full Experimental Campaign** — The full 540-run execution and statistical hypothesis testing.
* **P3: Polish, UI & Submission** — Frontend, optimizations, and thesis publication packaging.

```
┌────────────────────────────────────────────────────────────────────────┐
│                      CRITICAL PATH DEPENDENCY GRAPH                    │
└────────────────────────────────────────────────────────────────────────┘

 [P0.1 DB Migrations & Seeding] ──┐
                                  ▼
 [P0.2 Wire Eval Engine to API] ──┼─► [P0.4 Decision Engine (Ph 6)]
                                  │           │
 [P0.3 Docs Typo Alignment] ──────┘           ▼
                                      [P0.5 Dynamic Graph (Ph 7)]
                                              │
                                              ▼
                                      [P1.1 Unified Runner]
                                              │
                                              ▼
                                      [P1.2 Validation Batch]
                                              │
                                              ▼
                                      [P2.1 Full 540 Runs]
                                              │
                                              ▼
                                      [P2.2 Hypothesis Stats (Ph 10)]
                                              │
                                              ▼
                                      [P3.x Report / UI / Thesis]
```

---

### Tier P0: Critical Path & Research Integrity (Must Complete First)

#### Task P0.1: Database Migration Execution and Benchmark Seeding
* **Scope:** Execute Alembic migrations `c1`–`c4` against PostgreSQL. Write and run `scripts/ingest_benchmark_tasks.py` to insert the 60 tasks from `metadata/benchmark_catalog_v1.0.json` into the `tasks` table. Generate `metadata/scheduled_manifest_v1.0.json` (540 runs) with SHA-256 seal.
* **Files:**
  * `scripts/ingest_benchmark_tasks.py` (New)
  * `scripts/generate_scheduled_manifest.py` (New)
  * `metadata/scheduled_manifest_v1.0.json` (New)
* **Dependencies:** PostgreSQL running on port 5433, Alembic.
* **Verification:** Query `SELECT COUNT(*) FROM tasks;` (returns 60); manifest SHA-256 validation.
* **Effort:** 45 minutes.
* **Feasible Today (EOD)?** Yes.

#### Task P0.2: Runtime Pipeline Wiring (Evaluation Engine Integration)
* **Scope:** Connect `backend/routes/tasks.py` to `backend.evaluation.persistence.EvaluationPersistenceService` and `backend.evaluation.aggregator.EvaluationAggregator`. Upon run completion:
  1. Record `ExperimentalRun` with correct UTC calendar timestamps.
  2. Compute $M_1$–$M_6$ and rubric $Q$-score via `EvaluationSynthesizer`.
  3. Persist `EvaluationResult` linking to the run.
  4. Trigger `HistoricalPerformanceWorker.process_run(run_id)`.
* **Files:**
  * `backend/routes/tasks.py` (Modify)
  * `backend/tests/test_pipeline_eval_integration.py` (New)
* **Dependencies:** P0.1.
* **Verification:** Execute a single test task; verify records in `experimental_runs`, `performance_measurements`, `evaluation_results`, and (if calibration) `task_evaluation_aggregates`.
* **Effort:** 60 minutes.
* **Feasible Today (EOD)?** Yes.

#### Task P0.3: Rubric Weight Documentation Alignment
* **Scope:** Correct the formula typo in `docs/26`, `docs/27`, and `docs/28` from `0.40/0.30/0.15/0.15` to match the frozen `0.35/0.25/0.20/0.20` defined in `docs/14` and implemented in `backend/evaluation/rubric.py`.
* **Files:**
  * `docs/26_PHASE_5_BENCHMARK_TASK_CATALOG.md`
  * `docs/27_PHASE_5_BENCHMARK_QUALITY_AUDIT.md`
  * `docs/28_PHASE_5_HUMAN_EXPERT_REVIEW_PACKET.md`
* **Dependencies:** None.
* **Verification:** Grep checks across `docs/`.
* **Effort:** 15 minutes.
* **Feasible Today (EOD)?** Yes.

#### Task P0.4: Phase 6 Adaptive Decision Engine Implementation
* **Scope:** Build the agent selector implementing:
  1. **Capability Registry:** Available agents and competencies.
  2. **Group A Selector:** Fixed 4-agent team (`[Researcher, Analyst, Writer, Reviewer]`).
  3. **Group B Selector:** Rule-based heuristic mapping based on task domain/complexity.
  4. **Group C Selector:** History-informed adaptive selector querying `task_evaluation_aggregates`. Evaluates candidate teams using Thompson sampling or Pareto scoring on expected Quality vs. Cost/Latency trade-off.
  5. **Decision Persistence:** Write selection decisions to `team_selection_decisions` table.
* **Files:**
  * `backend/decision/registry.py` (New)
  * `backend/decision/selectors.py` (New)
  * `backend/decision/service.py` (New)
  * `backend/tests/test_decision_engine.py` (New)
* **Dependencies:** P0.1, P0.2.
* **Verification:** Unit tests confirming Group A returns 4 agents, Group B returns deterministic heuristic teams, and Group C selects optimal teams based on synthetic/seeded history.
* **Effort:** 90 minutes.
* **Feasible Today (EOD)?** Yes.

#### Task P0.5: Phase 7 Dynamic LangGraph Orchestration
* **Scope:** Upgrade the agent pipeline to compile dynamic execution graphs based on the selected team topology. For example, if the decision engine selects `[Researcher, Writer]`, LangGraph dynamically compiles and executes a 2-node graph passing state correctly.
* **Files:**
  * `backend/agents/dynamic_pipeline.py` (New)
  * `backend/tests/test_dynamic_pipeline.py` (New)
* **Dependencies:** P0.4.
* **Verification:** Execute task with team `[Researcher, Analyst]` $\rightarrow$ verify only 2 agents run, state is complete, latency is substantially reduced compared to 4 agents.
* **Effort:** 75 minutes.
* **Feasible Today (EOD)?** Yes.

---

### Tier P1: Working End-to-End Demonstration (EOD Target)

#### Task P1.1: Unified Experiment Execution Runner
* **Scope:** Create `scripts/run_experiments.py` capable of reading the manifest, invoking the API (or backend runner directly), handling sequential delays, error recovery, and logging.
* **Files:**
  * `scripts/run_experiments.py` (New)
* **Dependencies:** P0.1–P0.5.
* **Verification:** CLI dry-run mode and single-task execution across Groups A, B, and C.
* **Effort:** 45 minutes.
* **Feasible Today (EOD)?** Yes.

#### Task P1.2: End-to-End Validation Run (Mini-Campaign)
* **Scope:** Execute a controlled sample (e.g., 1 task per domain $\times$ 3 conditions $\times$ 1 rep = 12 runs) to prove end-to-end functionality:
  * Decision logged to `team_selection_decisions`.
  * Dynamic team executed.
  * Evaluation results computed and persisted.
  * Historical worker updates `task_evaluation_aggregates`.
  * Second iteration of Group C adapts its choice based on the newly accumulated history.
* **Dependencies:** P1.1.
* **Verification:** Verification script verifying database state across all tables.
* **Effort:** 60 minutes (including execution time).
* **Feasible Today (EOD)?** Yes.

---

### Tier P2: Full Experimental Campaign & Statistical Analysis

#### Task P2.1: Full 540-Run Experimental Execution
* **Scope:** Execute all 540 runs defined in `metadata/scheduled_manifest_v1.0.json`:
  * 360 Calibration runs (Historical Worker active).
  * Run 360: Automated calibration freeze.
  * 180 Held-out runs (Historical Worker inactive).
* **Dependencies:** P1.1, Ollama local model running stably.
* **Verification:** 540 completed records in `experimental_runs`.
* **Effort:** **9 to 18 hours of automated execution time.**
* **Feasible Today (EOD)?** **No (Requires overnight execution).**

#### Task P2.2: Phase 10 Statistical Analysis and Hypothesis Verification
* **Scope:** Build `scripts/analyze_results.py` to extract all run metrics from PostgreSQL, compute descriptive statistics (mean, std, median, IQR), and run formal inferential tests:
  * Paired t-test and Wilcoxon signed-rank test for $H_1$ ($Q_C > Q_A, Q_B$).
  * Latency ($H_2$) and token efficiency ($H_3$) tests.
  * Domain/complexity breakdown ($H_4$) and held-out transfer analysis ($H_5$).
  * Generate publication-ready LaTeX tables and Markdown summaries.
* **Files:**
  * `scripts/analyze_results.py` (New)
  * `docs/30_EXPERIMENTAL_RESULTS_AND_STATISTICAL_ANALYSIS.md` (New)
* **Dependencies:** P2.1.
* **Effort:** 90 minutes.
* **Feasible Today (EOD)?** Post-execution (Tomorrow morning).

---

### Tier P3: Polish, User Interface & Final Packaging

#### Task P3.1: Lightweight Research Visualization Dashboard
* **Scope:** Minimal Streamlit or FastAPI HTML dashboard visualizing real-time metrics, team selections, and aggregate scores.
* **Effort:** 120 minutes.
* **Feasible Today?** Optional.

#### Task P3.2: Full React Frontend (Phase 8)
* **Scope:** Full-fledged interactive web UI with visual graph canvas, real-time streaming, and configuration forms.
* **Effort:** 12–16 hours.
* **Feasible Today?** No.

#### Task P3.3: Replication Package & Thesis / Paper Finalization (Phase 12)
* **Scope:** Final packaging of dataset, model configs, code freeze, and thesis chapter compilation.
* **Effort:** 4–6 hours.
* **Feasible Today?** Post-experimentation.

---

## 6. Implementation Schedule & Critical Path for EOD

To maximize progress today and establish an airtight research artifact by End-of-Day, we recommend executing the **EOD Critical Path (P0 + P1)**:

```
┌──────────────────────────────────────────────────────────────────────────────┐
│                       RECOMMENDED EOD EXECUTION TIMELINE                     │
├─────────┬───────────────────────────┬──────────────┬─────────────────────────┤
│ Time    │ Task                      │ Output       │ Verifiable Milestone    │
├─────────┼───────────────────────────┼──────────────┼─────────────────────────┤
│ Hour 1  │ P0.1 DB Seed & Manifest   │ Scripts/JSON │ 60 DB Tasks, Manifest   │
│ Hour 2  │ P0.2 & P0.3 Pipeline Wire │ tasks.py     │ Eval results saved in DB│
│ Hour 3-4│ P0.4 Decision Engine      │ backend/dec* │ Group A/B/C team selects│
│ Hour 5  │ P0.5 Dynamic LangGraph    │ dynamic_pipe │ Dynamic subgraphs work  │
│ Hour 6  │ P1.1 Experiment Runner    │ runner.py    │ CLI batch runner works  │
│ Hour 7  │ P1.2 Validation Campaign  │ DB records   │ End-to-end adaptation   │
│ Overnight│ P2.1 540-Run Execution   │ 540 DB Runs  │ Complete research data  │
└─────────┴───────────────────────────┴──────────────┴─────────────────────────┘
```

---

## 7. Risk Analysis and Safety Safeguards

| Risk | Impact | Likelihood | Mitigation |
| :--- | :---: | :---: | :--- |
| **Ollama Local Timeout / Crash during Long Batch** | High | High | Implement exponential backoff, per-run timeout (180s), and database state checkpointing in `run_experiments.py`. |
| **Model Hallucination on Complex Tasks** | Medium | Medium | Strict deterministic constraint checks; human verification packet already established in Doc 28. |
| **Database Corruption / Schema Drift** | High | Low | Full database isolation rules (`backend/database_safety.py`); run Alembic check before execution. |
| **Accidental Calibration Contamination** | Critical | Low | Historical worker Gate 2 permanently rejects non-calibration tasks; automated calibration freeze at run 360. |

---

## 8. Requested Owner Decisions

Before proceeding with implementation, project owner confirmation is requested on:

1. **Approval of Prioritized Plan:** Confirm focusing EOD implementation on **Tier P0 + Tier P1** (Core Decision Engine, Dynamic LangGraph, Evaluation Pipeline integration, and Validation Batch), leaving the 540-run batch for overnight execution.
2. **Frontend Scope Confirmation:** Confirm that a lightweight CLI / HTML visualizer satisfies project requirements for demonstration, deferring the full React frontend (Phase 8) in favor of the core research algorithm and paper deliverables.
3. **Authorization to Execute Migrations & Seeding:** Authorize applying Alembic migrations `c1`–`c4` to the local PostgreSQL database and seeding the 60 benchmark tasks.

