# Document 40: Phase 6.3A.4 Posterior Uncertainty and Experimental Fallback Semantics

## 1. Executive Summary & Objective

This document establishes the definitive resolution of the final two design ambiguities for **Experimental Condition C (AETHER: History-Informed Adaptive Selection)** prior to implementation:
1. **Log-Normal Posterior Uncertainty**: Evaluates the trade-offs between a plug-in normal approximation (conditional on estimated variance) versus a full conjugate Normal-Inverse-Gamma model. Formally selects and documents the **Plug-in Normal Posterior of the Population Mean (Approach A)**, explicitly documenting that variance uncertainty is ignored, and maintaining the provisional token dispersion assumption ($CV_C = 0.20$) due to database schema boundaries (`HistoricalPerformanceRecord` lacks `std_tokens`).
2. **Experimental Fallback Semantics (Group A vs. Group B vs. Group C)**: Eliminates all semantic conflation across Documents 36–39. Enforces that cold-start and capability exhaustion in Group C delegate strictly to **Group B (Heuristic Team Selector)**, never silently defaulting to Group A (Fixed 4-Agent Baseline). Establishes that if Group B cannot provide a feasible team, the selector halts with an explicit `INFEASIBLE_TASK` failure.
3. **Consistency Audit**: Harmonizes terminology and fallback logic across Documents 36, 37, 38, 39, and 40.

---

## 2. Log-Normal Cost Posterior: Uncertainty Modeling & Approach Selection

### 2.1 The Two Methodological Approaches

In modeling latency ($T$) and token consumption ($C$) via Log-Normal distributions:
$$X \sim \text{LogNormal}(\mu_{\ln}, \sigma_{\ln}^2) \iff Y = \ln X \sim \mathcal{N}(\mu_{\ln}, \sigma_{\ln}^2)$$
with exact moment-matching transformations:
$$\sigma_{\ln} = \sqrt{\ln\left(1 + \left(\frac{s}{\bar{x}}\right)^2\right)}, \quad \mu_{\ln} = \ln(\bar{x}) - \frac{\sigma_{\ln}^2}{2}$$

Two distinct approaches exist for sampling posterior performance in Thompson Sampling:

```
┌─────────────────────────────────────────────────────────────────────────────┐
│ APPROACH A: Plug-in Normal Approximation (Conditional on Fixed Variance)     │
├─────────────────────────────────────────────────────────────────────────────┤
│ Model: mu_tilde ~ N(mu_ln, sigma_ln^2 / n)                                  │
│ Variance Treatment: sigma_ln is treated as fixed and known (plug-in s).     │
│ Sample Cost: X_tilde = exp(mu_tilde + sigma_ln^2 / 2)                       │
│ Sampling Unit: Posterior mean of the population arithmetic mean.            │
└─────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────┐
│ APPROACH B: Full Conjugate Normal-Inverse-Gamma (NIG) Model                 │
├─────────────────────────────────────────────────────────────────────────────┤
│ Prior: (mu, sigma^2) ~ NIG(mu_0, kappa_0, alpha_0, beta_0)                  │
│ Joint Posterior: Draw sigma_tilde^2 ~ Inv-Gamma(alpha_n, beta_n)            │
│                  Draw mu_tilde ~ N(mu_n, sigma_tilde^2 / kappa_n)           │
│ Marginal Posterior: mu_tilde ~ Student-t_2alpha_n(mu_n, beta_n/(alpha_n*k_n))│
│ Variance Treatment: Variance uncertainty is explicitly sampled.             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

### 2.2 Comparative Evaluation

| Evaluation Criterion | Approach A: Plug-in Normal Approximation | Approach B: Full Conjugate NIG Model |
|---|---|---|
| **Mathematical Complexity** | Extremely low (single univariate Gaussian draw per arm). | Moderate (requires sampling inverse-gamma or non-standard Student's-$t$). |
| **Data Requirements** | Requires only $(\bar{x}, s, n)$. Maps directly to `HistoricalPerformanceRecord`. | Requires sum of squared log-residuals $\sum (\ln X_i - \bar{Y})^2$, which cannot be calculated from arithmetic $(s, \bar{x})$. |
| **Schema Compatibility** | Fully compatible with stored aggregates. | Incompatible: `HistoricalPerformanceRecord` stores arithmetic mean/std, not log-space sum of squares. |
| **Token Cost Compatibility** | Compatible via provisional prior $CV_C = 0.20$. | Incompatible: Fabricating $\alpha_0, \beta_0, \kappa_0$ for tokens lacks empirical grounding. |
| **Small-Sample Behavior** | Underestimates uncertainty when $n < 5$ because variance degrees of freedom are ignored. | Accurately models heavier tails via Student's-$t$ distribution for small samples. |
| **Honesty of Claims** | Fully transparent: states that variance uncertainty is omitted. | High risk of false precision: NIG hyperparameters would be fabricated for tokens. |

---

### 2.3 Selected Method & Justification: Approach A

**Decision**: Group C adopts **Approach A (Plug-in Normal Posterior Approximation of the Population Mean)**.

#### Formal Mathematical Specification:
1. **Latency ($T_{\text{wall}}$)**:
   - Compute log-space scale from stored aggregates $(\bar{x}_T, s_T)$:
     $$\sigma_{\ln, T} = \sqrt{\ln\left(1 + \left(\frac{\max(s_T, 0.0)}{\bar{x}_T}\right)^2\right)}$$
   - Apply provisional variance floor: $\sigma_{\ln, T, \text{eff}} = \max(\sigma_{\ln, T}, 0.10)$.
   - Compute log-space location: $\mu_{\ln, T} = \ln(\bar{x}_T) - \frac{\sigma_{\ln, T, \text{eff}}^2}{2}$.
   - Draw posterior mean: $\tilde{\mu}_{\ln, T} \sim \mathcal{N}\left(\mu_{\ln, T}, \frac{\sigma_{\ln, T, \text{eff}}^2}{n}\right)$.
   - Sampled expected latency: $\tilde{T} = \exp\left(\tilde{\mu}_{\ln, T} + \frac{\sigma_{\ln, T, \text{eff}}^2}{2}\right)$.
2. **Tokens ($C_{\text{token}}$)**:
   - `HistoricalPerformanceRecord` stores `mean_tokens` ($\bar{x}_C$) but **lacks token standard deviation**.
   - The selector applies the **provisional token dispersion assumption**: $CV_C = 0.20 \implies \sigma_{\ln, C} = \sqrt{\ln(1 + 0.04)} \approx 0.198$.
   - Compute location: $\mu_{\ln, C} = \ln(\bar{x}_C) - \frac{\sigma_{\ln, C}^2}{2}$.
   - Draw posterior mean: $\tilde{\mu}_{\ln, C} \sim \mathcal{N}\left(\mu_{\ln, C}, \frac{\sigma_{\ln, C}^2}{n}\right)$.
   - Sampled expected tokens: $\tilde{C} = \exp\left(\tilde{\mu}_{\ln, C} + \frac{\sigma_{\ln, C}^2}{2}\right)$.

#### Explicit Methodological Caveat:
> [!WARNING]
> **Variance Uncertainty Omission**: Approach A treats the estimated log-space variance $\sigma_{\ln}^2$ as a fixed constant. It does **not** claim full Bayesian joint uncertainty over $(\mu, \sigma^2)$. The posterior reflects only the sampling uncertainty of the mean parameter $\mu_{\ln}$ conditional on the plug-in variance. Furthermore, the token dispersion $CV_C = 0.20$ is an uncalibrated provisional prior, not an empirical measurement.

---

## 3. Experimental Fallback Semantics: Group A vs. Group B vs. Group C

### 3.1 Strict Experimental Condition Distinctions

To ensure clear hypothesis testing across the research design (`docs/05_RESEARCH_DESIGN.md` §3), the three experimental conditions are rigorously distinguished:

| Condition | Formal Role | Selection Mechanism | Historical Evidence Access |
|---|---|---|---|
| **Group A** | Fixed Baseline (Control) | Inflexible 4-agent full pipeline: `Researcher -> Analyst -> Writer -> Reviewer`. | None (Static configuration). |
| **Group B** | Uninformed Adaptive Condition | Deterministic rule-based heuristic selector (`HeuristicTeamSelector`) using task complexity, domain, and capability registry. | None (Zero historical memory; uninformed adaptive). |
| **Group C** | History-Informed Adaptive Condition | Multi-objective Bayesian Thompson sampling (`GroupCAdaptiveSelector`) with PFCU optimization over historical calibration records. | Full Protocol 1 Calibration Evidence (7 gates, prequential/frozen). |

---

### 3.2 Formal Fallback Delegation Rules

```
                                  [ Group C Request ]
                                           │
                                Is ColdStart == TRUE?
                                (N_tasks < 3 or N_runs < 5)
                                      /         \
                          YES        /           \  NO
                                    ▼             ▼
                 [ Delegate to Group B ]     [ Filter Feasible Candidates ]
                 (Cold-Start Delegation)                  │
                            │                Are any candidates feasible?
                            │                       /           \
                            │                 YES  /             \  NO
                            │                     ▼               ▼
                            │             [ Run PFCU Engine ]  [ Delegate to Group B ]
                            │                     │            (Infeasible Pruning)
                            │                     │                     │
                            └─────────────────────┼─────────────────────┘
                                                  │
                                       [ Group B Evaluation ]
                                       - HeuristicTeamSelector.select_team()
                                       - Evaluates complexity, domain, registry
                                                  │
                                    Does Group B return a valid team?
                                              /       \
                                        YES  /         \  NO
                                            ▼           ▼
                                   [ Valid Team ]    [ INFEASIBLE_TASK ]
                                   Execute selected  status = "INFEASIBLE_TASK"
                                   team under        has_unresolved_gaps = True
                                   Condition C.      selected_team = []
```

### 3.3 Strict Governance Rules
1. **Cold-Start Fallback Rule**:
   Whenever $\text{ColdStart} = (N_{\text{tasks}} < 3 \lor N_{\text{runs}} < 5)$ is TRUE, Group C delegates team selection strictly to **Group B (`HeuristicTeamSelector`)**. It must **never** default automatically to Group A.
2. **Capability Exhaustion Fallback Rule**:
   If candidate topologies in Group C fail capability or Writer checks, they are pruned. If the feasible set is exhausted ($|\mathcal{F}| = 0$), Group C delegates strictly to **Group B**. It must **never** silently substitute Group A.
3. **Group B Feasibility Revalidation Rule**:
   When Group B is invoked as a fallback, its recommended team is re-verified against required task capabilities:
   - If Group B selects a valid team (e.g. 2-agent dyad for Low complexity, or 4-agent triad under `RULE-B-03` for High complexity), that team is accepted with `status = "FALLBACK_APPLIED"` and `confidence = 0.0`.
   - If Group B returns no feasible team (or has unresolved capability gaps), execution halts with:
     $$\text{status} = \text{"INFEASIBLE\_TASK"}, \quad \text{has\_unresolved\_gaps} = \text{True}, \quad \text{selected\_team} = []$$
   - Group A must **never** be injected to override a Group B failure.
4. **Provenance & Auditing Rule**:
   The execution record remains tagged with `condition_id = "GROUP_C"`. The `DecisionExplanation` record must explicitly document:
   ```json
   {
     "fallback_triggered": true,
     "fallback_type": "COLD_START_DELEGATION",
     "delegated_to_condition": "GROUP_B",
     "fallback_reason": "COLD_START: N_tasks < 3 or N_runs < 5. Delegated to Group B heuristic selector.",
     "group_b_rules_applied": ["RULE-B-01-COMPLEXITY-TIER", "RULE-B-02-DOMAIN-SPECIALIZATION"]
   }
   ```
   No execution may be falsely labeled as Group A, nor may Group A be relabeled as Group B or C.

---

## 4. Consistency Audit across Documents 36–40

| Document | Topic | Previous Inconsistency | Harmonized Specification |
|---|---|---|---|
| **Document 36** | Infeasible Fallback (§4.3, §6) | Claimed all-infeasible candidates revert to 4-agent triad. | **Corrected**: All-infeasible candidates delegate to Group B; if Group B fails, returns `INFEASIBLE_TASK`. |
| **Document 36** | Cold-Start Fallback (§5.1) | Implied fallback could default to baseline pipeline. | **Corrected**: Explicitly delegates to `HeuristicTeamSelector` (Group B rules). |
| **Document 37** | Cold-Start Condition (§2.4) | Used inconsistent threshold phrasing. | **Corrected**: Strict boolean $\text{ColdStart} = (N_{\text{tasks}} < 3) \lor (N_{\text{runs}} < 5)$ with provisional status. |
| **Document 38** | Edge Cases (§7.2) | Mentioned reverting to baseline 4-agent triad. | **Corrected**: Re-evaluates Group B; if infeasible, returns `INFEASIBLE_TASK`. |
| **Document 39** | Baseline Revalidation (§4.2) | Checked baseline feasibility directly. | **Corrected**: Routes all fallbacks through Group B; baseline is selected only if Group B's `RULE-B-03` applies. |
| **Document 40** | Log-Normal Uncertainty (§2) | Unclear whether variance was fixed or sampled. | **Specified**: Approach A (Plug-in Normal Approximation of population mean; variance uncertainty omitted). |

---

## 5. Summary of Harmonized Operational Parameters

| Parameter | Operational Value | Status | Scope |
|---|---|---|---|
| $N_{\text{tasks}}^{\text{min}}$ | 3 distinct task IDs | `PROVISIONAL_OPERATIONAL_PARAMETERS` | Cold-start threshold |
| $N_{\text{runs}}^{\text{min}}$ | 5 eligible runs | `PROVISIONAL_OPERATIONAL_PARAMETERS` | Cold-start threshold |
| $\sigma_{\text{floor}}$ | 0.10 | `PROVISIONAL_OPERATIONAL_PARAMETERS` | Log-Normal variance floor |
| $CV_{\text{default}}$ | 0.20 | `PROVISIONAL_OPERATIONAL_PARAMETERS` | Single-observation relative dispersion |
| $CV_C$ | 0.20 | `PROVISIONAL_OPERATIONAL_PARAMETERS` | Token dispersion prior |
| $\gamma_{\text{domain}}$ | 0.50 | `PROVISIONAL_OPERATIONAL_PARAMETERS` | Domain hierarchical shrinkage |
| $\gamma_{\text{global}}$ | 0.20 | `PROVISIONAL_OPERATIONAL_PARAMETERS` | Global hierarchical shrinkage |
| $w_q, w_s, w_t, w_c$ | $0.40, 0.30, 0.15, 0.15$ | `PROVISIONAL_OPERATIONAL_PARAMETERS` | PFCU utility weights |
| $T_{\text{norm}}, C_{\text{norm}}$ | $45,000\text{ ms}, 2,500\text{ tokens}$ | `PROVISIONAL_OPERATIONAL_PARAMETERS` | PFCU normalization constants |

