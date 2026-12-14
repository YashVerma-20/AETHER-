# Document 45: Phase 6.3B.1.5 — Statistical Parameter Consistency Audit

**Date:** 2026-11-05  
**Phase:** Phase 6.3B.1.5 (Group C Historical Selector Implementation)  
**Author:** Antigravity Agent  
**Status:** COMPLETE & VERIFIED  

---

## 1. Executive Summary & Objective

During the review of Phase 6.3B.1.4, an unauthorized parameter deviation was identified in the narrative report and logbook entries: the provisional token coefficient of variation was cited as $CV_{\text{tokens}} = 0.30$ (instead of the approved $0.20$), and the log-normal variance floor was cited as $\sigma_{\min} = 0.05$ (instead of the approved $\sigma_{\text{floor}} = 0.10$).

Phase 6.3B.1.5 performs a complete cross-repository audit to:
1. Reconcile all occurrences in documentation, logs, and code, strictly restoring the approved provisional parameters:
   - **Provisional Token Coefficient of Variation:** $CV_{\text{tokens}} = 0.20$
   - **Provisional Log-Normal Variance Floor:** $\sigma_{\text{floor}} = 0.10$
2. Formally preserve the **provisional operational status** of these parameters, explicitly confirming that neither is empirically calibrated or frozen as a scientific constant.
3. Verify that the variance floor is mathematically applied to the log-space scale parameter ($\sigma_{\ln, \text{eff}} = \max(\sigma_{\ln}, \sigma_{\text{floor}})$) and never confused with or applied to the dimensionless coefficient of variation ($CV$).
4. Implement and verify exact moment-matching parameterization (`calculate_lognormal_moments`) adhering strictly to Documents 36–40.
5. Guarantee that all Phase 6.3B.1.4 evidence-admission improvements (Seven Mandatory Admission Gates, duplicate prevention, aggregate consistency validation, and mandatory snapshot integrity enforcement) remain fully preserved.

---

## 2. Parameter Traceability & Reconciliation Matrix

Every document from Phase 6.3A.1 through Phase 6.3A.4 consistently formulated $CV_{\text{tokens}} = 0.20$ and $\sigma_{\text{floor}} = 0.10$. The table below documents the audit and reconciliation across all files:

| Artifact | Parameter / Topic | Prior Status | Reconciled Status | Evidence / Location |
|---|---|---|---|---|
| **Doc 36 §4.2** | Log-Normal Token CV & Floor | $CV_C = 0.20$, $\sigma_{\text{floor}} = 0.10$ | **Preserved (Approved)** | Lines 129, 132 |
| **Doc 37 §4.2** | Bayesian Model Validation | $CV_C = 0.20$, $\sigma_{\text{floor}} = 0.10$ | **Preserved (Approved)** | Lines 159, 162 |
| **Doc 38 §6.2** | Operational Edge Cases | $CV_{\text{default}} = 0.20$, $\sigma_{\text{floor}} = 0.10$ | **Preserved (Approved)** | Lines 226, 237 |
| **Doc 39 §2.2–2.3** | Moment-Matching Conversion | $CV_C = 0.20$, $\sigma_{\text{floor}} = 0.10$ | **Preserved (Approved)** | Lines 52, 65 |
| **Doc 40 §2.1** | Posterior Uncertainty Parameters | $CV_C = 0.20$, $\sigma_{\text{floor}} = 0.10$ | **Preserved (Approved)** | Lines 73, 178 |
| **Doc 44 §5** | Schema Limitations Audit | Erroneous citation ($0.30$, $0.05$) | **Reconciled to $0.20$ and $0.10$** | Lines 111, 113 |
| `backend/routing/adaptive_selector.py` | Operational Constants | Defined as $0.20$ and $0.10$ | **Preserved (Approved)** | Lines 82, 83 |
| `backend/routing/__init__.py` | Package Exports | Not previously exported | **Exported explicitly** | Lines 61–63, 126–128 |
| `ANTIGRAVITY_MASTER_LOG.md` | Entry `AETHER-20261105-047` | Erroneous citation ($0.30$, $0.05$) | **Reconciled to $0.20$ and $0.10$** | Entry 047 Item 4 |
| `backend/tests/test_routing_adaptive_selector.py` | Automated Unit Tests | No dedicated constant tests | **Added 6 tests in `TestStatisticalParameterConsistency`** | Lines 2338–2429 |

---

## 3. Mathematical Verification of Moment Matching

The function [`calculate_lognormal_moments()`](file:///d:/AETHER/backend/routing/adaptive_selector.py#L86-L139) implements the exact moment-matching transformations required by Document 39 §2.1–§2.3:

### 3.1 Mathematical Formulations
Given empirical arithmetic sample mean $\bar{x} > 0$ and sample standard deviation $s \ge 0$:

1. **Relative Dispersion ($CV$):**
   - If $s$ is unrecorded (e.g. token cost where `HistoricalPerformanceRecord` lacks `std_tokens`) or sample size $N \le 1$:
     $$CV = CV_{\text{tokens}} = 0.20$$
   - If $s$ is observed with sample size $N \ge 2$:
     $$CV = \frac{s}{\bar{x}}$$

2. **Log-Space Scale Parameter ($\sigma_{\ln}$):**
   $$\sigma_{\ln} = \sqrt{\ln(1 + CV^2)}$$
   *(For $CV = 0.20$, $\sigma_{\ln} = \sqrt{\ln(1 + 0.04)} \approx 0.198042$)*.

3. **Application of Variance Floor ($\sigma_{\text{floor}}$):**
   $$\sigma_{\ln, \text{eff}} = \max\left(\sigma_{\ln}, \sigma_{\text{floor}}\right) = \max\left(\sigma_{\ln}, 0.10\right)$$
   > [!IMPORTANT]
   > **Mathematical Independence:** The variance floor $\sigma_{\text{floor}} = 0.10$ is applied **strictly to the log-space scale parameter** $\sigma_{\ln}$. It is never confused with or applied to the arithmetic coefficient of variation ($CV$). If an observed run has $CV = 0.05$ ($\sigma_{\ln} \approx 0.049969$), the floor directly enforces $\sigma_{\ln, \text{eff}} = 0.10$.

4. **Log-Space Location Parameter ($\mu_{\ln}$):**
   $$\mu_{\ln} = \ln(\bar{x}) - \frac{\sigma_{\ln, \text{eff}}^2}{2}$$

### 3.2 Invariant Guarantees
- **Arithmetic Mean Preservation:**
  $$E[X] = \exp\left(\mu_{\ln} + \frac{\sigma_{\ln, \text{eff}}^2}{2}\right) = \exp\left(\ln(\bar{x}) - \frac{\sigma_{\ln, \text{eff}}^2}{2} + \frac{\sigma_{\ln, \text{eff}}^2}{2}\right) \equiv \bar{x}$$
  The expected value of the parameterized distribution is identically equal to the empirical sample mean.
- **Population Median (Geometric Mean):**
  $$\text{GM}[X] = \text{Median}[X] = \exp(\mu_{\ln}) = \bar{x} \exp\left(-\frac{\sigma_{\ln, \text{eff}}^2}{2}\right) < \bar{x}$$
  Skewness is correctly captured; the median remains strictly less than the mean.

---

## 4. Preservation of Phase 6.3B.1.4 Evidence Integrity

The parameter reconciliation in this audit does not alter, weaken, or remove any Phase 6.3B.1.4 admission or integrity safeguards:

1. **Seven Mandatory Admission Gates:** All contributing source runs in `HistoricalPerformanceRecord.source_run_ids` must pass Gates 1–7 via `validate_run_admission()`.
2. **Authoritative Evidence Pool Retrieval:** PostgreSQL traversal resolves `ExperimentalRun`, `Task`, `TeamSelectionDecision`, and automated `EvaluationResult` records.
3. **Duplicate Run Prevention:** Gate 7 strictly rejects duplicate run IDs within `source_run_ids` and across distinct aggregate records.
4. **Aggregate / Source-Run Consistency Validation:** Empirical checks enforce `sample_count`, `success_rate`, `mean_quality_score`, `mean_wall_clock_ms`, `mean_tokens`, and sample standard deviations ($N \ge 2$) against underlying runs.
5. **Mandatory Snapshot Integrity Enforcement:** All Group C selection entry points enforce immutability fingerprints, split alignment, prequential chronology, exact watermark cutoffs, and frozen S40 invariants.

---

## 5. Verification Suite & Test Outcomes

A dedicated test suite, `TestStatisticalParameterConsistency`, was added to [`backend/tests/test_routing_adaptive_selector.py`](file:///d:/AETHER/backend/tests/test_routing_adaptive_selector.py):

| Test Method | Verified Property | Result |
|---|---|---|
| `test_approved_provisional_constants` | Confirms `PROVISIONAL_TOKEN_CV_PRIOR == 0.20` and `PROVISIONAL_VARIANCE_FLOOR == 0.10`; asserts neither is $0.30$ or $0.05$. | **PASSED** |
| `test_token_dispersion_prior_when_std_tokens_absent` | Confirms `std=None` applies $CV=0.20 \implies \sigma_{\ln} \approx 0.198042$, preserving $E[X] = \bar{x}$. | **PASSED** |
| `test_single_observation_dispersion` | Confirms $N=1$ undefined sample variance applies $CV_{\text{default}} = 0.20$, preserving $E[X] = \bar{x}$. | **PASSED** |
| `test_zero_and_low_variance_floor_enforcement` | Confirms $s=0.0$ and low variance ($CV=0.02$) enforce $\sigma_{\ln, \text{eff}} = 0.10$, preserving $E[X] = \bar{x}$. | **PASSED** |
| `test_variance_floor_not_confused_with_cv` | Confirms $\sigma_{\text{floor}} = 0.10$ applies to log-space $\sigma_{\ln}$, distinct from arithmetic $CV$. | **PASSED** |
| `test_moment_matching_with_unconstrained_variance` | Confirms exact moment matching when empirical dispersion exceeds floor ($CV=0.25$). | **PASSED** |

### Regression Suite Results
- Focused Adaptive Selector Suite: **60 passed in 0.40s** (`backend/tests/test_routing_adaptive_selector.py`).
- Repository Test Suite: **272 passed in 2.19s** (`backend/tests/`).
- Staged Changes: **0** (`git diff --cached` clean).
- Scheduled Manifest: `metadata/scheduled_manifest_v1.0.json` remains strictly absent.
- Frozen Documents 12–18: Untouched.
- Development Database: `aether_db` untouched.

