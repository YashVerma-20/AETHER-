# Document 36: Phase 6.3A Group C History-Informed Adaptive Selector Design

## 1. Executive Summary & Architecture Overview

This document establishes the comprehensive technical and methodological specification for **Experimental Condition C (AETHER: History-Informed Adaptive Selection)** in AETHER.

Group C represents the core research contribution of the AETHER framework: dynamic, performance-aware, explainable multi-agent team selection informed by empirical historical evidence. Under the approved research design (`docs/05_RESEARCH_DESIGN.md` §3 H2/H5 and §6), Group C selects agent teams and collaboration topologies by retrieving verified historical execution records, modeling performance uncertainty via Bayesian posterior sampling (Thompson Sampling), and optimizing multi-objective trade-offs across task success, output quality, latency, and token cost.

### Core Architectural Components:
```
                                 [ TaskAnalysisResult ]
                                           │
                                           ▼
                            [ Group C Adaptive Selector ]
                                           │
             ┌─────────────────────────────┴─────────────────────────────┐
             ▼                                                           ▼
 [ Candidate Topology Generator ]                            [ Historical Evidence Store ]
 (AgentCapabilityRegistry queries)                          (HistoricalPerformanceRecord)
             │                                                           │
             │                                         [ 7-Gate Eligibility Filter ]
             │                                         (Calibration-Only, Protocol 1)
             │                                                           │
             └─────────────────────────────┬─────────────────────────────┘
                                           ▼
                            [ Cold-Start Evaluator ]
                            (Checks N >= 5 Threshold)
                                  /         \
                      N < 5 (True)           N >= 5 (False)
                            /                     \
                           ▼                       ▼
            [ Group B Rule Fallback ]   [ Bayesian Posterior Sampling ]
            (HeuristicTeamSelector)     (Thompson Sampling on S, Q, T, C)
                           │                       │
                           └───────────────┬───────┘
                                           ▼
                            [ Multi-Objective Ranking ]
                            (Pareto Dominance & Utility)
                                           │
                                           ▼
                            [ Compatibility & Safety Gate ]
                            (Writer guarantee & Gap audit)
                                           │
                                           ▼
                             [ AdaptiveSelectionResult ]
                             (Full Explainability Trace)
```

---

## 2. Historical Evidence Eligibility & Gating Protocol

To guarantee experimental validity and eliminate empirical contamination, Group C selection decisions are strictly restricted to verified historical evidence satisfying the Seven Mandatory Eligibility Gates (`backend/evaluation/historical_worker.py`):

### 2.1 Seven Eligibility Gates (Mandatory Invariants)
1. **Gate 1 (Condition Group C)**: Source runs must have executed under `condition_id == "GROUP_C"`. Non-adaptive runs (Group A baseline, Group B heuristic, or custom executions) cannot shift Group C selection distributions.
2. **Gate 2 (Protocol Split Calibration)**: Source tasks must belong strictly to the calibration dataset partition (`task.protocol_split == "CALIBRATION"`). **Held-out tasks (`HELD_OUT`) are permanently barred from the historical store.**
3. **Gate 3 (Automated Evaluator Provenance)**: Records must originate from the authoritative server-side `AUTOMATED` evaluator (`evaluator_type == "AUTOMATED"`). Human and adjudicated scores are excluded to prevent subjective reviewer drift from altering selection priors.
4. **Gate 4 (Execution & Verification Status)**: Source runs must have completed successfully (`run.status == "COMPLETED"`, `eval.status == "SUCCESS"`, `task_success in (True, False)`). Capturing completed task failures ensures zero survivorship bias in success rate modeling.
5. **Gate 5 (Complete Telemetry)**: All operational metrics must be non-null and valid: monotonic elapsed duration $T_{\text{wall}} > 0$, token consumption $C_{\text{token}} \ge 0$, and rubric quality score $0.0 \le Q \le 1.0$.
6. **Gate 6 (Authoritative Topology Reference)**: The source run must possess a valid foreign key to an authoritative `TeamSelectionDecision` defining the executed `topology_signature`.
7. **Gate 7 (Duplicate Prevention)**: The source `run_id` must be unique and not previously incorporated into `HistoricalPerformanceRecord.source_run_ids`.

### 2.2 Dual-Phase Protocol: Calibration vs. Held-Out Isolation

As established in `docs/38_PHASE_6_CALIBRATION_PROTOCOL_AND_BAYESIAN_CORRECTIONS.md` §2, Group C operates under two strictly distinct evidence regimes to prevent future-information leakage and test-set contamination:

#### Phase A: Calibration Phase (Chronological Prequential Protocol)
- **Deterministic Task Order**: Calibration tasks are sequenced strictly by canonical identifier: $\mathcal{O}_{\text{cal}} = (t_1, t_2, \dots, t_{40})$.
- **Intra-Task Replicate Isolation**: All 3 replicates ($r_1, r_2, r_3$) of task $t_k$ query the exact same historical snapshot $\mathcal{S}_{k-1}$ consolidated prior to task $t_k$'s execution. Replicate $r_1$ cannot leak its outcome to $r_2$ or $r_3$.
- **Current & Future Task Exclusion**: Outcomes of task $t_k$ and future tasks $t_{m} (m > k)$ are strictly invisible to task $t_k$.
- **Initial Task Bootstrapping**: For task $t_1$, $\mathcal{S}_0 = \emptyset$. ColdStart is identically TRUE; selection falls back to Group B heuristic rules.

#### Phase B: Held-Out Phase (Protocol 1 Frozen Snapshot Protocol)
- **Immutable Snapshot Freezing**: Upon completing all 40 calibration tasks, historical memory is frozen at snapshot $\mathcal{S}_{\text{frozen}} = \mathcal{S}_{40}$.
- **Strict Read-Only Access**: All 20 held-out tasks ($t_{41} \dots t_{60}$) query $\mathcal{S}_{\text{frozen}}$ exclusively.
- **Zero Test-Set Feedback**: Held-out run outcomes are permanently blocked by Gate 2 from updating `HistoricalPerformanceRecord`. Held-out selections are strictly order-independent.

### 2.3 Historical Evidence Retrieval Query
When analyzing task $t$ with domain $D$ and complexity level $L$, Group C queries the database:
```sql
SELECT * FROM historical_performance_records
WHERE protocol_origin = 'CALIBRATION'
  AND task_category = :domain
  AND complexity_level = :complexity_level
  AND topology_signature IN (:candidate_topology_signatures);
```
- **Zero Held-Out Access**: Held-out outcomes are never queried, cached, or referenced.
- **Relational Partitioning**: Partitions are indexed by `(task_category, complexity_level, topology_signature, protocol_origin)` under a unique composite index.

---

## 3. Bayesian Selection Methodology

### 3.1 Applicability of Thompson Sampling
Thompson Sampling (posterior sampling) is an optimal exploration-exploitation heuristic that selects an arm according to its probability of being optimal. In AETHER:
- Each **arm** is a candidate collaboration topology $T_i$ (e.g. `{Analyst -> Writer}`, `{Researcher -> Analyst -> Writer}`).
- The performance of each arm is multi-dimensional: Success ($S$), Quality ($Q$), Latency ($T$), and Tokens ($C$).

### 3.2 Prior and Posterior Distributions

#### 1. Task Success Rate ($S \in \{0, 1\}$) — Exact Conjugate Beta Model
- **Likelihood**: Binomial $k \sim \text{Binomial}(n, \theta_S)$.
- **Prior**: $\theta_S \sim \text{Beta}(\alpha_{0,S}, \beta_{0,S})$ where $\alpha_{0,S} = 1.0, \beta_{0,S} = 1.0$ (uninformative uniform Laplace prior; prior mean 0.50).
- **Posterior**: Given $k$ observed successes out of $n$ eligible runs:
  $$\alpha_S = \alpha_{0,S} + k = 1.0 + k, \quad \beta_S = \beta_{0,S} + (n - k) = 1.0 + (n - k)$$
- **Posterior Sample**: $\tilde{S}_i \sim \text{Beta}(\alpha_S, \beta_S) \in [0.0, 1.0]$.
- **Properties**: Exact conjugate Bayesian update; stable for all $n \ge 0$ and zero-variance outcomes.

#### 2. Quality Score ($Q \in [0.0, 1.0]$) — Generalized Quasi-Bayesian Pseudo-Count Model
> [!NOTE]
> **Methodological Classification**: As documented in Document 38 §3, this update is a **generalized quasi-Bayesian fractional pseudo-count approximation**, NOT an exact conjugate Bayesian update for continuous variables. It operates on stored aggregate statistics ($n = \text{sample\_count}$, $\bar{Q} = \text{mean\_quality\_score}$) rather than raw scores.
- **Prior**: $\theta_Q \sim \text{Beta}(\alpha_{0,Q}=2.0, \beta_{0,Q}=2.0)$ (weakly informative prior centered at 0.50 with effective sample weight $n_{0,Q} = 4$).
- **Update Rule**:
  $$\alpha_Q = \alpha_{0,Q} + n \cdot \bar{Q} = 2.0 + n \cdot \bar{Q}$$
  $$\beta_Q = \beta_{0,Q} + n \cdot (1 - \bar{Q}) = 2.0 + n \cdot (1 - \bar{Q})$$
- **Posterior Sample**: $\tilde{Q}_i \sim \text{Beta}(\alpha_Q, \beta_Q) \in [0.0, 1.0]$.
- **Guarantees**: Requires zero division by sample variance; shape parameters remain strictly positive ($\alpha_Q \ge 2.0, \beta_Q \ge 2.0$); gracefully handles boundary scores ($0.0$ and $1.0$).

#### 3. Wall-Clock Latency ($T_{\text{wall}} > 0$) & Token Cost ($C_{\text{token}} > 0$) — Exact Log-Normal Parameterization
As mathematically audited in `docs/39_PHASE_6_STATISTICAL_PARAMETERIZATION_AND_FALLBACK_AUDIT.md` §2, positive continuous resource costs follow $X \sim \text{LogNormal}(\mu_{\ln}, \sigma_{\ln}^2)$.

- **Exact Moment-Matching Transformations**:
  $$\sigma_{\ln} = \sqrt{\ln\left(1 + \left(\frac{s}{\bar{x}}\right)^2\right)} = \sqrt{\ln(1 + CV^2)}$$
  $$\mu_{\ln} = \ln(\bar{x}) - \frac{\sigma_{\ln}^2}{2}$$
- **Schema Reality (Latency vs. Tokens)**:
  - **Latency ($T$)**: Database stores both arithmetic mean $\bar{x}_T = \text{mean\_wall\_clock\_ms}$ and sample standard deviation $s_T = \text{std\_wall\_clock\_ms}$. Parameters $\mu_{\ln, T}$ and $\sigma_{\ln, T}$ are calculated directly.
  - **Tokens ($C$)**: `HistoricalPerformanceRecord` stores `mean_tokens` but **lacks `std_tokens`**. The selector assumes a provisional coefficient of variation prior:
    $$CV_C = 0.20 \implies \sigma_{\ln, C} = \sqrt{\ln(1 + 0.20^2)} \approx 0.198, \quad \mu_{\ln, C} = \ln(\bar{x}_C) - \frac{\sigma_{\ln, C}^2}{2}$$
- **Operational Edge Cases & Provisional Floors**:
  - **Single Observation ($n=1$)**: $s_T$ is undefined; selector applies $CV_{\text{default}} = 0.20 \implies \sigma_{\ln} \approx 0.198$.
  - **Zero Variance ($s_T = 0.0$)**: Selector enforces the provisional variance floor $\sigma_{\text{floor}} = 0.10 \implies \sigma_{\ln, \text{eff}} = \max(\sigma_{\ln}, 0.10)$.
  - **Posterior Sampling**: Group C samples the **posterior population mean** $\tilde{\mu}_{\ln} \sim \mathcal{N}(\mu_{\ln}, \sigma_{\ln}^2 / n)$, yielding sampled arm expectation:
    $$\tilde{X} = \exp\left(\tilde{\mu}_{\ln} + \frac{\sigma_{\ln}^2}{2}\right)$$
    guaranteeing that sampled values reflect the expected cost under Bayesian decision theory.

### 3.3 Random Seed and Provenance
- Thompson Sampling draws random samples from the posterior distributions.
- **Reproducibility Guarantee**: The pseudo-random generator is instantiated locally per selection request via `numpy.random.default_rng(numpy.random.PCG64(seed))`.
- **Deterministic Seed Derivation Rule**:
  $$\text{seed} = \left( \text{CRC32}(\text{task\_id.bytes} + \text{condition\_id.encode()} + \text{run\_number.to\_bytes()}) \right) \pmod{2^{31} - 1}$$
- **Deterministic Replay Requirement**: Candidate topologies must be sorted lexicographically by `topology_signature` prior to sampling to prevent hash-iteration drift. Provenance metadata (seed, PRNG algorithm, model versions, candidate ordering, and snapshot IDs) are recorded in `DecisionExplanation.decision_factors`. Dedicated integration tests are required before certifying bit-for-bit equivalence.

---

## 4. Multi-Objective Decision Strategy & Utility Function

### 4.1 Cost vs. Reward Asymmetry & Collinearity Analysis
In multi-agent optimization, metrics exhibit distinct roles:
- **Reward Objectives (Maximize)**: Output Quality ($Q$) and Task Success ($S$).
- **Cost Objectives (Minimize)**: Latency ($T$) and Token Count ($C$).

#### Collinearity Notice: Quality vs. Success
In `backend/evaluation/synthesizer.py`, metric $M_03$ ($S_{\text{task}}$) is defined as:
$$S_{\text{task}} = 1 \iff C_{\text{rules}} = 1.0 \quad \text{AND} \quad Q_{\text{out}} \ge 0.50$$
Because $S_{\text{task}}$ embeds $Q_{\text{out}}$, linearly adding both $+w_q Q$ and $+w_s S$ double-counts quality. However, $S_{\text{task}}$ also serves as an indispensable gate for hard deterministic constraint compliance ($C_{\text{rules}}$). A response with high quality ($Q = 0.90$) that violates a forbidden constraint receives $S = 0$. Therefore, in the decision engine, $S$ acts primarily as an **expected reliability threshold**, while $Q$ measures substantive excellence.

### 4.2 Composite Utility Formulation (Provisional Operational Parameters)
Group C evaluates candidate topologies using a penalized scalar utility function:

$$U(T_i) = w_q \cdot \tilde{Q}_i + w_s \cdot \tilde{S}_i - w_t \cdot \left(\frac{\tilde{T}_i}{T_{\text{norm}}}\right) - w_c \cdot \left(\frac{\tilde{C}_i}{C_{\text{norm}}}\right)$$

> [!IMPORTANT]
> **Provisional Parameter Notice**: The weights and normalizers below are engineering parameters designated `PROVISIONAL_OPERATIONAL_PARAMETERS`. They are not frozen research constraints from Documents 12–18 and remain tunable during Phase 6 calibration:
> - $w_q = 0.40$ (Quality weight)
> - $w_s = 0.30$ (Task success reliability weight)
> - $w_t = 0.15$ (Latency penalty weight)
> - $w_c = 0.15$ (Token consumption penalty weight)
> - $T_{\text{norm}} = 45,000\text{ ms}$ (Operational latency scale)
> - $C_{\text{norm}} = 2,500\text{ tokens}$ (Operational token scale)

### 4.3 Pareto-Filtered Constrained Utility (PFCU) Selection Strategy
To prevent selecting suboptimal arms, Group C employs the hybrid **Pareto-Filtered Constrained Utility (PFCU)** strategy (audited in Documents 37–39):
1. **Stage 1 (Capability Feasibility Gate)**:
   - Candidates are queried and sorted lexicographically by `topology_signature`.
   - Each candidate is evaluated against required task capabilities, agent availability in registry, sequential compatibility, and the sequential Writer guarantee.
   - **Capability-Safe Fallback to Group B**: If all candidate topologies in Group C are infeasible:
     * Group C delegates team selection strictly to **Group B (`HeuristicTeamSelector.select_team()`)**. It does NOT silently substitute Group A.
     * The recommended Group B team is re-verified against task capabilities. If Group B provides a valid feasible team, it is returned with `status = "FALLBACK_APPLIED"` and `confidence = 0.0`.
     * If Group B ALSO fails to provide a feasible team (e.g. task requires an unsupported capability), the selector aborts execution and returns an explicit structured failure:
       `status = "INFEASIBLE_TASK"`, `has_unresolved_gaps = True`, `coverage_ratio < 1.0`, `selected_team = []`.
2. **Stage 2 (Bayesian Posterior Sampling)**:
   - For all feasible candidates $T_i \in \mathcal{F}$, draw sample vector $\tilde{\mathbf{v}}_i = (\tilde{Q}_i, \tilde{S}_i, \tilde{T}_i, \tilde{C}_i)$ using local `numpy.random.PCG64` initialized with the deterministic seed.
3. **Stage 3 (Sample-Level Pareto Dominance Filter)**:
   - Pareto dominance is evaluated across the **drawn sample vectors** $\tilde{\mathbf{v}}_i$:
     $$\text{Maximize } (\tilde{Q}_i, \tilde{S}_i), \quad \text{Minimize } (\tilde{T}_i, \tilde{C}_i)$$
   - Candidate $A$ strictly dominates $B$ iff:
     $$\tilde{Q}_A \ge \tilde{Q}_B \land \tilde{S}_A \ge \tilde{S}_B \land \tilde{T}_A \le \tilde{T}_B \land \tilde{C}_A \le \tilde{C}_B$$
     with at least one strict inequality.
   - Exclude strictly dominated candidates, forming non-dominated frontier $\mathcal{P}$. In a finite partially ordered set, $|\mathcal{P}| \ge 1$.
4. **Stage 4 (Constrained Utility Selection)**:
   - Among the non-dominated Pareto frontier $\mathcal{P}$, compute penalized utility $U(T_i)$ and select $T^* = \arg\max_{T_i \in \mathcal{P}} U(T_i)$. If $|\mathcal{P}| = 1$, that candidate is chosen directly.
5. **Stage 5 (Deterministic Tie-Breaking)**:
   - If multiple candidates share identical maximum utility (within $10^{-6}$ epsilon), ties are broken deterministically:
     1. Higher $\tilde{Q}$
     2. Lower $\tilde{T}$
     3. Lower $\tilde{C}$
     4. Lexicographically smaller `topology_signature` string.

---

## 5. Cold-Start Protocol & Hierarchical Fallback Governance

### 5.1 The Compound Threshold Rule & Strict Boolean Semantics
As established in `docs/37_PHASE_6_BAYESIAN_METHODOLOGY_VALIDATION.md` and `docs/38_PHASE_6_CALIBRATION_PROTOCOL_AND_BAYESIAN_CORRECTIONS.md`, counting raw execution runs alone risks declaring cold start resolved after seeing 3 replicates of only 1 or 2 benchmark tasks, leading to severe single-task overfitting. To guarantee statistical task-generalization:

$$\text{ColdStart} = \text{TRUE} \iff \left( N_{\text{tasks}} < 3 \quad \lor \quad N_{\text{runs}} < 5 \right)$$

- **Strict Fallback Guarantee**: Whenever $\text{ColdStart} == \text{TRUE}$, Bayesian selection is **completely bypassed**. The selector invokes `HeuristicTeamSelector.select_team(task_analysis)` (Group B rules), sets `confidence_score = 0.0`, and records `cold_start_fallback_triggered = True`.
- **Activation Prerequisite**: Bayesian Thompson sampling may activate **if and only if** both conditions are simultaneously satisfied:
  $$\text{Bayesian Selection Active} \iff \left( N_{\text{tasks}} \ge 3 \right) \land \left( N_{\text{runs}} \ge 5 \right)$$

> [!NOTE]
> **Provisional Parameter Status**: The threshold values $N_{\text{tasks}}^{\text{min}} = 3$ and $N_{\text{runs}}^{\text{min}} = 5$ are designated `PROVISIONAL_OPERATIONAL_PARAMETERS`. They are not frozen research constants and remain configurable via application settings.

### 5.2 Definition of Observation Counts
- $N_{\text{tasks}} = |\text{distinct } \text{task\_id} \in \text{source\_run\_ids}|$: Unique benchmark task definitions contributing to the partition. Repeated replicates of a single task do **not** inflate $N_{\text{tasks}}$.
- $N_{\text{runs}} = |\text{source\_run\_ids}| = \text{sample\_count}$: Total eligible completed experimental runs.
- Partitions reflect performance strictly at the **topology level** (e.g. `Analyst->Writer`).

### 5.3 Hierarchical Fallback & Variance-Discounted Shrinkage
Global or cross-domain observations must never be treated as equivalent to exact-cell observations. When evidence in the exact cell is insufficient, Group C applies hierarchical shrinkage:
1. **Level 1 (Exact Cell)**: `task_category == D AND complexity_level == L` (Weight $\gamma = 1.0$).
2. **Level 2 (Domain Topology)**: `task_category == D` across all complexity tiers (Shrinkage weight $\gamma_{\text{domain}} = 0.50$; effective sample count $n_{\text{eff}} = 0.50 \cdot n$).
3. **Level 3 (Global Topology)**: `topology_signature == T_i` across all domains (Shrinkage weight $\gamma_{\text{global}} = 0.20$; effective sample count $n_{\text{eff}} = 0.20 \cdot n$).
4. **Level 4 (Group B Fallback)**: If evidence across all levels is insufficient ($N_{\text{tasks}} < 3 \lor N_{\text{runs}} < 5$), triggers `COLD_START_FALLBACK`.

---

## 6. End-to-End Team Selection Algorithm

```python
def select_team_adaptively(task_analysis, db_session, seed=None):
    # Stage 1: Generate & Filter Feasible Candidate Topologies
    all_candidates = generate_candidate_topologies(task_analysis.domain, task_analysis.complexity_level)
    feasible_candidates = [
        cand for cand in sorted(all_candidates, key=lambda c: c.signature)
        if verify_capability_and_writer_contracts(cand, task_analysis.required_capabilities)
    ]
    if not feasible_candidates:
        # Feasibility Exhaustion: Delegate to Group B Heuristic Selector
        group_b_result = HeuristicTeamSelector.select_team(task_analysis)
        if group_b_result.has_unresolved_gaps:
            return build_infeasible_task_result(task_analysis, group_b_result.uncovered_capabilities)
        return build_fallback_applied_result(group_b_result, fallback_type="CAPABILITY_EXHAUSTION_DELEGATION")
    
    # Query HistoricalPerformanceRecord (CALIBRATION split only)
    historical_records = query_historical_partitions(db_session, task_analysis.domain, task_analysis.complexity_level)
    
    # Evaluate Compound Cold-Start Fallback (N_tasks < 3 or N_runs < 5)
    max_tasks, max_runs = extract_partition_counts(historical_records)
    if max_tasks < 3 or max_runs < 5:
        group_b_result = HeuristicTeamSelector.select_team(task_analysis)
        if group_b_result.has_unresolved_gaps:
            return build_infeasible_task_result(task_analysis, group_b_result.uncovered_capabilities)
        return build_cold_start_fallback_result(group_b_result)
        
    # Stage 2: Bayesian Posterior Sampling (Thompson Sampling)
    rng = np.random.default_rng(np.random.PCG64(seed))
    sampled_vectors = {}
    for cand in feasible_candidates:
        hist = historical_records.get(cand.signature)
        if hist and hist.distinct_tasks >= 3 and hist.sample_count >= 5:
            s_tilde = sample_beta(1.0 + hist.successes, 1.0 + hist.failures, rng)
            # Fractional Pseudo-Count Beta for Quality (Doc 37/38)
            q_tilde = sample_beta(2.0 + hist.sample_count * hist.mean_q, 
                                  2.0 + hist.sample_count * (1.0 - hist.mean_q), rng)
            # Exact Log-Normal Parameterization (Doc 39/40)
            t_tilde = sample_lognormal_exact(hist.mean_t, hist.std_t, hist.sample_count, rng)
            c_tilde = sample_lognormal_exact(hist.mean_c, None, hist.sample_count, rng, cv_prior=0.20)
        else:
            # Weakly informative prior sampling for unobserved arms (natural exploration)
            s_tilde = sample_beta(1.0, 1.0, rng)
            q_tilde = sample_beta(2.0, 2.0, rng)
            t_tilde = 30000.0
            c_tilde = 1500.0
            
        sampled_vectors[cand.signature] = (q_tilde, s_tilde, t_tilde, c_tilde)
        
    # Stage 3: Sample-Level Pareto Dominance Filtering (PFCU Strategy)
    non_dominated_signatures = filter_pareto_non_dominated(sampled_vectors)
    
    # Stage 4 & 5: Constrained Utility Maximization & Deterministic Tie-Breaking
    best_signature = select_best_with_tie_break(
        candidates=non_dominated_signatures,
        sampled_vectors=sampled_vectors,
        weights={"w_q": 0.40, "w_s": 0.30, "w_t": 0.15, "w_c": 0.15},
        normalizers={"T_norm": 45000.0, "C_norm": 2500.0}
    )
    selected_team = topology_signature_to_agents(best_signature)
    
    # Synthesize AdaptiveSelectionResult with complete explainability trace
    return build_adaptive_selection_result(...)
```

---

## 7. Explainability & Relational Persistence Schema

The decision output `AdaptiveSelectionResult` extends the explainability guarantees of Hypothesis 4 (H4):

| Field | Type | Description |
|---|---|---|
| `decision_id` | `UUID` | Unique identifier for the selection decision. |
| `run_id` | `Optional[UUID]` | Associated experimental run UUID (nullable for pre-run planning). |
| `task_id` | `Optional[UUID]` | Authoritative task UUID. |
| `condition_id` | `str` | Strictly `"GROUP_C"`. |
| `selected_team` | `List[str]` | Canonical agent IDs (e.g. `["analyst", "writer"]`). |
| `selected_topology` | `List[str]` | Display names (e.g. `["Analyst", "Writer"]`). |
| `candidate_topologies` | `List[List[str]]` | Evaluated alternative topologies. |
| `sample_counts_by_topology` | `Dict[str, int]` | Historical observation counts ($N_{C,T}$) evaluated for each candidate. |
| `posterior_parameters` | `Dict[str, Any]` | Posterior distribution parameters ($\alpha, \beta, \mu, \sigma^2$) per arm. |
| `sampled_metrics` | `Dict[str, Dict[str, float]]` | Actual Thompson sample draws ($\tilde{S}, \tilde{Q}, \tilde{T}, \tilde{C}$) per arm. |
| `sampled_utilities` | `Dict[str, float]` | Computed scalar utilities across all arms. |
| `cold_start_fallback_triggered`| `bool` | True if selection defaulted to Group B rules due to $N_{\text{tasks}} < 3 \lor N_{\text{runs}} < 5$. |
| `historical_case_ids` | `List[UUID]` | Traceable source run UUIDs contributing to the selected arm's partition. |
| `capability_gap_vector` | `Dict[str, Any]` | Required vs. provided capabilities and unresolved gap flags. |
| `justification_text` | `str` | Human-interpretable rationale for why this topology was chosen. |
| `rule_rationale` | `str` | Trace of Bayesian calculations, Pareto rankings, and cold-start state. |
| `tradeoff_analysis` | `str` | Expected latency/token cost vs. quality trade-offs relative to baseline. |
| `random_seed_used` | `Optional[int]` | Random seed for audit reproducibility. |
| `prng_algorithm` | `str` | `"numpy.random.PCG64"`. |
| `evidence_snapshot_id` | `str` | Prequential or frozen snapshot identifier (e.g. `CALIB_SNAPSHOT_T012`). |
| `algorithm_version` | `str` | `"ThompsonSampling-PFCU-v1.0"`. |

---

## 8. End-to-End Execution Data Flow

```
                      [ POST /api/tasks/execute ]
                      (condition_id = 'GROUP_C')
                                  │
                                  ▼
                        [ Task Identification ]
                                  │
                                  ▼
                        [ TaskAnalyzer.analyze ]
                                  │
                                  ▼
                   [ GroupCAdaptiveSelector.select ]
                     ├── Queries Historical Records (CALIBRATION only)
                     ├── Checks N >= 5 Threshold
                     ├── Samples Thompson Posteriors (S, Q, T, C)
                     ├── Computes Composite Pareto Utilities
                     └── Enforces Capability & Compatibility Contracts
                                  │
                                  ▼
                   [ Dynamic Workflow Orchestration ]
                    (Executes Selected Topology)
                                  │
                                  ▼
                   [ Phase 5 Integrated Evaluation ]
                     ├── Deterministic Constraints Checking (M-02)
                     ├── 4D Qualitative Rubric Assessment (M-04)
                     └── Task Success Synthesis (M-03)
                                  │
                                  ▼
                      [ Relational Persistence ]
                     ├── ExperimentalRun
                     ├── TeamSelectionDecision (Group C metadata)
                     ├── DecisionExplanation (Thompson trace)
                     ├── EvaluationResult (Automated)
                     └── TaskEvaluationAggregate (Cell aggregate)
                                  │
                                  ▼
                   [ Historical Worker (7 Gates) ]
                   (If CALIBRATION: Appends Run to Historical Store)
```

---

## 9. Failure Modes, Edge Cases, and Recovery Mechanisms

| Failure Mode | Root Cause | System Response & Recovery Mechanism |
|---|---|---|
| **Zero Historical Records** | Cold-start state ($N = 0$) on new task category. | Trigger `COLD_START_FALLBACK`; delegate cleanly to Group B heuristic recommendation. |
| **High Historical Variance** | Conflicting or unstable past runs ($s_Q > 0.25$). | Bayesian posterior draws exhibit wide variance; naturally discounts arm utility and triggers uninformative prior sampling. |
| **Missing Capabilities** | Selected topology lacks required capability. | Fallback escalation adds missing specialized agent before execution freeze. |
| **Unresolvable Gaps** | No registered agent possesses required capability. | Sets `has_unresolved_gaps = True`, calculates true partial coverage ratio, logs explicit warning, and does not claim false completeness. |
| **Database Disconnection** | Transient DB failure during historical query. | Fail-safe fallback to Group B heuristic selection; logs warning; execution proceeds without interruption. |
| **Stale Protocol Version** | Historical records generated under older prompt versions. | Partition query filters on active prompt version / protocol split, ignoring incompatible schema revisions. |

---

## 10. Testing & Verification Strategy

The Group C implementation will be validated by a dedicated test suite (`backend/tests/test_adaptive_selector.py`):
1. **Historical Isolation Test**: AST analysis asserting zero imports of held-out datasets or Group A/B runtime state.
2. **Compound Cold-Start Verification**: Verifies that when any candidate record has $N_{\text{tasks}} < 3$ or $N_{\text{runs}} < 5$, `COLD_START_FALLBACK` is triggered and outputs match Group B exactly.
3. **Thompson Sampling Convergence**: Verifies that when arm A has high empirical quality ($Q=0.95, N_{\text{tasks}}=10, N=20$) and arm B has low quality ($Q=0.30, N_{\text{tasks}}=10, N=20$), Thompson sampling selects arm A with high probability ($p > 0.99$).
4. **Fractional Pseudo-Count Beta Robustness**: Verifies that zero-variance quality observations ($s_Q = 0.0$) and single-sample partitions ($N=1$) execute without division-by-zero or numerical collapse.
5. **Pareto Dominance Filtering (PFCU)**: Verifies that strictly dominated topologies are never selected over non-dominated alternatives.
6. **Multi-Objective Cost Balancing**: Verifies that when two topologies have equal quality ($Q=0.90$), the selector prefers the lower-latency and lower-token configuration.
7. **Deterministic Seed Reproducibility**: Verifies that providing identical seeds produces 100% identical posterior samples and decisions across repeated replays.
8. **Capability Gap Reporting**: Verifies that tasks requiring unsupported capabilities produce `status = "INFEASIBLE_TASK"`, `has_unresolved_gaps = True`, and zero synthetic team allocation.
9. **Database Persistence Integrity**: Verifies correct persistence to `TeamSelectionDecision` and `DecisionExplanation` with valid foreign keys and zero mutation of historical records during selection.

---

## 11. Research Assumptions, Trade-offs, and Limitations

1. **Topology-Level vs. Role-Level Credit Assignment**: Group C models historical performance at the **topology level** (`topology_signature`, e.g. `Analyst->Writer`), rather than decomposing performance into individual agent marginal contributions. This accurately captures inter-agent synergy and coordination overhead without unvalidated credit assignment heuristics.
2. **Conjugate Prior Approximations**: Beta distributions are used for quality and success, and Log-Normal distributions for latency and tokens. While empirical distributions may exhibit slight deviations from normality, these conjugate families provide mathematically rigorous, computationally lightweight posterior sampling on local hardware.
3. **Provisional Operational Parameters**: Utility normalization parameters ($T_{\text{norm}} = 45,000$ ms, $C_{\text{norm}} = 2,500$ tokens) and scalar utility weights ($0.40 Q, 0.30 S, 0.15 T, 0.15 C$) are provisional operational scalers pending Phase 2/4 empirical baseline calibration.
4. **Generalization Boundary & Protocol 1 Isolation**: Group C selections for the 20 held-out tasks rely strictly on historical evidence generated by the 40 calibration tasks. As proven in `docs/37_PHASE_6_BAYESIAN_METHODOLOGY_VALIDATION.md`, Gate 2 prevents held-out evaluation runs from contaminating the historical experience store, ensuring zero test-set leakage.
5. **Historical Selection Bias & Causal Boundaries**: As formalized in `docs/39_PHASE_6_STATISTICAL_PARAMETERIZATION_AND_FALLBACK_AUDIT.md`, historical records reflect endogenous outcomes generated by previously selected topologies (bandit feedback). Unchosen topologies accumulate zero data (missing counterfactuals). Historical statistics must not be interpreted as unbiased causal estimates of topology efficacy across the task universe.
6. **Aggregate Provenance Scope**: The selector operates strictly on stored database aggregates ($\bar{T}, s_T, \bar{C}$) rather than raw run-level observations. Raw telemetry screening occurs exclusively upstream at Gate 5 of `historical_worker.py`.

---

## 12. Phased Implementation Sequence

Upon project owner authorization, Group C implementation will proceed as follows:
- **Step 6.3.1**: Implement `backend/routing/adaptive_selector.py` (Bayesian posterior distributions, Thompson sampling, Pareto utility function, and cold-start fallback).
- **Step 6.3.2**: Add `AdaptiveSelectionResult` schema and decision persistence integration.
- **Step 6.3.3**: Authored comprehensive test suite in `backend/tests/test_adaptive_selector.py`.
- **Step 6.3.4**: Regression verification across full backend test suite on `aether_test_db`.
- **Step 6.3.5**: Complete Phase 6 documentation and master log update.

