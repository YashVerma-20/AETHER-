# Phase 7.4.3: Bayesian Unobserved Token Prior Provenance Audit

## 1. Executive Summary

This audit investigates the provenance, mathematical formulation, and operational role of the unobserved token cost fallback value `default_mean = 1500.0` (`PRIOR_UNOBSERVED_TOKENS`) in `backend/routing/adaptive_selector.py`.

The audit confirms that:
1. `default_mean = 1500.0` was **not newly introduced in Phase 7.4.2**; it originated in Phase 6.3 (`docs/36_PHASE_6_GROUP_C_ADAPTIVE_SELECTOR_DESIGN.md` §6 line 276) and was formally implemented during Phase 6.3B.2 (`docs/46_PHASE_6_BAYESIAN_POSTERIOR_AND_PFCU_IMPLEMENTATION.md`, Session `AETHER-20261105-049`).
2. Its mathematical role is strictly that of an **unobserved prior mean parameter** for Thompson Sampling draws when empirical token counts are missing (`mean is None` or `sample_count <= 0`).
3. It does **not fabricate** historical observations in the database; missing token measurements in `HistoricalPerformanceRecord` remain `NULL`.
4. Partial and missing token measurements are strictly excluded from Metric M-06 aggregation.
5. All approved Phase 6 mathematical constants (LogNormal moment matching, $CV_{\text{tokens}} = 0.20$, $\sigma_{\text{floor}} = 0.10$, Approach A plug-in Normal mean sampling, utility weights, and normalizers $T_{\text{norm}} = 45000, C_{\text{norm}} = 2500$) remain completely unchanged and identical to the approved specifications.

---

## 2. Provenance Traceability Matrix

| Specification / Artifact | Document Section / Line | Status / Parameter | Provenance Date |
| :--- | :--- | :--- | :--- |
| **Document 36** | §6 line 276 | `c_tilde = 1500.0` (Weakly informative prior for unobserved arms) | 2026-11-04 (Phase 6.3 Design) |
| **Document 37** | §4.3 lines 151–173 | Exact LogNormal formulation; $CV_C = 0.20$; $C_{\text{norm}} = 2500.0$ | 2026-11-05 (Phase 6.3A.1) |
| **Document 39** | §2.1–§2.3 lines 68–70 | Unobserved / missing aggregates ($\bar{x} \le 0$ or $\bar{x} = \text{null}$) fall back to weakly informative prior | 2026-11-05 (Phase 6.3A.3) |
| **Document 40** | §2.1–§2.3 | Approach A Plug-in Normal mean sampling; omission of variance uncertainty | 2026-11-05 (Phase 6.3A.4) |
| **Document 45** | §2 lines 29–98 | Reconciled provisional parameters ($CV_C = 0.20$, $\sigma_{\text{floor}} = 0.10$) | 2026-11-05 (Phase 6.3B.1.5) |
| **Document 46** | §3.3 & §3.5 | Implementation of `sample_cost_posterior_mean` and PFCU utility | 2026-11-05 (Phase 6.3B.2) |
| **Document 47** | §4.1–§4.2 | Audited boundary conditions: unobserved/missing aggregates cleanly fall back to `default_mean` | 2026-11-05 (Phase 6.3B.2.1) |
| **`adaptive_selector.py`** | Line 103 | `PRIOR_UNOBSERVED_TOKENS: float = 1500.0` | 2026-11-05 (Phase 6.3B.2) |
| **`adaptive_selector.py`** | Lines 2200, 2206, 2217 | Passed as `default_mean` when empirical token data is unobserved | 2026-11-05 (Phase 6.3B.2) |
| **Document 59** | §2.2 | Clarified that missing tokens fall back to unobserved prior ($1500.0$), never zero | 2026-11-06 (Phase 7.4.2) |

---

## 3. Mathematical Role in the Bayesian Selector

### 3.1 Thompson Sampling for Unobserved Arms
When a candidate topology lacks empirical token measurements in the historical snapshot:
1. `ev_c_mean` is `None` (or `sample_count == 0`).
2. The selector invokes `sample_cost_posterior_mean`:
   $$\text{effective\_mean} = \text{default\_mean} = 1500.0, \quad \text{effective\_count} = 1, \quad \text{effective\_std} = \text{None}$$
3. Moment matching converts the prior arithmetic expectation into log-space parameters using provisional dispersion $CV_{\text{tokens}} = 0.20$:
   $$\sigma_{\ln, C} = \sqrt{\ln(1 + 0.20^2)} \approx 0.198042$$
   $$\mu_{\ln, C} = \ln(1500.0) - \frac{\sigma_{\ln, C}^2}{2} \approx 7.3132 - 0.0196 = 7.2936$$
4. Plug-in Normal sampling draws the population mean parameter:
   $$\tilde{\mu}_C \sim \mathcal{N}\left(\mu_{\ln, C}, \frac{\sigma_{\ln, C}^2}{1}\right)$$
5. The sampled arithmetic expected cost is computed:
   $$\tilde{C} = \exp\left(\tilde{\mu}_C + \frac{\sigma_{\ln, C}^2}{2}\right)$$
   where $E[\tilde{C}] = 1500.0$ tokens.

### 3.2 Impact on Multi-Objective Utility
In the penalized scalar utility function:
$$U = w_Q \tilde{Q} + w_S \tilde{S} - w_T \left(\frac{\tilde{T}}{T_{\text{norm}}}\right) - w_C \left(\frac{\tilde{C}}{C_{\text{norm}}}\right)$$
The expected cost penalty contribution for an unobserved arm is:
$$w_C \cdot \frac{E[\tilde{C}]}{C_{\text{norm}}} = 0.15 \cdot \frac{1500.0}{2500.0} = 0.15 \cdot 0.60 = 0.090$$
This is symmetric to the unobserved latency penalty:
$$w_T \cdot \frac{E[\tilde{T}]}{T_{\text{norm}}} = 0.15 \cdot \frac{30000.0}{45000.0} = 0.15 \cdot 0.667 = 0.100$$
Together, these ensure that an unobserved candidate arm is neither overly penalized nor artificially rewarded with a zero cost.

---

## 4. Empirical Evidence and Database Safety Verification

1. **No Synthetic Token Injection**:
   - Database column `HistoricalPerformanceRecord.mean_tokens` remains `NULL` when tokens are missing or partial.
   - The value $1500.0$ is never written to `HistoricalPerformanceRecord`, `PerformanceMeasurement`, or `EvaluationResult`.
2. **Metric M-06 Protection**:
   - `extract_run_tokens` returns `None` for any run with `token_measurement_status != "COMPLETE"`.
   - `apply_historical_update` appends token values only when non-null. If all runs have missing tokens, `record.mean_tokens` remains `None`.
3. **Prequential Isolation**:
   - Candidate routing decisions rely strictly on prior snapshot evidence. The unobserved prior is applied in-memory during Thompson sampling, preserving total database isolation.

---

## 5. Audit Conclusion

The value `default_mean = 1500.0` (`PRIOR_UNOBSERVED_TOKENS`) is **fully authorized, mathematically verified, and historically consistent** with Phase 6 design documents (Doc 36, Doc 37, Doc 39, Doc 40, Doc 45, Doc 46, Doc 47). No discrepancies exist, and no code modifications or adjustments are required.

