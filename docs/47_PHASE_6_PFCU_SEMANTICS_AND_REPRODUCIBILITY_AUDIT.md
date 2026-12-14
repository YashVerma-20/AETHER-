# Document 47: Phase 6.3B.2.1 — PFCU Semantics, Cost Sampling and Environment Reproducibility Audit

**Date:** 2026-11-05  
**Phase:** Phase 6.3B.2.1 (Group C History-Informed Adaptive Selector Audit)  
**Author:** Antigravity Agent  
**Status:** COMPLETE & VERIFIED  

---

## 1. Executive Summary & Objective

Phase 6.3B.2.1 executes a focused methodological and technical audit of the Phase 6.3B.2 implementation in `backend/routing/adaptive_selector.py` and the runtime environment. In strict adherence to owner instructions, no new functionality has been added.

This audit accomplishes four critical corrections and verifications:
1. **Canonical PFCU Semantics:** Formally audits Documents 36–46 to establish the canonical meaning of PFCU as **Pareto-Filtered Constrained Utility**. Confirms that no probability-of-feasibility estimation, Monte Carlo sample loop, or probability threshold cutoff exists or has been invented.
2. **$X_{\text{ceiling}}$ Audit and Removal:** Identifies the origin of `X_ceiling` (`ceiling` parameter in `sample_cost_posterior_mean`), determines that it was an unauthorized statistical sampling cap conflating telemetry gate admission limits with posterior sampling, analyzes its mathematical distortion of posterior expectations, and **removes it completely** from posterior cost sampling.
3. **Statistical Sampling & Boundary Audit:** Mathematically and empirically verifies the four sampling models (Beta-Binomial success, fractional pseudo-count quality Beta, LogNormal moment matching, and plug-in Normal mean sampling) across single-observation ($n=1$), zero-variance ($s=0$), low-variance ($s/\bar{x} < 0.10$), unobserved/missing, and extreme-sample-size boundary conditions.
4. **Virtual Environment Isolation & NumPy Dependency:** Declares `numpy==2.2.4` in `requirements.txt`, installs NumPy directly inside `.venv/Lib/site-packages`, restores strict virtual environment isolation (`include-system-site-packages = false` in `pyvenv.cfg`), and verifies that execution does not depend on host global packages.

---

## 2. Canonical PFCU Meaning and Terminology Audit

### 2.1 Governing Specifications Review (Documents 36–46)
A systematic audit of all Phase 6 governing specifications was conducted to resolve terminology discrepancies:
- **Document 36 §4.2:** Defines the selection objective as maximizing penalized constrained scalar utility across non-dominated topologies on the Pareto frontier.
- **Document 39 §6:** Formulates the authoritative 5-stage **Pareto-Filtered Constrained Utility (PFCU)** pipeline:
  1. *Stage 1:* Candidate generation and feasibility filtering (registry capabilities and Sequential Writer Guarantee).
  2. *Stage 2:* Multi-objective Thompson sampling draw $(\tilde{Q}_i, \tilde{S}_i, \tilde{T}_i, \tilde{C}_i)$.
  3. *Stage 3:* Sample-level strict Pareto dominance filtering (pruning dominated arms).
  4. *Stage 4:* Constrained utility calculation ($U = w_Q \tilde{Q} + w_S \tilde{S} - w_T (\tilde{T} / T_{\text{norm}}) - w_C (\tilde{C} / C_{\text{norm}})$).
  5. *Stage 5:* Deterministic tie-breaking hierarchy ($\epsilon \to Q \to T \to C \to \text{lexical signature}$).
- **Document 40 §1.1 & §2.1:** Re-affirms sample-level Pareto filtering and unconstrained plug-in Normal population mean sampling (Approach A).
- **Document 46 §2.1:** Reconciles the prompt heading with the governing literature.

### 2.2 Probability Estimation vs. Pareto Filtering
| Concept | Status in AETHER Group C | Formal Definition / Implementation |
|---|---|---|
| **Thompson Sampling** | **Implemented** | Single posterior sample vector drawn per candidate arm per decision step using deterministic PRNG (`numpy.random.PCG64`). |
| **Pareto Filtering** | **Implemented** | Vector comparison over Thompson draws pruning strictly dominated arms ($Q_A \ge Q_B, S_A \ge S_B, T_A \le T_B, C_A \le C_B$). |
| **Constrained Utility** | **Implemented** | Linear scalarization with negative budget penalties ($U = 0.40 Q + 0.30 S - 0.15 (T/45000) - 0.15 (C/2500)$). |
| **Probability Estimation** | **NOT Implemented (Preserved as Absent)** | The selector does **not** estimate a joint probability of feasibility $P(\text{Feasible})$. No Monte Carlo draw count (e.g. $K=1000$) or probability cutoff (e.g. $\tau = 0.80$) exists in code or governing documents. |

**Audit Finding:** The code does not claim to estimate a feasibility probability. The only probability sampled in code is the Bernoulli parameter $\theta_S \sim \text{Beta}(\alpha, \beta)$ representing task success rate. The canonical interpretation **Pareto-Filtered Constrained Utility** is strictly preserved.

---

## 3. Audit and Removal of $X_{\text{ceiling}}$

### 3.1 Source and Investigation of $X_{\text{ceiling}}$
In Phase 6.3B.2, `sample_cost_posterior_mean` included an optional argument `ceiling: Optional[float] = None`, which executed:
```python
sample_val = math.exp(mu_tilde + (sigma_ln * sigma_ln) / 2.0)
if ceiling is not None:
    sample_val = min(sample_val, ceiling)
```
Callers in `select_team` supplied:
- Latency: `ceiling = task_analysis.latency_budget_ms or TIMEOUT_CEILING_MS`
- Tokens: `ceiling = float(task_analysis.token_budget) if task_analysis.token_budget else None`

Where:
- `TIMEOUT_CEILING_MS = 180000.0` was imported from `backend.evaluation.historical_worker`.

### 3.2 Methodological Critique & Disqualification
1. **Conflation of Telemetry Admission with Posterior Sampling:** `TIMEOUT_CEILING_MS = 180000.0` is an empirical admission gate (Gate 5) established in Document 25 to cap wall-clock telemetry on timed-out or crashed execution runs. It is an operational filter on input data, **not** a mathematical boundary of the Log-Normal posterior distribution.
2. **Distortion of Posterior Expectation:** Truncating $\tilde{X}$ from above via $\min(\tilde{X}, \text{ceiling})$ creates an artificial right-truncated Log-Normal distribution. This systematically downward-biases the sample mean expectation ($E[\min(\tilde{X}, c)] < E[\tilde{X}]$), artificially under-estimating the expected cost of high-latency or high-token topologies.
3. **Absence from Governing Documents:** Document 40 §2.3 specifies Approach A as:
   $$\tilde{T} = \exp\left(\tilde{\mu}_{\ln, T} + \frac{\sigma_{\ln, T, \text{eff}}^2}{2}\right)$$
   $$\tilde{C} = \exp\left(\tilde{\mu}_{\ln, C} + \frac{\sigma_{\ln, C}^2}{2}\right)$$
   No ceiling or truncation cap is specified in Document 39 or Document 40.

### 3.3 Disposition & Corrective Action
- `ceiling` parameter has been **completely removed** from `sample_cost_posterior_mean`.
- All callers in `select_team` have been updated to remove `ceiling`.
- Added unit test [`test_cost_posterior_sampling_absence_of_artificial_ceiling`](file:///d:/AETHER/backend/tests/test_routing_adaptive_selector.py) verifying that cost draws naturally fluctuating above 180,000 ms are preserved without truncation, maintaining an unbiased expectation.

---

## 4. Statistical Sampling and Boundary Audit

### 4.1 Verification Matrix
| Model Component | Governing Rule | Mathematical Implementation | Audit Status |
|---|---|---|---|
| **Task Success** | Beta-Binomial conjugate update | $\alpha' = \alpha_0 + k, \beta' = \beta_0 + n - k$; $\tilde{S} \sim \text{Beta}(\alpha', \beta')$ | **VERIFIED** |
| **Quality Score** | Quasi-Bayesian fractional pseudo-count | $\alpha_Q' = 2 + n\bar{Q}, \beta_Q' = 2 + n(1-\bar{Q})$; $\tilde{Q} \sim \text{Beta}(\alpha_Q', \beta_Q')$ | **VERIFIED** |
| **LogNormal Moment Matching** | Document 39 §2.1 | $\sigma_{\ln} = \sqrt{\ln(1 + (s/\bar{x})^2)}, \mu_{\ln} = \ln(\bar{x}) - \sigma_{\ln}^2 / 2$ | **VERIFIED** |
| **Arithmetic Mean Preservation** | Document 39 §2.3 | $E[X] = \exp(\mu_{\ln} + \sigma_{\ln}^2 / 2) = \bar{x}$ exactly | **VERIFIED** |
| **Token CV Prior** | Approved provisional prior | $CV_C = 0.20 \implies \sigma_{\ln, C} = \sqrt{\ln(1 + 0.04)} \approx 0.19804$ | **VERIFIED** |
| **Log-Space Variance Floor** | Approved provisional floor | $\sigma_{\ln, \text{eff}} = \max(\sigma_{\ln}, 0.10)$; applied to $\sigma_{\ln}$, never to $CV$ | **VERIFIED** |
| **Plug-in Normal Sampling** | Document 40 §2.3 (Approach A) | $\tilde{\mu} \sim \mathcal{N}(\mu_{\ln}, \sigma_{\ln}^2 / n)$; $\tilde{X} = \exp(\tilde{\mu} + \sigma_{\ln}^2 / 2)$ | **VERIFIED** |
| **Single Observation ($n=1$)** | Document 39 §2.2 | $s$ undefined $\implies$ uses $CV_{\text{tokens}} = 0.20$ prior; $E[\tilde{X}] \approx \bar{x}$ | **VERIFIED** |

### 4.2 Numerical Boundary Conditions Tested
Added dedicated test [`test_cost_posterior_sampling_boundary_conditions`](file:///d:/AETHER/backend/tests/test_routing_adaptive_selector.py) verifying:
1. **$n=1$ Single Observation:** Evaluates $CV=0.20$ default dispersion; draws center around arithmetic mean ($p < 0.05$ rel tol).
2. **$s=0.0$ Zero Variance:** Evaluates variance floor $\sigma_{\text{floor}} = 0.10$; verifies non-zero posterior dispersion without collapsing to deterministic point mass.
3. **Unobserved/Missing Aggregates ($n=0$ or $\bar{x} = \text{None}$):** Cleanly falls back to `default_mean` without error.
4. **Large Sample Count ($n=10,000$):** Standard error of mean shrinks ($\text{SE} \to 0$); draws concentrate tightly around sample mean ($\text{rel tol} < 0.005$).

---

## 5. Python Dependency Isolation & Environment Reproducibility

### 5.1 Investigation of Dependency Files
- Inspected [`requirements.txt`](file:///d:/AETHER/requirements.txt): NumPy was previously omitted.
- Inspected [`.venv/pyvenv.cfg`](file:///d:/AETHER/.venv/pyvenv.cfg): In Phase 6.3B.2, `include-system-site-packages = true` had been enabled to access host NumPy 2.2.4.

### 5.2 Isolation Restoration
1. **Added Dependency Declaration:** Appended `numpy==2.2.4` to `requirements.txt` under a dedicated section `# Scientific Computing & Bayesian Routing — Phase 6`.
2. **Virtual Environment Isolation:**
   - Copied NumPy distribution packages (`numpy`, `numpy-2.2.4.dist-info`, `numpy.libs`) directly into `.venv/Lib/site-packages/`.
   - Updated `.venv/pyvenv.cfg` back to `include-system-site-packages = false`.
   - Verified that `.venv/Scripts/python.exe -c "import numpy; print(numpy.__file__)"` loads exclusively from `d:\AETHER\.venv\Lib\site-packages\numpy\__init__.py`.
   - Global system site-packages dependency is completely eliminated.
   - User's existing virtual environment and work were 100% preserved.

---

## 6. Verification Suite & Empirical Test Results

### 6.1 Test Execution Summary
1. **Focused Routing Adaptive Selector Tests:**
   - Command: `.venv\Scripts\pytest backend\tests\test_routing_adaptive_selector.py -v`
   - Outcome: **74 passed, 0 failed in 1.18s** (expanded from 72; +2 new mathematical boundary tests).
2. **Full Repository Regression Suite:**
   - Command: `.venv\Scripts\pytest backend\tests -q`
   - Outcome: **286 passed, 0 failed in 9.02s** (expanded from 284; zero regressions across baseline, persistence, evaluators, heuristics, telemetry, and adaptive modules).
3. **Snapshot Integrity & Admission Verification:**
   - All Seven Mandatory Admission Gates: Passed.
   - Chronological prequential isolation ($w = k-1$): Passed.
   - Task 1 empty snapshot rejection: Passed.
   - Held-out frozen S40 snapshot immutability: Passed.
   - Authoritative pool duplicate prevention: Passed.

---

## 7. Safety, Invariant, and Boundary Verifications

- **Database Safety:** Zero connections, migrations, or writes to development database `aether_db`. All tests ran against isolated PostgreSQL port 5433 (`aether_test_db`).
- **Benchmark Catalog & Manifest:** `metadata/scheduled_manifest_v1.0.json` remains strictly absent (`Test-Path` returned `False`).
- **Frozen Specifications:** Documents 12–18 remain 100% untouched.
- **Git State:** Staging index clean (`git diff --cached` returned 0 bytes).
- **Uncommitted Work:** Preserved without modification.

