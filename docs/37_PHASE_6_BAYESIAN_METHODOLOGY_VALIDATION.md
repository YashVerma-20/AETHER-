# Document 37: Phase 6.3A.1 Bayesian Methodology and Evidence Model Validation

## 1. Executive Summary

This document provides the definitive methodological and mathematical validation for **Experimental Condition C (AETHER: History-Informed Adaptive Selection)** in accordance with Phase 6.3A.1 requirements. It resolves key methodological uncertainties identified during the Phase 6.3A design review:
1. **Observation Unit & Cold-Start Counting**: Distinguishes raw execution replicates from distinct benchmark tasks, formally establishing a compound cold-start threshold rule ($N_{\text{tasks}} \ge 3$ and $N_{\text{runs}} \ge 5$).
2. **Historical Evidence Granularity**: Documents the exact schema capabilities of `HistoricalPerformanceRecord` and `historical_worker.py`, confirming evidence is modeled at the **topology level** rather than decomposed into unvalidated agent-level credit assignments.
3. **Bayesian Posterior Formulation**: Resolves method-of-moments failure modes (zero variance, negative parameters) by establishing a robust **pseudo-count Beta formulation** for bounded quality scores alongside exact conjugate Beta models for success and Log-Normal models for latency and token cost.
4. **Multi-Objective Decision Architecture**: Resolves collinear double-counting between quality ($Q$) and task success ($S$), labels linear utility weights and normalizers as provisional operational parameters, and establishes a **Pareto-Filtered Constrained Utility (PFCU)** selection strategy.
5. **Thompson Sampling Reproducibility**: Formulates strict random generator seed derivation, handling of multi-objective correlations, and deterministic tie-breaking.
6. **Calibration & Held-Out Isolation**: Details Protocol 1 frozen-snapshot isolation, eliminating order-dependent within-batch leakage and guaranteeing zero test-set contamination.

---

## 2. Validation of the Observation Unit

### 2.1 Taxonomy of Execution Entities

To eliminate ambiguity across empirical accounting, five distinct operational entities are defined:

| Entity | Definition | Relational Representation | Primary Identifier |
|---|---|---|---|
| **Distinct Benchmark Task** ($t$) | An immutable, authored task specification with fixed prompt, domain, complexity tier, and evaluation constraints. | `Task` model / `benchmark_catalog_v1.0.json` | `task_id` (UUID), `benchmark_id` (001–060) |
| **Experimental Run** ($r$) | A single execution replicate ($r \in \{1, 2, 3\}$) of task $t$ under condition $c$ using team $T_i$, yielding run telemetry and evaluation. | `ExperimentalRun` | `run_id` (UUID) |
| **Agent Execution** ($a$) | An individual agent node invocation within a run's sequential pipeline (e.g. Researcher execution). | `AgentExecutionRecord` | `agent_execution_id` (UUID) |
| **Team Execution** ($T$) | The complete orchestrated pipeline of agents executing together for run $r$. | Composite sequence of `AgentExecutionRecord`s | Run-level scope |
| **Candidate Topology Observation** ($o$) | An empirical evaluation outcome associated with a specific structural topology signature in a domain/complexity cell. | `HistoricalPerformanceRecord` entry | Composite key: `(category, complexity, topology_signature, protocol_origin)` |

### 2.2 Counting Repeated Executions vs. Distinct Tasks

Under the approved 3-repetition experimental design (`docs/05_RESEARCH_DESIGN.md` §3), each benchmark task is executed across 3 distinct replicates ($r \in \{1, 2, 3\}$) with varying random seeds:
- Each replicate generates an independent `ExperimentalRun` with its own `run_id`, wall-clock latency, token usage, and automated `EvaluationResult`.
- In `backend/evaluation/historical_worker.py`, Gate 7 prevents identical `run_id` duplication, but permits all 3 distinct replicates of a task to be appended to `source_run_ids`.
- Consequently, raw execution count is:
  $$N_{\text{runs}} = |\text{source\_run\_ids}| = \sum_{t \in \mathcal{T}_{\text{cell}}} R(t)$$
  where $R(t) \in \{1, 2, 3\}$ is the number of eligible replicates completed for task $t$.

### 2.3 Methodological Analysis of Cold-Start Threshold ($N < 5$)

The provisional design proposed $N < 5$ as the cold-start fallback threshold. If $N$ counts raw execution runs ($N_{\text{runs}}$):
- **Overfitting Failure Mode**: Two benchmark tasks executed 3 times each yield $N_{\text{runs}} = 6 \ge 5$. The selector would declare the cold start resolved and trust historical Bayesian posteriors after observing only **two distinct problem formulations**!
- **Decoding Noise vs. Generalization Variance**: Replicates of the same task share identical prompts, identical input texts, and identical constraints. Replicate variance reflects only LLM decoding stochasticity ($\tau = 0.2$), whereas cross-task variance reflects true domain generalization.

### 2.4 Formal Cold-Start Decision Rule

To guarantee statistical generalization before activating Bayesian Thompson sampling, the cold-start rule is formally defined as a **compound threshold**:

$$\text{Cold-Start State} = \text{TRUE} \iff \left( N_{\text{tasks}} < 3 \quad \lor \quad N_{\text{runs}} < 5 \right)$$

where:
- $N_{\text{tasks}} = |\text{distinct } \text{task\_id} \in \text{source\_run\_ids}|$
- $N_{\text{runs}} = |\text{source\_run\_ids}| = \text{sample\_count}$

**Strict Boolean Fallback Semantics**:
- Whenever $\text{ColdStart} == \text{TRUE}$, Bayesian selection is **completely bypassed** and the selector falls back to the approved Group B heuristic recommendation with `confidence_score = 0.0`.
- Bayesian selection activates **if and only if** both conditions are met: $N_{\text{tasks}} \ge 3 \land N_{\text{runs}} \ge 5$.

> [!NOTE]
> **Provisional Operational Status**: The threshold values $N_{\text{tasks}}^{\text{min}} = 3$ and $N_{\text{runs}}^{\text{min}} = 5$ are designated `PROVISIONAL_OPERATIONAL_PARAMETERS`. They are not frozen research constraints and remain configurable via application settings.

**Rationale**:
- Requiring $N_{\text{tasks}} \ge 3$ ensures the topology has demonstrated efficacy across at least 3 distinct prompt formulations within that domain and complexity tier, preventing single-task overfitting from repeated replicates.
- Requiring $N_{\text{runs}} \ge 5$ ensures sufficient empirical sample size to constrain posterior variance.

---

## 3. Historical Evidence Granularity & Structural Scope

### 3.1 Model Inspection: `HistoricalPerformanceRecord`

Inspection of `backend/models.py` (lines 245–275) and `backend/evaluation/historical_worker.py` reveals the exact relational schema:
- **Partition Primary Key**: `Index("ix_hist_cat_comp_topo_proto", "task_category", "complexity_level", "topology_signature", "protocol_origin", unique=True)`
- **Tracked Aggregate Metrics**:
  - `sample_count` (Integer)
  - `mean_quality_score`, `std_quality_score` (Float)
  - `mean_wall_clock_ms`, `std_wall_clock_ms` (Float)
  - `mean_tokens` (Float)
  - `success_rate` (Float, $[0.0, 100.0]$)
  - `source_run_ids` (JSONB list of UUID strings)

### 3.2 Granularity Mapping

| Level | Availability in Historical Store | Source & Mechanism |
|---|---|---|
| **Topology Level** | **Full (Authoritative)** | Indexed directly by `topology_signature` (e.g., `Analyst->Writer`, `Researcher->Analyst->Writer`). Captures complete team interactions. |
| **Domain & Complexity Level** | **Full (Authoritative)** | Partitioned by `task_category` (6 domains) and `complexity_level` (1, 2, 3). |
| **Team Level** | **Full (Identical to Topology)** | Pipeline teams are sequential linear graphs uniquely represented by `topology_signature`. |
| **Individual Agent Level** | **Unavailable in Historical Store** | `HistoricalPerformanceRecord` does NOT partition or track individual agent metrics ($Q_a, S_a$). Individual telemetry exists only in raw `AgentExecutionRecord`s. |

### 3.3 Credit Assignment & Cross-Topology Invariance

**Methodological Constraint**: Team performance in multi-agent pipelines is inherently non-linear and synergistic. For instance:
$$\text{Performance}(\text{Analyst} \to \text{Writer}) \neq \text{Performance}(\text{Analyst}) + \text{Performance}(\text{Writer})$$
Attempting to synthesize team scores by summing or averaging individual agent metrics introduces unvalidated, arbitrary credit-assignment assumptions. 

**Defensible Design Principle**:
1. Group C models performance **strictly at the topology level**, preserving end-to-end synergy, error propagation, and inter-agent communication overhead.
2. If evidence for a specific candidate topology is absent in a domain/complexity cell, the system does **not** synthesize a synthetic score from individual agents. Instead, it applies the **Hierarchical Partition Fallback**:
   $$\text{Cell }(D, C) \longrightarrow \text{Domain Baseline }(D, *) \longrightarrow \text{Global Topology Baseline }(*, *) \longrightarrow \text{Cold-Start Fallback}$$

---

## 4. Bayesian Models Validation & Parameterization

### 4.1 Task Success Rate ($S$) — Conjugate Beta-Binomial Model

Task success is binary: $S \in \{0, 1\}$, derived from metric $M_03$.
- **Likelihood**: $k \sim \text{Binomial}(n, \theta_S)$, where $k$ is the number of successful runs among $n$ eligible runs.
- **Conjugate Prior**: $\theta_S \sim \text{Beta}(\alpha_{0,S}, \beta_{0,S})$.
- **Prior Specification**: Uninformative Bayes-Laplace uniform prior:
  $$\alpha_{0,S} = 1.0, \quad \beta_{0,S} = 1.0$$
  *(Effective prior sample size $n_0 = 2$; prior mean $E[\theta_S] = 0.50$)*.
- **Posterior Update**:
  $$\alpha_S = \alpha_{0,S} + k = 1.0 + k$$
  $$\beta_S = \beta_{0,S} + (n - k) = 1.0 + (n - k)$$
- **Properties**:
  - Small sample ($n=1, k=1 \implies \text{Beta}(2, 1)$, mean 0.67): completely stable.
  - Zero-variance ($k=0$ or $k=n$): shape parameters remain strictly positive ($\ge 1.0$).
  - Sampling: $\tilde{S} \sim \text{Beta}(\alpha_S, \beta_S) \in [0, 1]$.

### 4.2 Output Quality Score ($Q$) — Pseudo-Count Beta Model

Output quality $Q \in [0.0, 1.0]$ is bounded and continuous (derived from weighted discrete rubric anchors).

#### Critical Vulnerability of Method-of-Moments Estimation
The preliminary design proposed fitting a Beta distribution via the sample mean $\bar{Q}$ and sample variance $s_Q^2$:
$$\nu = \frac{\bar{Q}(1 - \bar{Q})}{s_Q^2} - 1, \quad \alpha = \bar{Q}\nu, \quad \beta = (1 - \bar{Q})\nu$$
This formulation suffers from catastrophic failure modes:
1. **Zero Variance ($s_Q^2 = 0$)**: When all observed runs receive identical scores (common in small batches, e.g. two scores of $0.75$), division by zero crashes the calculation.
2. **Small-Sample Variance Exceeding Maximum ($s_Q^2 \ge \bar{Q}(1 - \bar{Q})$)**: Yields $\nu \le 0$, producing negative shape parameters $\alpha, \beta \le 0$, which are mathematically undefined.
3. **Boundary Collapse ($\bar{Q} \in \{0, 1\}$)**: Numerator becomes zero, causing collapse.

#### Generalized Quasi-Bayesian Fractional Pseudo-Count Formulation
> [!NOTE]
> **Methodological Classification**: This model is a **generalized quasi-Bayesian fractional pseudo-count approximation** (quasi-likelihood effective sample size heuristic), NOT an exact conjugate Bayesian update for continuous variables. It operates on stored aggregate statistics ($n = \text{sample\_count}$, $\bar{Q} = \text{mean\_quality\_score}$) rather than individual raw observations.

To guarantee stability across all sample sizes and variance conditions without ad-hoc clamping, $Q$ is modeled via this fractional pseudo-count formulation:
- **Prior**: $\theta_Q \sim \text{Beta}(\alpha_{0,Q}, \beta_{0,Q})$ with weakly informative parameters:
  $$\alpha_{0,Q} = 2.0, \quad \beta_{0,Q} = 2.0$$
  *(Prior mean $E[\theta_Q] = 0.50$, effective prior weight $n_{0,Q} = 4$, prior variance $0.05$)*.
- **Update Rule**: Treating each continuous quality score $Q_i \in [0.0, 1.0]$ as an effective Bernoulli fractional success:
  $$\alpha_Q = \alpha_{0,Q} + n \cdot \bar{Q} = 2.0 + n \cdot \bar{Q}$$
  $$\beta_Q = \beta_{0,Q} + n \cdot (1 - \bar{Q}) = 2.0 + n \cdot (1 - \bar{Q})$$
- **Mathematical Properties & Limitations**:
  - Requires **zero division by sample variance** ($s_Q^2$ is not in the denominator).
  - Shape parameters are strictly positive: $\alpha_Q \ge 2.0$, $\beta_Q \ge 2.0$ for all $n \ge 0$.
  - When $n = 0$: reverts smoothly to prior $\text{Beta}(2, 2)$ centered at $0.50$.
  - Gracefully handles boundary scores ($0.0$ and $1.0$).
  - **Limitation**: Assumes dispersion is tied to the binomial variance $\frac{\bar{Q}(1-\bar{Q})}{n+4}$; does not model empirical sample variance $s_Q^2$ independently. As analyzed in Document 38 §3, this is an approved pragmatic engineering compromise.

### 4.3 Latency ($T$) and Token Consumption ($C$) — Exact Log-Normal Formulation

Latency ($T > 0$ ms) and token count ($C > 0$) are strictly positive, right-skewed resource costs following $X \sim \text{LogNormal}(\mu_{\ln}, \sigma_{\ln}^2)$.
- **Exact Moment-Matching Transformations**:
  $$\sigma_{\ln} = \sqrt{\ln\left(1 + \left(\frac{s}{\bar{x}}\right)^2\right)} = \sqrt{\ln(1 + CV^2)}$$
  $$\mu_{\ln} = \ln(\bar{x}) - \frac{\sigma_{\ln}^2}{2}$$
- **Schema Reality (Latency vs. Tokens)**:
  - Latency ($T$): Evaluated directly from stored `mean_wall_clock_ms` and `std_wall_clock_ms`.
  - Tokens ($C$): Stored aggregate `mean_tokens` exists, but `std_tokens` is **absent from schema**. Selector assumes provisional prior $CV_C = 0.20 \implies \sigma_{\ln, C} = \sqrt{\ln(1 + 0.04)} \approx 0.198$.
- **Edge Cases & Variance Floor**:
  - When $n=1$, sample standard deviation is undefined; uses $CV_{\text{default}} = 0.20$.
  - When $s_T = 0.0$, selector enforces provisional variance floor $\sigma_{\text{floor}} = 0.10 \implies \sigma_{\ln, \text{eff}} = \max(\sigma_{\ln}, 0.10)$.
  - Thompson Sampling draws the posterior population mean $\tilde{\mu}_{\ln} \sim \mathcal{N}(\mu_{\ln}, \sigma_{\ln}^2/n)$ and maps $\tilde{X} = \exp(\tilde{\mu}_{\ln} + \sigma_{\ln}^2/2)$, optimizing expected policy utility. Uses stored aggregates ($\bar{T}, s_T, \bar{C}$) rather than raw telemetry.

---

## 5. Multi-Objective Selection & Utility Formulation

### 5.1 Analysis of Proposed Linear Utility

Document 36 proposed:
$$U(T_i) = 0.40 \tilde{Q} + 0.30 \tilde{S} - 0.15 \left(\frac{\tilde{T}}{T_{\text{norm}}}\right) - 0.15 \left(\frac{\tilde{C}}{C_{\text{norm}}}\right)$$
with normalizers $T_{\text{norm}} = 45,000$ ms and $C_{\text{norm}} = 2,500$ tokens.

#### Methodological Findings:
1. **Unapproved Constants**: The weights $(0.40, 0.30, 0.15, 0.15)$ and normalizers are **provisional engineering parameters**, NOT approved research constants in `docs/05_RESEARCH_DESIGN.md`. They must be labeled `PROVISIONAL_OPERATIONAL_PARAMETERS` and remain configurable.
2. **Collinear Double-Counting between Quality and Success**:
   In `backend/evaluation/synthesizer.py`, metric $M_03$ ($S_{\text{task}}$) is defined as:
   $$S_{\text{task}} = 1 \iff C_{\text{rules}} = 1.0 \quad \text{AND} \quad Q_{\text{out}} \ge 0.50$$
   Therefore, $S_{\text{task}}$ inherently embeds $Q_{\text{out}}$. Rewarding both $+0.40 Q$ and $+0.30 S$ double-counts quality: once on the continuous scale, and once as the binary hurdle $Q \ge 0.50$.
   *However*, $S_{\text{task}}$ also incorporates deterministic constraint compliance ($C_{\text{rules}}$). A high-quality response that violates a hard negative constraint (e.g., contains a forbidden keyword) has $Q = 0.90$ but $S = 0$.

### 5.2 Comparative Analysis of Selection Strategies

```
Strategy 1: Weighted Linear Utility
[ Quality Q ] ──(+)──> ( Weights: w_q, w_s, w_t, w_c ) ──> Scalar Score U ──> Argmax
[ Success S ] ──(+)──> 
[ Latency T ] ──(-)──> 
[ Tokens  C ] ──(-)──> 
Drawback: Arbitrary weights; vulnerable to scale distortion and double-counting.

Strategy 2: Pure Pareto Frontier
[ (Q, S, -T, -C) ] ──> Identify Non-Dominated Set ──> Ties cannot be broken!
Drawback: Under-determines selection when multiple topologies are Pareto-optimal.

Strategy 3: Pareto-Filtered Constrained Utility (PFCU) [RECOMMENDED]
[ Candidate Topologies ] 
          │
          ▼
[ Feasibility & Capability Gate ]  (Must possess required capabilities; Writer guarantee)
          │
          ▼
[ Pareto Frontier Filter ]         (Prune candidates strictly dominated across Q, S, -T, -C)
          │
          ▼
[ Constrained Utility Ranking ]    (Rank remaining non-dominated candidates via penalized utility)
          │
          ▼
[ Selected Topology ]
```

### 5.3 Recommended Strategy: Pareto-Filtered Constrained Utility (PFCU)

The hybrid **PFCU** strategy is recommended because:
1. **Pareto Filter**: Guarantees that no candidate is chosen if another candidate exists that is simultaneously higher quality, higher success, faster, and cheaper.
2. **Constrained Utility Tie-Breaker**: Uses utility to select among the non-dominated set without relying on arbitrary cross-scale equivalence.
3. **Decoupled Objective Separation**:
   - **Reward Vector**: $\mathbf{R} = (\tilde{Q}, \tilde{S})$ (to maximize).
   - **Cost Vector**: $\mathbf{C} = (\tilde{T}, \tilde{C})$ (to minimize).
   - Success $S$ acts primarily as an **expected reliability hurdle**: candidates with posterior success probability $P(\tilde{S} \ge 0.50) < 0.50$ are penalized.

---

## 6. Thompson Sampling Implementation & Reproducibility

### 6.1 Sampling Procedure

For each eligible candidate topology $T_i \in \mathcal{T}_{\text{eligible}}$:
1. Draw $\tilde{Q}_i \sim \text{Beta}(\alpha_{Q,i}, \beta_{Q,i})$
2. Draw $\tilde{S}_i \sim \text{Beta}(\alpha_{S,i}, \beta_{S,i})$
3. Draw $\tilde{Y}_{T,i} \sim \mathcal{N}(\mu_{T,i}, \sigma_{T,i}^2) \implies \tilde{T}_i = \exp(\tilde{Y}_{T,i})$
4. Draw $\tilde{Y}_{C,i} \sim \mathcal{N}(\mu_{C,i}, \sigma_{C,i}^2) \implies \tilde{C}_i = \exp(\tilde{Y}_{C,i})$
5. Construct sample vector $\mathbf{v}_i = (\tilde{Q}_i, \tilde{S}_i, \tilde{T}_i, \tilde{C}_i)$

### 6.2 Deterministic Random Seed Derivation

To guarantee 100% bit-for-bit reproducibility of selection decisions across replays:
- A local, isolated random number generator instance must be created per selection call:
  ```python
  import numpy as np
  rng = np.random.default_rng(seed)
  ```
- **Seed Derivation Rule**:
  $$\text{seed} = \left( \text{CRC32}(\text{task\_id.bytes} + \text{condition\_id.encode()} + \text{run\_number.to\_bytes()}) \right) \pmod{2^{31} - 1}$$
- The exact integer `random_seed` must be persisted in `DecisionExplanation.decision_factors["random_seed"]`.

### 6.3 Objective Correlations

In empirical LLM execution, token count and wall-clock latency are strongly positively correlated ($\rho > 0.85$). Independent univariate draws treat them as orthogonal, which slightly overestimates joint cost dispersion. 
- *Methodological Decision*: For Phase 6.3, independent draws are accepted because both are cost penalties in the same direction (-T, -C). A bivariate log-normal model adds mathematical complexity without altering the Pareto frontier ordering.

---

## 7. Calibration and Held-Out Isolation

### 7.1 Dataset Partitioning & Leakage Prevention

```
┌───────────────────────────────────────────────────────────────────────────────┐
│                           BENCHMARK CATALOG (60 Tasks)                        │
└──────────────────────────────────────┬────────────────────────────────────────┘
                                       │
            ┌──────────────────────────┴──────────────────────────┐
            ▼                                                     ▼
┌───────────────────────────────┐             ┌────────────────────────────────┐
│   CALIBRATION SPLIT (40)      │             │     HELD-OUT SPLIT (20)        │
│   (Tasks 001 - 040)           │             │     (Tasks 041 - 060)          │
└───────────────┬───────────────┘             └────────────────┬───────────────┘
                │                                              │
                ▼                                              │
┌───────────────────────────────┐                              │
│   Calibration Execution Runs  │                              │
│   (Group C Runs 1, 2, 3)      │                              │
└───────────────┬───────────────┘                              │
                │                                              │
                ▼                                              │
┌───────────────────────────────┐                              │
│   Historical Worker (7 Gates) │                              │
│   protocol_origin='CALIBRATION│                              │
└───────────────┬───────────────┘                              │
                │                                              │
                ▼                                              │
┌───────────────────────────────┐                              │
│  FROZEN HISTORICAL STORE      │                              │
│  (historical_performance_rec) │                              │
└───────────────┬───────────────┘                              │
                │                                              │
                │  Reads Historical Evidence (Protocol 1)      │
                └─────────────────────────────┬────────────────┘
                                              ▼
                              ┌────────────────────────────────┐
                              │  Group C Adaptive Selection    │
                              │  (Held-Out Evaluation)         │
                              └────────────────┬───────────────┘
                                              │
                                              ▼
                              ┌────────────────────────────────┐
                              │  Held-Out Execution & Eval     │
                              │  (Gate 2 STRICTLY REJECTS      │
                              │   updates to Historical Store) │
                              └────────────────────────────────┘
```

### 7.2 Protocol 1 vs. Protocol 2 Execution Modes

1. **Protocol 1 (Frozen-Calibration Benchmark Evaluation — Approved Primary Contribution)**:
   - Phase A: Calibration tasks ($t \in 1..40$) are executed.
   - Phase B: `historical_worker` processes eligible calibration runs into `HistoricalPerformanceRecord` with `protocol_origin = "CALIBRATION"`.
   - Phase C: Historical store is **FROZEN**.
   - Phase D: Held-out tasks ($t \in 41..60$) are executed under Group C, querying the frozen calibration experience. Gate 2 permanently prevents held-out runs from writing to `HistoricalPerformanceRecord`.
   - **Guarantees**: Zero data leakage, zero order-dependent drift during evaluation.
2. **Within-Calibration Cold-Start Bootstrapping**:
   - When the first calibration tasks are executed, the historical store is empty ($N=0$).
   - The selector triggers the compound cold-start fallback ($N_{\text{tasks}} < 3 \lor N_{\text{runs}} < 5$), cleanly delegating to the Group B heuristic recommendation.
   - As calibration progresses, cells accumulate evidence and organically transition from heuristic fallback to Bayesian adaptive selection.

---

## 8. Summary of Methodological Decisions

| Area | Preliminary Design (Doc 36) | Validated Revision (Doc 37) | Research Justification |
|---|---|---|---|
| **Cold-Start Threshold** | $N_{\text{runs}} < 5$ | Compound: $N_{\text{tasks}} < 3 \lor N_{\text{runs}} < 5$ | Prevents single-task overfitting from repeated replicates. |
| **Evidence Level** | Assumed hybrid agent/team | Strictly Topology-Level | Avoids unvalidated credit-assignment heuristics; captures real synergy. |
| **Quality Distribution** | Continuous Beta via Method of Moments | Fractional Pseudo-Count Beta ($\alpha = 2 + n\bar{Q}, \beta = 2 + n(1-\bar{Q})$) | Eliminates zero-variance division crashes and negative shape parameters. |
| **Multi-Objective Strategy** | Weighted Scalar Utility | Pareto-Filtered Constrained Utility (PFCU) | Prevents selection of dominated topologies; decouples rewards from costs. |
| **Utility Weights & Scalers** | Implied frozen | Labeled `PROVISIONAL_OPERATIONAL_PARAMETERS` | Research specs define objectives, not frozen scalar weights. |
| **Random Seed** | Pass-through integer | Deterministically derived per $(t, c, r)$ triple | Guarantees bit-for-bit replay reproducibility. |
| **Held-Out Isolation** | Gate 2 stated | Protocol 1 Frozen Snapshot formally specified | Guarantees zero leakage across experimental splits. |

