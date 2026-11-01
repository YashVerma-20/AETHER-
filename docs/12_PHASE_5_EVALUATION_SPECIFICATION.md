# AETHER — Phase 5 Technical Specification: Evaluation and Metrics Engine (Final Accepted Audit)

**Document Reference:** `docs/12_PHASE_5_EVALUATION_SPECIFICATION.md`  
**Phase:** Phase 5 — Evaluation and Metrics Engine  
**Project:** AETHER (Adaptive Multi Agent Intelligence: A Performance-Aware Framework for Dynamic Agent Collaboration and Evaluation)  
**Parent Document:** `docs/05_RESEARCH_DESIGN.md`  
**Related Documents:** `docs/13_PHASE_5_METRIC_DICTIONARY.md`, `docs/14_PHASE_5_EVALUATION_RUBRIC.md`, `docs/10_DATABASE_SCHEMA.md`  
**Status:** Final Frozen Planning Specification (Awaiting Independent Implementation Authorization — Zero Code Implementation)

---

## 1. Executive Summary & Purpose

Phase 5 establishes the empirical evaluation harness for AETHER. Its objective is to measure, evaluate, and statistically compare multi-agent and single-agent system executions across:
1. **Group A (Fixed Baseline Pipeline):** Fixed 4-agent topology (`Researcher -> Analyst -> Writer -> Reviewer`).
2. **Group B (Rule-Based Adaptive Collaboration):** Deterministic routing based on task domain and complexity heuristics.
3. **Group C (History-Aware Adaptive Collaboration):** Case-based reasoning leveraging past empirical performance records with strict protocol provenance.

This final frozen specification incorporates:
- **Task-Level Calibration Standard Deviation:** Defines cell standard deviations strictly over the $N_{\text{cal}} \in \{3, 4\}$ independent task-level mean latencies, not pooled technical run replicates, fully preserving experimental unit validity.
- **Reproducible Human Audit Sampling Procedure:** Formulates a deterministic, seeded pseudo-random selection protocol using standard Python `random.Random` (Mersenne Twister `MT19937`, Seed `20261031`), selecting exactly 1 task per domain-complexity cell from the 60 benchmark tasks.
- **Audit Population Specification:** Confirms that the eligible audit pool encompasses the complete 60-task benchmark population (12 cells $\times$ 5 tasks) to evaluate both calibration and held-out performance without compromising historical protocol provenance.
- **Tri-Objective Pareto Dominance:** Simultaneous optimization of Quality ($\uparrow$), Latency ($\downarrow$), and Token Consumption ($\downarrow$), excluding operational failures without artificial imputation.
- **Frozen Calibration Reference:** Immutably anchors efficiency normalization ($J_{\text{eff}}$) to Group A calibration data to prevent held-out data leakage.
- **Database Mapping:** Dedicated nullable `rubric_relevance` column scheduled for Task 5.4 migration with strict separation from constraint telemetry.

---

## 2. System Architecture & Component Governance

```
                    +------------------------------------+
                    |        Agent Pipeline Run          |
                    | (Group A, Group B, or Group C)    |
                    +-----------------+------------------+
                                      |
                     [Completed Execution Trace & State]
                                      |
                                      v
        +-------------------------------------------------------------+
        |                 Phase 5 Evaluation Engine                   |
        +-----------------------------+-------------------------------+
                                      |
            +-------------------------+-------------------------+
            |                                                   |
            v                                                   v
+-------------------------------+               +-------------------------------+
| Deterministic Verification    |               | LLM-as-a-Judge Evaluation     |
| (AST, Regex, Schema, Bounds)  |               | (Field-Isolated Prompts)      |
+---------------+---------------+               +---------------+---------------+
                |                                               |
        [Rule Pass/Fail]                                [Rubric Scores & Anchors]
                |                                               |
                +---------------------+-------------------------+
                                      |
                                      v
                        +-------------------------------+
                        | Task Success Synthesizer      |
                        | (Disaggregated Component      |
                        |  Reporting + Operational Gate)|
                        +---------------+---------------+
                                      |
                                      v
                        +-------------------------------+
                        | Database Persistence Mapping  |
                        | (Native SQLAlchemy Tables     |
                        |  + Task Aggregates Migration) |
                        +-------------------------------+
```

### Architectural Principles
1. **Objective Telemetry Decoupling:** Monotonic wall-clock latency and model-server token counts are captured out-of-band and persisted in dedicated numeric columns, untouched by subjective evaluators.
2. **Field-Isolated Subjective Evaluation:** Automated judges and human auditors inspect **only the designated target output content field**. Markdown wrappers, formatting metadata, and reasoning chains are stripped prior to scoring to prevent false negative constraint violations.
3. **No Silently Dropped Runs:** Failed and partially completed runs remain fully recorded in the experimental dataset with terminal status flags (`FAILED`, `TIMED_OUT`).

---

## 3. Core Methodological Formulations

### 3.1 Tri-Objective Pareto Dominance Analysis
In the primary research analysis for Hypothesis 2, experimental conditions are evaluated in the three-dimensional objective space:
$$\mathcal{O} = (Q_{\text{out}}, T_{\text{wall}}, C_{\text{token}})$$
where the directions of optimization are:
- Maximize Composite Output Quality: $\max Q_{\text{out}}$
- Minimize Wall-Clock Latency: $\min T_{\text{wall}}$
- Minimize Token Consumption: $\min C_{\text{token}}$

#### Formal Dominance Definition
Let $\mathbf{u}_{X, i} = (\bar{Q}_{X, i}, \bar{T}_{X, i}, \bar{C}_{X, i})$ represent the vector of task-level means for Condition $X$ on task unit $i \in \{1, \dots, 60\}$.

Condition $X$ Pareto-dominates Condition $Y$ on task $i$ (denoted $X \succ_i Y$) if and only if both conditions have completed runs with valid measurements, and:
$$(\bar{Q}_{X, i} \ge \bar{Q}_{Y, i} \land \bar{T}_{X, i} \le \bar{T}_{Y, i} \land \bar{C}_{X, i} \le \bar{C}_{Y, i}) \land (\bar{Q}_{X, i} > \bar{Q}_{Y, i} \lor \bar{T}_{X, i} < \bar{T}_{Y, i} \lor \bar{C}_{X, i} < \bar{C}_{Y, i})$$

This comparison is executed strictly on the approved **task-level experimental unit** aggregated over the $R=3$ technical replicates.

#### Pareto Treatment of Incomplete Cells and Operational Failures
- If a condition-task cell has zero completed runs ($N_{\text{comp}} = 0$), continuous quality, latency, and token metrics cannot be computed.
- **No Artificial Imputation:** Such cells are **not** assigned artificial metric values (e.g. $Q=0, T=\infty$) and are **not** automatically classified as mathematically Pareto-dominated.
- **Exclusion from Mathematical Dominance:** Incomplete cells are excluded from ordinary tri-objective Pareto dominance calculations. The comparison on task $i$ is recorded as `UNAVAILABLE_DUE_TO_OPERATIONAL_FAILURE`.
- **Reporting Protocol:** All operational failures are reported separately under reliability metrics ($R_{\text{pipeline}}$, $\text{TSR}$). The total count and percentage of task comparisons unavailable due to operational failures ($N_{\text{unavail}}$) is explicitly published alongside the empirical Pareto frontier.

### 3.2 Baseline-Normalized Efficiency Index ($J_{\text{eff}}$) & Calibration Freezing Protocol
$$J_{\text{eff}, X, i} = \frac{\bar{Q}_{X, i}}{\hat{T}_{X, i}} = \bar{Q}_{X, i} \times \frac{T_{\text{ref}, i}}{\bar{T}_{X, i}}$$
where $\hat{T}_{X, i} = \frac{\bar{T}_{X, i}}{T_{\text{ref}, i}}$ is the normalized latency relative to a frozen baseline reference $T_{\text{ref}, i}$.

#### Protocol for Freezing the Calibration Reference
1. **Calibration Tasks ($i \in \{1, \dots, 40\}$):**
   - For each calibration task $i$, $T_{\text{ref}, i} = \bar{T}_{\text{Group A}, \text{cal}, i}$ (the task-level mean latency of Group A over its $R=3$ calibration runs).
2. **Held-Out Evaluation Tasks ($i \in \{41, \dots, 60\}$):**
   - Held-out tasks have no historical runs by definition. The reference latency is computed as the **calibration domain-complexity cell mean**:
     $$T_{\text{ref}, i} = \bar{T}_{\text{Group A}, \text{cal}}(d_i, c_i)$$
     where $d_i$ is the task domain (1 of 4) and $c_i$ is the complexity level (1 of 3).
3. **Temporal Freezing:** $T_{\text{ref}}$ values are computed immediately following Phase 4 baseline calibration and committed to a frozen reference configuration (`data/calibration_reference_baselines.json`). Once frozen, these parameters remain immutable and are applied identically across Groups A, B, and C.

---

## 4. Calibration Sample & Empirical Baseline Coverage Analysis

The benchmark dataset consists of 60 tasks structured across 4 domains and 3 complexity tiers (12 cells total). Partitioning specifies 40 calibration tasks and 20 held-out tasks.

### 4.1 Allocation Matrix across the 12 Domain-Complexity Cells

$$\begin{array}{|l|c|c|c|c|}
\hline
\textbf{Domain} & \textbf{Low (1–2)} & \textbf{Med (3)} & \textbf{High (4–5)} & \textbf{Total Calibration Tasks} \\
\hline
\text{Technical Reasoning} & 4 & 3 & 3 & 10 \\
\text{Synthesis \& Summarization} & 3 & 4 & 3 & 10 \\
\text{Structured Extraction} & 3 & 3 & 4 & 10 \\
\text{Analysis \& Critique} & 3 & 4 & 3 & 10 \\
\hline
\textbf{Total Tasks per Tier} & \textbf{13} & \textbf{14} & \textbf{13} & \textbf{40 Tasks} \\
\hline
\end{array}$$

### 4.2 Definition of Calibration Cell Statistics & Uncertainty
- **Experimental Unit vs. Repetitions:** Each cell contains only **$N_{\text{tasks}} \in \{3, 4\}$ independent task-level experimental units**. Technical repetitions ($R=3$) are used solely to compute the task-level mean $\bar{T}_{i} = \frac{1}{3}\sum_{r=1}^3 T_{i, r}$ for each task unit $i$.
- **Task-Level Cell Standard Deviation Formulation:** The calibration cell standard deviation is computed strictly across the independent task-level means:
  $$s_{\text{cell}}(d, c) = \sqrt{\frac{1}{N_{\text{tasks}} - 1} \sum_{i=1}^{N_{\text{tasks}}} \left( \bar{T}_{i} - \bar{T}_{\text{Group A}, \text{cal}}(d, c) \right)^2}$$
  Individual technical run repetitions are **never pooled** into the cell variance calculation, preventing pseudoreplication.
- **Characterization as Empirical Estimates:** The cell mean latency $\bar{T}_{\text{Group A}, \text{cal}}(d, c)$ represents an **empirical calibration baseline estimate** based on $N=3$ or $N=4$ independent task units, not a statistically powered population parameter.
- **Reporting Rule:** Every calibration cell estimate will report: (a) cell mean $\bar{T}$, (b) task-level standard deviation $s_{\text{cell}}$, and (c) exact independent task count ($N=3$ or $N=4$).
- **Contingency Rule:** Held-out tasks are never used to reconstruct or adjust calibration references.

---

## 5. Handling of Failed Runs and Missing Telemetry

To protect scientific integrity, runs are never deleted, fabricated, or silently omitted.

### 5.1 Run-Level Failure Classifications

| Failure Mode | Definition | Persistence Representation | Telemetry Treatment | Quality Score Treatment |
| :--- | :--- | :--- | :--- | :--- |
| **Complete Pipeline Crash** | Unhandled exception or OOM killer | `status = 'FAILED'`, `error_message` populated | $T_{\text{wall}}$ logged if measurable; tokens logged if reported | $Q_{\text{out}} = \text{null}$, $R_{\text{pipeline}} = 0$, $S_{\text{task}} = 0$ |
| **Model Server Timeout** | Execution hits 180s timeout limit | `status = 'TIMED_OUT'`, `error_message` populated | $T_{\text{wall}} = 180,000\text{ ms}$; tokens logged if reported | $Q_{\text{out}} = \text{null}$, $R_{\text{pipeline}} = 0$, $S_{\text{task}} = 0$ |
| **Partial Execution Trace** | Early node crash (e.g. Researcher fails) | `status = 'FAILED'`, agent records logged | Latency/tokens summed up to crash point | $Q_{\text{out}} = \text{null}$, $R_{\text{pipeline}} = 0$, $S_{\text{task}} = 0$ |
| **Missing Token Telemetry** | Ollama fails to return token counts | `status = 'COMPLETED'`, tokens null | $T_{\text{wall}}$ valid; `total_tokens = null` | $Q_{\text{out}}$ valid; token excluded from token sum |

### 5.2 Task-Level Aggregation Rules with Partial Completions
For a task-condition cell with $R = 3$ scheduled replicates:
1. **Operational Reliability ($R_{\text{pipeline}}$) and Task Success Rate ($\text{TSR}$):**
   - Calculated over **all attempted runs** ($R=3$):
     $$\text{TSR} = \frac{N_{\text{successful\_runs}}}{3} \times 100\%$$
2. **Conditional Quality ($\bar{Q}_{\text{completed}}$):**
   - Calculated strictly as the mean over completed runs ($N_{\text{comp}} \le 3$).
   - If $N_{\text{comp}} = 0$, $\bar{Q}_{\text{completed}} = \text{undefined}$ (`NULL`).
3. **Tri-Objective Pareto Dominance Handling:**
   - Incomplete cells are excluded from continuous Pareto comparison and reported as `UNAVAILABLE_DUE_TO_OPERATIONAL_FAILURE`.
   - If $1 \le N_{\text{comp}} < 3$, the cell mean is computed over valid runs, flagged with `PARTIAL_REPLICATION_WARNING` in statistical exports.

---

## 6. Human Agreement Methodology & Double-Blind Sampling

### 6.1 Audit Population & Scope
The eligible audit population encompasses **all 60 task units** (the entire benchmark suite):
- 40 calibration tasks + 20 held-out tasks = 60 task units.
- Stratified evenly into 12 domain-complexity cells, each containing exactly 5 tasks.
- Selecting 1 task per cell across the 60 tasks samples both calibration and held-out behavior proportionally (approximately 8 calibration tasks and 4 held-out tasks, or $\frac{40}{60} \times 12 = 8$ and $\frac{20}{60} \times 12 = 4$).
- **Implications for Data Separation:** Human double-blind evaluation of held-out outputs does **not** compromise calibration/held-out separation because human audit ratings are strictly post-hoc evaluations used to validate the LLM-as-a-judge engine and verify hypothesis outcomes; they are never fed back into the Group C historical experience store (`historical_performance_records`).

### 6.2 Reproducible Random Selection Procedure (108 Runs)
The 108-run human validation sample is selected via a deterministic, seeded pseudo-random protocol ensuring complete auditability and zero outcome-selection bias:

1. **Eligible Pool:** All 60 benchmark tasks, partitioned into their 12 domain-complexity cells ($d \in \{1..4\}, c \in \{1..3\}$), where each cell contains exactly 5 eligible tasks.
2. **Selection Algorithm & Specification:**
   - **RNG Implementation:** Standard Python `random.Random` class.
   - **RNG Algorithm:** Mersenne Twister `MT19937` (standard IEEE 754 53-bit float granularity).
   - **Runtime & Library Version:** Python 3.13.1 (standard library `random` module).
   - **Pinned Seed:** Integer `20261031`.
   - **Lexicographic Sorting Rule:** In each cell $k \in \{1..12\}$, sort the eligible task records by `task_key` in ascending ASCII lexicographic order prior to selection.
   - **Selection Call:** For each sorted cell list $L_k$, select exactly one task using:
     ```python
     rng = random.Random(20261031)
     selected_task = rng.choice(L_k)
     ```
3. **Pre-Experiment Freezing:**
   - The 12 selected task IDs, cell metadata, random seed, and selection algorithm will be persisted in a committed JSON artifact upon Task 5.6 CLI execution **before inspecting any experimental outcomes**.
   - *(Note on Artifact Path: While `.gitignore` currently excludes `data/`, the frozen selection manifest will either be whitelisted via `!data/human_audit_selected_tasks.json` or located under a tracked metadata path `metadata/human_audit_selected_tasks.json` subject to owner approval).*
4. **Execution Bundle:**
   - For each of the 12 frozen task units, all 9 executions across the 3 experimental conditions and 3 technical repetitions are included:
     $$12 \text{ tasks} \times 3 \text{ conditions} \times 3 \text{ repetitions} = 108 \text{ runs}$$
5. **Marginal Balances (Satisfied Exactly):**
   - 3 selected tasks per domain ($3 \times 4 = 12$ tasks).
   - 4 selected tasks per complexity level ($4 \times 3 = 12$ tasks).
   - 36 selected runs per condition (Group A: 36, Group B: 36, Group C: 36).
6. **Pseudoreplication Prevention:**
   - The **task unit** is the independent paired experimental unit ($n=12$). Condition comparisons across the audit sample are aggregated to task-condition means ($\bar{x}_{i, c}$) or analyzed via Linear Mixed-Effects Models (LMM) with task ID as a random intercept:
     $$Y_{icr} = \beta_0 + \beta_c \text{Condition}_c + u_i + \epsilon_{icr}, \quad u_i \sim \mathcal{N}(0, \sigma_u^2)$$

### 6.3 Disambiguation of Human Consensus Procedures
1. **Human Inter-Rater Reliability ($S_1$ vs. $S_2$):**
   - Evaluated across the two independent human auditors on all 108 runs using **ordinal Krippendorff's alpha ($\alpha_{\text{ord}}$)**:
     $$\alpha_{\text{ord}} = 1 - \frac{D_o}{D_e}$$
   - **Acceptance Gate:** $\alpha_{\text{ord}} \ge 0.70$.
2. **Derivation of Human Consensus:**
   - **Adjudicated Discrete Ordinal Consensus ($S_{\text{consensus, ord}}$):**
     - If $S_1 = S_2$, $S_{\text{consensus, ord}} = S_1$.
     - If $|S_1 - S_2| = 0.25$, tie is resolved by the Senior Auditor selecting the discrete binding anchor.
     - If $|S_1 - S_2| > 0.25$, formal adjudication occurs where the Senior Auditor reviews justifications and assigns the binding discrete anchor.
   - **Continuous Mean Consensus ($S_{\text{consensus, cont}}$):**
     - Retains exact arithmetic average: $S_{\text{consensus, cont}} = \frac{S_1 + S_2}{2}$.
3. **LLM-versus-Human Agreement:**
   - Evaluated between $S_{\text{judge}}$ and **Adjudicated Discrete Consensus ($S_{\text{consensus, ord}}$)** using **linear-weighted Cohen's kappa ($\kappa_w \ge 0.65$)**.
   - Evaluated between $S_{\text{judge}}$ and **Continuous Mean Consensus ($S_{\text{consensus, cont}}$)** using **Spearman's $\rho$** and **Mean Absolute Error ($\text{MAE} \le 0.125$)**.

---

## 7. Database Compatibility & Field Mapping

Rigorous inspection confirms the exact storage mapping in `backend/models.py`.

### 7.1 Field Mapping Audit

| Metric | Entity Name | Table Name | Column Name | Type | Notes |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Wall-Clock Latency | `PerformanceMeasurement` | `performance_measurements` | `wall_clock_ms` | `Integer` | Native column |
| Total Prompt Tokens | `PerformanceMeasurement` | `performance_measurements` | `total_prompt_tokens` | `Integer` | Native column |
| Total Completion Tokens | `PerformanceMeasurement` | `performance_measurements` | `total_completion_tokens` | `Integer` | Native column |
| Total Cumulative Tokens | `PerformanceMeasurement` | `performance_measurements` | `total_tokens` | `Integer` | Native column |
| Constraint Compliance | `PerformanceMeasurement` | `performance_measurements` | `constraint_success` | `Boolean` | Native column |
| Constraint Rule Details | `PerformanceMeasurement` | `performance_measurements` | `constraint_details` | `JSONB` | Native column (Strictly constraint telemetry only) |
| Composite Quality Score | `PerformanceMeasurement` | `performance_measurements` | `rubric_quality_score` | `Float` | Native column |
| Factual Correctness | `PerformanceMeasurement` | `performance_measurements` | `rubric_correctness` | `Float` | Native column |
| Information Completeness | `PerformanceMeasurement` | `performance_measurements` | `rubric_completeness` | `Float` | Native column |
| Logical Coherence | `PerformanceMeasurement` | `performance_measurements` | `rubric_coherence` | `Float` | Native column |
| **Rubric Relevance** | `PerformanceMeasurement` | `performance_measurements` | `rubric_relevance` | `Float` | **Dedicated nullable column in planned Task 5.4 migration** |
| Evaluator Provenance | `PerformanceMeasurement` | `performance_measurements` | `evaluated_by` | `String(64)` | Native column |
| Execution Status | `ExperimentalRun` | `experimental_runs` | `status` | `String(32)` | Native column |
| Decision Understandability | `DecisionExplanation` | `decision_explanations` | `human_rated_understandability` | `Float` | Native column |

*Clarification on `rubric_relevance`:* During planning, zero database schema changes are made. In Task 5.4 implementation, an official Alembic migration will add `rubric_relevance` as a dedicated nullable `Float` column to `performance_measurements`. `constraint_details` is reserved strictly for programmatic rule-check data.

---

## 8. Implementation Dependency Plan (Tasks 5.1 – 5.7)

Upon formal authorization, Phase 5 proceeds in strict dependency order:
1. **Task 5.1: Deterministic Constraint Validator (`backend/evaluation/rules.py`):** Pure Python AST, regex, length bounds. Zero LLM dependencies.
2. **Task 5.2: LLM-as-a-Judge Module (`backend/evaluation/judge.py`):** Field-isolated prompt wrapper for local Ollama `qwen2.5:7b` (Temp=0.0, Seed=42, Context 4096).
3. **Task 5.3: Metrics & Tri-Objective Pareto Engine (`backend/evaluation/metrics.py`):** Tri-objective non-dominated sorting $(\max Q, \min T, \min C)$, baseline-normalized efficiency with calibration freezing, defect precision/recall handling, and operational failure reporting.
4. **Task 5.4: Database Schema Extension (Alembic Migration):** Adds `rubric_relevance` column and creates `task_evaluation_aggregates` table.
5. **Task 5.5: Evaluation API Endpoints (`backend/routes/evaluation.py`):** `POST /api/evaluation/runs/{run_id}/evaluate` and `GET /api/evaluation/tasks/{task_id}/summary`.
6. **Task 5.6: Double-Blind Human Audit CLI (`backend/evaluation/human_audit.py`):** 108-run sample exporter implementing exact seeded 1-per-cell selection, score ingestion, Krippendorff's alpha, and Cohen's kappa calculations.
7. **Task 5.7: Comprehensive Automated Test Suite (`backend/tests/test_evaluation_engine.py`):** Parametric verification of all metrics, zero-denominator edge cases, and database operations.
