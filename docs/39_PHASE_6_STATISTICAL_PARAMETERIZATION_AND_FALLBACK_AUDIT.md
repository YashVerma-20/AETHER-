# Document 39: Phase 6.3A.3 Statistical Parameterization and Fallback Safety Audit

## 1. Executive Summary & Objective

This document completes the technical and statistical audit for **Experimental Condition C (AETHER: History-Informed Adaptive Selection)** in accordance with Phase 6.3A.3. It resolves foundational mathematical and architectural questions identified across Documents 36–38:
1. **Mathematically Rigorous Log-Normal Parameterization**: Specifies exact moment-matching transformations from arithmetic aggregates $(\bar{x}, s)$ to Log-Normal parameters $(\mu_{\ln}, \sigma_{\ln})$, clarifying the distinction between arithmetic mean, geometric mean, and coefficient of variation ($CV$), and addressing the architectural reality that `HistoricalPerformanceRecord` stores `std_wall_clock_ms` for latency but lacks `std_tokens` for token cost.
2. **Aggregate Provenance vs. Outlier Truncation**: Establishes that the selector consumes **stored database aggregates**, not raw run-level observations. Distinguishes upstream raw telemetry filtering at Gate 5 from post-hoc aggregate sanity checks, explaining why clipping aggregate values is not equivalent to raw-sample winsorization.
3. **Capability-Safe Fallback**: Formulates strict capability verification for all fallback pathways, explicitly rejecting the assumption that the 4-agent baseline triad is universally feasible, and defining structured error states for unsupported tasks.
4. **Historical Selection Bias & Causal Boundaries**: Formalizes the bandit feedback loop (endogenous selection), missing counterfactuals, sample sparsity, and shrinkage effects, prohibiting causal treatment claims on observational routing data.
5. **PFCU Consistency**: Enforces the exact 5-stage mathematical sequence of the Pareto-Filtered Constrained Utility engine, defining handling for empty candidate sets and sample-level dominance.
6. **Reproducibility Architecture**: Formalizes deterministic replay requirements and establishes that full bit-for-bit equivalence requires dedicated integration testing.

---

## 2. Log-Normal Parameterization: Mathematical Formulation & Schema Reality

### 2.1 The Moment-Matching Transformation

Let $X > 0$ be a positive continuous random variable (latency or token count) following a Log-Normal distribution:
$$X \sim \text{LogNormal}(\mu_{\ln}, \sigma_{\ln}^2) \iff Y = \ln X \sim \mathcal{N}(\mu_{\ln}, \sigma_{\ln}^2)$$

#### Theoretical Properties:
- **Population Arithmetic Mean**:
  $$E[X] = \exp\left(\mu_{\ln} + \frac{\sigma_{\ln}^2}{2}\right)$$
- **Population Geometric Mean (Median)**:
  $$\text{GM}[X] = \text{Median}[X] = \exp(\mu_{\ln})$$
- **Population Variance**:
  $$\text{Var}(X) = \exp(2\mu_{\ln} + \sigma_{\ln}^2)(\exp(\sigma_{\ln}^2) - 1) = E[X]^2 (\exp(\sigma_{\ln}^2) - 1)$$
- **Coefficient of Variation ($CV$)**:
  $$CV = \frac{\sqrt{\text{Var}(X)}}{E[X]} = \sqrt{\exp(\sigma_{\ln}^2) - 1}$$

#### Exact Parameter Conversion:
Given the empirical sample arithmetic mean $\bar{x} > 0$ and sample standard deviation $s \ge 0$:
1. Solve for log-space scale parameter $\sigma_{\ln}$:
   $$\sigma_{\ln} = \sqrt{\ln\left(1 + \left(\frac{s}{\bar{x}}\right)^2\right)} = \sqrt{\ln(1 + CV^2)}$$
2. Solve for log-space location parameter $\mu_{\ln}$:
   $$\mu_{\ln} = \ln(\bar{x}) - \frac{\sigma_{\ln}^2}{2}$$

> [!IMPORTANT]
> **Distinction Between $CV$ and $\sigma_{\ln}$**:
> The coefficient of variation $CV = s / \bar{x}$ is a dimensionless ratio in arithmetic space. The parameter $\sigma_{\ln}$ is the standard deviation in log space. While $\sigma_{\ln} \approx CV$ when $CV \ll 1$ (by first-order Taylor expansion $\ln(1+u) \approx u$), they diverge significantly for higher variance (e.g. if $CV = 1.0$, $\sigma_{\ln} = \sqrt{\ln(2)} \approx 0.833$). The exact transformation must be used.

---

### 2.2 Schema Reality: Latency vs. Token Fields

Inspection of `backend/models.py` (lines 261–267) reveals a critical schema distinction in `HistoricalPerformanceRecord`:

| Metric | Stored Columns in Database | Schema Reality | Operational Parameterization |
|---|---|---|---|
| **Latency ($T_{\text{wall}}$)** | `mean_wall_clock_ms` ($\bar{x}_T$)<br>`std_wall_clock_ms` ($s_T$) | **Both mean and std exist.** | Direct moment-matching: $CV_T = s_T / \bar{x}_T$, $\sigma_{\ln, T} = \sqrt{\ln(1 + CV_T^2)}$, $\mu_{\ln, T} = \ln(\bar{x}_T) - \sigma_{\ln, T}^2 / 2$. |
| **Tokens ($C_{\text{token}}$)** | `mean_tokens` ($\bar{x}_C$) | **Std is ABSENT from schema.** | $s_C$ is unrecorded. Must assume a provisional dispersion prior: $CV_C = 0.20 \implies \sigma_{\ln, C} = \sqrt{\ln(1 + 0.04)} \approx 0.198$. |

---

### 2.3 Operational Edge Cases and Variance Floors

1. **Single-Observation Case ($n = 1$)**:
   - For latency, sample standard deviation is undefined ($s_T = \text{null}$).
   - The selector substitutes the provisional default coefficient of variation:
     $$CV_{\text{default}} = 0.20 \implies \sigma_{\ln, \text{default}} = \sqrt{\ln(1 + 0.20^2)} \approx 0.198$$
     $$\mu_{\ln} = \ln(\bar{x}) - \frac{\sigma_{\ln, \text{default}}^2}{2}$$
2. **Zero-Variance Case ($s_T = 0.0$)**:
   - Occurs when multiple runs complete with identical recorded milliseconds (or low clock resolution).
   - Enforce the **provisional variance floor** $\sigma_{\text{floor}} = 0.10$:
     $$\sigma_{\ln, \text{eff}} = \max\left( \sigma_{\ln}, \sigma_{\text{floor}} \right) = \max\left( \sigma_{\ln}, 0.10 \right)$$
     $$\mu_{\ln} = \ln(\bar{x}) - \frac{\sigma_{\ln, \text{eff}}^2}{2}$$
3. **Missing or Invalid Aggregates**:
   - If $\bar{x} \le 0$ or $\bar{x} = \text{null}$: The candidate topology is treated as unobserved in that cell, falling back to weakly informative priors or hierarchical shrinkage.

### 2.4 Posterior Sampling: Mean vs. Predictive Draw

In Thompson Sampling, candidate arms are compared based on their sampled parameters:
- **Population Mean Parameter Draw (Recommended for Expected Utility Optimization)**:
  Sampling the posterior distribution of the population mean ensures selection reflects the expected performance of the policy:
  $$\tilde{\mu}_{\ln} \sim \mathcal{N}\left(\mu_{\ln}, \frac{\sigma_{\ln}^2}{n}\right)$$
  $$\tilde{X} = \exp\left(\tilde{\mu}_{\ln} + \frac{\sigma_{\ln}^2}{2}\right)$$
  *(As $n \to \infty$, variance shrinks as $O(1/n)$, converging to the true population arithmetic mean $\bar{x}$)*.
- **Predictive Draw (Alternative)**:
  $$\tilde{Y} \sim \mathcal{N}\left(\mu_{\ln}, \sigma_{\ln}^2 \left(1 + \frac{1}{n}\right)\right), \quad \tilde{X} = \exp(\tilde{Y})$$
  *(Reflects single-run outcome dispersion including irreducible environmental variance)*.
- **Methodological Decision**: Group C samples the **posterior parameter mean** $\tilde{\mu}_{\ln}$, matching the optimization of expected utility under Bayesian decision theory.

---

## 3. Aggregate Provenance vs. Outlier Truncation

### 3.1 Aggregate Provenance Guarantee

The Group C adaptive selector queries `HistoricalPerformanceRecord`, which stores pre-aggregated statistics calculated by `historical_worker.py`:
- The selector does **NOT** query `ExperimentalRun`, `PerformanceMeasurement`, or `AgentExecutionRecord` at selection time.
- **Raw run observations are not visible to the selector.**

### 3.2 Upstream Ingestion Filtering vs. Runtime Clipping

| Stage | Mechanism | Statistical Meaning | Location |
|---|---|---|---|
| **Upstream Ingestion (Worker)** | Gate 5 enforces: $T \in (0, 180000]\text{ ms}$, $C \ge 0$, $Q \in [0.0, 1.0]$. Ineligible runs are completely rejected. | **Data Screening / Truncation**: Non-compliant runs never enter sample counts or aggregate statistics. | `backend/evaluation/historical_worker.py` (Gate 5) |
| **Runtime Selection (Selector)** | Sanity check on stored aggregate means: $\bar{T} \in [100, 180000]\text{ ms}$, $\bar{C} \in [10, 10000]\text{ tokens}$. | **Integrity Assertion**: Rejects corrupted database records. | `backend/routing/adaptive_selector.py` |

### 3.3 Methodological Clarification: Clipping is NOT Winsorization
- **Raw Winsorization / Truncation**: Modifies extreme tail values in raw data *prior* to calculating mean and variance, shrinking higher-order moments while preserving sample size.
- **Aggregate Clipping**: Truncating an aggregate mean $\bar{x}$ or drawn posterior sample $\tilde{X}$ after the fact does **NOT** equal winsorization. It merely bounds the decision engine's evaluation to physically plausible limits. The design documents must not claim raw-observation winsorization at runtime.

---

## 4. Capability-Safe Fallback Architecture

### 4.1 Rejection of Universal Baseline Feasibility

In previous drafts, the fallback when all candidate topologies are infeasible was stated as defaulting to the 4-agent triad (`Researcher->Analyst->Writer->Reviewer`).
- **Critical Flaw**: The 4-agent triad is **NOT** universally feasible!
  - If a task requires domain capabilities unsupported by the 4 core agents (e.g. execution of arbitrary external shell code, specialized financial data feeds), the 4-agent team cannot satisfy the task.
  - If an agent is disabled or unavailable in the environment, the 4-agent pipeline cannot execute.
  - If task constraints prohibit intermediate analysis or impose tight token ceilings, the 4-agent team violates hard constraints.

### 4.2 Structured Fallback Hierarchy & Error Classification

```
┌─────────────────────────────────────────────────────────────────────────────┐
│ Candidate Topology Evaluation (Group C Feasibility Gate)                    │
└──────────────────────────────────────┬──────────────────────────────────────┘
                                       │
                         Are feasible candidates found?
                                 /            \
                           YES  /              \  NO
                               ▼                ▼
                     [ Run PFCU Engine ]   [ Delegate to Group B ]
                                           - Invokes HeuristicTeamSelector
                                           - Evaluates complexity & domain rules
                                           - Strictly revalidates capabilities
                                                    /            \
                                              YES  /              \  NO
                                                  ▼                ▼
                                         [ Group B Fallback ]   [ Structured Error ]
                                         (status:               Status: INFEASIBLE_TASK
                                          FALLBACK_APPLIED,     has_unresolved_gaps = True
                                          confidence = 0.0)     selected_team = []
```

### 4.3 Three Mutually Exclusive Decision States

| Decision State | Trigger Condition | System Output |
|---|---|---|
| **1. Valid Selection** | At least one registered topology is feasible, passes capability verification, and is selected by PFCU or Group B cold-start. | `status = "SUCCESS"`, `has_unresolved_gaps = False`, `selected_team = [...]`. |
| **2. Capability Fallback** | Adaptive candidates fail constraints, but Group B heuristic selector provides a feasible team that passes all capability checks. | `status = "FALLBACK_APPLIED"`, `confidence = 0.0`, `has_unresolved_gaps = False`. |
| **3. Infeasible Task Failure** | No registered topology can satisfy the task requirements (both Group C candidates and Group B heuristic fail capability checks). | `status = "INFEASIBLE_TASK"`, `has_unresolved_gaps = True`, `coverage_ratio < 1.0`, `uncovered_capabilities = [...]`, `selected_team = []`. |

---

## 5. Historical Selection Bias & Causal Inference Boundaries

### 5.1 Endogenous Bandit Feedback Loop

Historical evidence in `HistoricalPerformanceRecord` is generated by previously chosen policies (Group C adaptive selection during calibration, or Group B heuristics in cold-start).
- **Selection Bias**: Topologies that were chosen frequently accumulate sample counts ($n \ge 10$); topologies that were rarely chosen remain sparse or unobserved ($n = 0$).
- **Missing Counterfactuals**: We observe how Topology A performed on Task 005. We **never** observe how Topology B would have performed on Task 005.
- **Sparse Combinatorial Evidence**: The space of all potential agent combinations is large; empirical data covers only a small, policy-directed subspace.

### 5.2 Research Claims and Methodological Caveats

1. **Non-Causal Interpretation**: The historical means ($\bar{Q}, \bar{T}, \bar{C}$) must **NOT** be interpreted as unbiased causal estimates of the average treatment effect of a topology across the task universe. They are observational performance summaries conditioned on the past selection policy.
2. **Shrinkage Effects**: Hierarchical fallback ($\gamma_{\text{domain}} = 0.50, \gamma_{\text{global}} = 0.20$) pools evidence across domains, pulling sparse topologies toward their cross-domain average. This introduces regularization bias in exchange for reduced variance.
3. **No Fabricated Counterfactuals**: AETHER never invents synthetic performance data for unobserved topologies. Unobserved topologies retain their uninformative prior distributions, allowing Thompson Sampling to naturally explore them based on prior uncertainty.

---

## 6. PFCU Mathematical Consistency & Order of Operations

To guarantee algorithmic determinism and avoid logical contradictions, the Pareto-Filtered Constrained Utility (PFCU) engine executes in a strict 5-stage mathematical sequence:

```
Stage 1: Feasibility Filtering
         Input: All registered candidate topologies T_1 ... T_M
         Operation: Filter out any T_i failing required capabilities or Writer guarantee
         Output: Feasible set F = {T_1 ... T_K}
         Edge Case: If F == empty set -> Trigger Section 4 Fallback Hierarchy

Stage 2: Bayesian Posterior Sampling
         Input: Feasible set F, local RNG(seed)
         Operation: Draw sample vector v_i = (Q_tilde_i, S_tilde_i, T_tilde_i, C_tilde_i) for each T_i in F
         Output: Sample map {T_i: v_i}

Stage 3: Sample-Level Pareto Dominance Filtering
         Input: Sample map {T_i: v_i}
         Operation: T_A strictly dominates T_B iff:
                    Q_tilde_A >= Q_tilde_B AND S_tilde_A >= S_tilde_B AND
                    T_tilde_A <= T_tilde_B AND C_tilde_A <= C_tilde_B
                    with at least one strict inequality.
         Output: Non-dominated set P = {T_i in F | not exists T_j in F that strictly dominates T_i}
         Guarantee: In a finite partially ordered set, P is mathematically non-empty (|P| >= 1).

Stage 4: Constrained Utility Calculation
         Input: Non-dominated set P
         Operation: For each T_i in P:
                    Compute U(T_i) = w_q*Q_tilde_i + w_s*S_tilde_i - w_t*(T_tilde_i/T_norm) - w_c*(C_tilde_i/C_norm)
         Output: Utility scores {T_i: U(T_i)}

Stage 5: Deterministic Tie-Breaking
         Input: argmax_{T_i in P} U(T_i)
         Operation: If multiple candidates share identical maximum utility (within 1e-6 epsilon):
                    1. Higher Q_tilde
                    2. Lower T_tilde
                    3. Lower C_tilde
                    4. Lexicographically smaller topology_signature string
         Output: Exactly one winning topology T*
```

---

## 7. Deterministic Replay and Reproducibility Specifications

To achieve verifiable reproducibility across replays, every selection decision requires:
1. **Isolated PRNG Instance**: `numpy.random.default_rng(seed)` using the `PCG64` bit generator.
2. **Deterministic Seed Derivation**:
   $$\text{seed} = \left(\text{CRC32}(\text{task\_id.bytes} + \text{condition\_id.encode()} + \text{run\_number.to\_bytes()})\right) \pmod{2^{31} - 1}$$
3. **Canonical Candidate Ordering**: Candidates in Stage 1 must be sorted lexicographically by `topology_signature` before sampling to prevent OS-dependent hash-map traversal differences from altering the sequence of pseudo-random draws.
4. **Implementation Test Prerequisite**: Bit-for-bit replay claims must not be certified until a dedicated integration test in `backend/tests/test_adaptive_selector.py` executes 5 identical replays against a fixed snapshot and asserts 100% bitwise parity of all drawn floats and selected topologies.

---

## 8. Deliverables Traceability

| Requirement | Document 36 Revision | Document 37 Revision | Document 38 Revision | Document 39 Audit |
|---|---|---|---|---|
| **Log-Normal Parameters** | Moment formulas stated | Stated empirical plug-in | Noted floor $\sigma_{\text{min}}=0.10$ | Exact $(\mu_{\ln}, \sigma_{\ln})$ formulas; identified missing `std_tokens` (§2) |
| **Aggregate vs. Raw** | Implied raw bounds | Stated runtime bounds | Noted physical bounds | Disproven raw claims; validated aggregate screening (§3) |
| **Capability Fallback** | Assumed 4-agent fallback | Assumed 4-agent fallback | Stated baseline fallback | Rejected universal baseline feasibility; added structured error states (§4) |
| **Historical Selection Bias** | Unaddressed | Unaddressed | Unaddressed | Formalized bandit feedback, missing counterfactuals, & causal boundaries (§5) |
| **PFCU Sequence** | General flow | High-level comparison | Algorithm steps | Strict 5-stage mathematical sequence with tie-breaking (§6) |
| **Reproducibility** | Seed noted | Derivation noted | Schema listed | Canonical candidate sorting & test prerequisite (§7) |

