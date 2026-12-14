# AETHER — Phase 6.3B.3.1: Utility Normalizer Regression and Roadmap Consistency Audit

**Document Identifier:** `DOC-049`  
**Phase:** 6.3B.3.1  
**Date:** 2026-11-05  
**Status:** APPROVED & COMPLETED  
**Authors:** AETHER System Architecture & Agentic Engineering Team  
**Governing Documents:** Documents 12–18, 36–48  

---

## 1. Executive Summary and Authorization

Milestone Phase 6.3B.3.1 was authorized on 2026-11-05 to conduct a targeted corrective audit of the Phase 6.3B.3 deliverable and reporting artifacts.

The audit resolved three key areas:
1. **Utility Normalizer Re-alignment:** Corrected narrative inconsistencies in Document 48 and the completion report that referenced $T_{\text{norm}} = 180{,}000\text{ ms}$ and $C_{\text{norm}} = 10{,}000\text{ tokens}$. Re-affirmed that the approved provisional operational normalizers are strictly $T_{\text{norm}} = 45{,}000\text{ ms}$ and $C_{\text{norm}} = 2{,}500\text{ tokens}$, which have been faithfully implemented in `backend/routing/adaptive_selector.py`.
2. **Roadmap Consistency:** Corrected conflated forward-looking references in Document 48 and recent logs that mistakenly associated Phase 7 with benchmark experiment execution. Re-aligned all documentation with the approved 12-phase canonical AETHER roadmap, confirming that Phase 7 is **Dynamic Orchestration and Feedback Loop**, while controlled benchmark execution is strictly reserved for **Phase 10: Controlled Experiments and Research Analysis**.
3. **Synthetic Validation vs Empirical Execution Boundary:** Verified that the 20 end-to-end integration tests in `backend/tests/test_adaptive_pipeline_e2e.py` represent isolated synthetic simulations using deterministic fixtures and mocks. Re-affirmed that **no live LLM benchmark executions have occurred** and the benchmark catalog remains strictly unexecuted.

All 75 tests in `backend/tests/test_routing_adaptive_selector.py` and all 20 tests in `backend/tests/test_adaptive_pipeline_e2e.py` passed with 100% compliance. The full repository test suite reached **307 passed tests** (0 failures, 0 regressions).

---

## 2. Utility Normalizer Audit and Verification

### 2.1 The Governing Formula
The approved Constrained Utility formulation (Document 36 §3.3, Document 37 §3.2, Document 39 §6, Document 40 §2.1, and Document 46 §2.2) is:

$$U = w_Q Q + w_S S - w_T \left(\frac{T}{T_{\text{norm}}}\right) - w_C \left(\frac{C}{C_{\text{norm}}}\right)$$

With the approved provisional parameters:
- Quality weight: $w_Q = 0.40$
- Success weight: $w_S = 0.30$
- Latency weight: $w_T = 0.15$
- Token cost weight: $w_C = 0.15$
- **Latency normalizer:** $T_{\text{norm}} = 45{,}000.0\text{ ms}$
- **Token normalizer:** $C_{\text{norm}} = 2{,}500.0\text{ tokens}$
- **Tie-breaking tolerance:** $\epsilon = 10^{-6}$

### 2.2 Codebase Audit Findings
An exhaustive audit of the codebase confirmed that the runtime implementation in `backend/routing/adaptive_selector.py` has continuously maintained the approved parameters:

```python
# Lines 88-95 in backend/routing/adaptive_selector.py
PROVISIONAL_WEIGHT_QUALITY: float = 0.40
PROVISIONAL_WEIGHT_SUCCESS: float = 0.30
PROVISIONAL_WEIGHT_LATENCY: float = 0.15
PROVISIONAL_WEIGHT_TOKENS: float = 0.15
PROVISIONAL_LATENCY_NORM_MS: float = 45000.0
PROVISIONAL_TOKEN_NORM: float = 2500.0
TIE_BREAK_EPSILON: float = 1e-6
```

And in the utility evaluation function:
```python
# Lines 258-275 in backend/routing/adaptive_selector.py
def calculate_constrained_utility(
    q: float,
    s: float,
    t: float,
    c: float,
    w_q: float = PROVISIONAL_WEIGHT_QUALITY,
    w_s: float = PROVISIONAL_WEIGHT_SUCCESS,
    w_t: float = PROVISIONAL_WEIGHT_LATENCY,
    w_c: float = PROVISIONAL_WEIGHT_TOKENS,
    t_norm: float = PROVISIONAL_LATENCY_NORM_MS,
    c_norm: float = PROVISIONAL_TOKEN_NORM,
) -> float:
    return (w_q * q) + (w_s * s) - (w_t * (t / t_norm)) - (w_c * (c / c_norm))
```

### 2.3 Source of Discrepancy
The discrepancy was strictly narrative:
- In `docs/48_PHASE_6_ADAPTIVE_PIPELINE_END_TO_END_VALIDATION.md` (lines 194–195) and the Phase 6.3B.3 completion report, the text conflated the Gate 5 telemetry timeout ceiling ($T_{\text{timeout}} = 180{,}000\text{ ms}$) and an ad-hoc token ceiling ($10{,}000\text{ tokens}$) with the scalar utility normalizers.
- Furthermore, the tie-breaking margin was erroneously summarized as $\epsilon = 10^{-4}$ instead of the code's active $\epsilon = 10^{-6}$.

### 2.4 Reconciliation Actions
1. **Document 48 Updated:** Corrected lines 193–195 of `docs/48_PHASE_6_ADAPTIVE_PIPELINE_END_TO_END_VALIDATION.md` to restore $T_{\text{norm}} = 45{,}000\text{ ms}$, $C_{\text{norm}} = 2{,}500\text{ tokens}$, and $\epsilon = 10^{-6}$.
2. **Dedicated Regression Test Added:** In `backend/tests/test_routing_adaptive_selector.py`, added `test_approved_utility_normalizers_and_exact_formula`, explicitly verifying:
   - `PROVISIONAL_LATENCY_NORM_MS == 45000.0`
   - `PROVISIONAL_TOKEN_NORM == 2500.0`
   - `PROVISIONAL_LATENCY_NORM_MS != 180000.0`
   - `PROVISIONAL_TOKEN_NORM != 10000.0`
   - Analytical identity between default `calculate_constrained_utility` and manual arithmetic.

---

## 3. Candidate-Selection Behavior Verification

To confirm that the normalizers function as designed without side effects, all core selector behaviors were audited and tested:

1. **Pareto Dominance Pruning:** Evaluated sample-level non-dominated frontier filtering (`filter_pareto_non_dominated`). Preserved without degradation.
2. **Constrained Utility Evaluation:** Verified monotonic penalization: higher latency or token cost strictly reduces scalar utility proportionally to $T / 45000$ and $C / 2500$.
3. **Deterministic Tie-Breaking:** Verified deterministic hierarchical resolution ($\epsilon = 10^{-6} \to Q \to T \to C \to \text{signature}$).
4. **Candidate-Order Invariance:** Verified that input topology ordering does not alter the winning arm.
5. **PRNG Reproducibility:** Confirmed bitwise identical Thompson sampling under NumPy PCG64 PRNG with identical seeds.
6. **Fallback Behavior:** Confirmed that cold-start and capability-exhaustion fallbacks delegate to Group B while preserving `condition_id = "GROUP_C"`.
7. **Snapshot Chronology and Gate Enforcement:** Confirmed all 7 admission gates and prequential isolation sequences ($S_0 \to S_{40}$) remain 100% functional.

---

## 4. Canonical AETHER Roadmap Correction

The approved AETHER project roadmap is organized into 12 sequential research phases:

| Phase | Title | Scope & Objectives |
|:---:|:---|:---|
| **Phase 1** | Foundation Architecture | Environment, core models, database foundation |
| **Phase 2** | Multi-Agent Baseline Pipeline | Sequential LangGraph pipeline (Group A baseline) |
| **Phase 3** | Runtime Telemetry & Tracking | Latency, token, and performance measurements |
| **Phase 4** | Analysis & Metrics Engine | Empirical data processing, descriptive statistics |
| **Phase 5** | Evaluation Framework & Benchmark Catalog | 4-pillar rubric, constraints, 60-task catalog, historical worker |
| **Phase 6** | **Adaptive Decision Engine** | **Registry, task analyzer, Group B heuristic, Group C Bayesian PFCU (COMPLETE)** |
| **Phase 7** | **Dynamic Orchestration and Feedback Loop** | **Dynamic LangGraph orchestration, state passing, agent feedback loops** |
| **Phase 8** | Frontend Integration | Antigravity UI dashboards, live telemetry panels |
| **Phase 9** | Testing, Reliability and Security | Fuzzing, stress testing, security audits, failure recovery |
| **Phase 10** | **Controlled Experiments and Research Analysis** | **Live benchmark execution (60 tasks $\times$ 3 conditions $\times$ 3 replicates), statistical analysis** |
| **Phase 11** | Optimization and Demonstration | Latency optimization, model quantization comparisons, demo packaging |
| **Phase 12** | Documentation and Research Submission | Final research paper, reproduction artifact pack |

> [!CAUTION]
> Phase 7 does **not** execute the benchmark experiments. Controlled benchmark experimentation occurs strictly in **Phase 10**. No Phase 10 activities may be initiated prior to explicit owner authorization.

---

## 5. Synthetic vs. Empirical Validation Distinction

To guarantee strict scientific accuracy and prevent over-claiming, the validation methodologies are explicitly distinguished:

```mermaid
graph LR
    subgraph Synthetic Integration Testing [Phase 6.3B.3 / Phase 6.3B.3.1 - COMPLETED]
        Harness["test_adaptive_pipeline_e2e.py"]
        Harness --> Mocks["Mocked Pipelines (0 LLM Tokens)"]
        Harness --> TestDB["Isolated aether_test_db:5433"]
        Harness --> Invariants["20 Chronology & Gate Invariants"]
    end

    subgraph Live Controlled Experiments [Phase 10 - GATED / NOT AUTHORIZED]
        Manifest["metadata/scheduled_manifest_v1.0.json (ABSENT)"]
        LiveLLM["Local Ollama Inference (qwen2.5:7b)"]
        LiveDB["Production Runs Table (540 Planned Runs)"]
    end
```

1. **Individual Invariant Tests:** The 20 tests in `test_adaptive_pipeline_e2e.py` verify isolated behavioral rules (e.g., Gate 2 rejects held-out runs; $S_0$ is empty for Task 1; invalid telemetry is rejected; snapshot tampering invalidates fingerprint).
2. **Synthetic Multi-Task Sequence Simulation:** Simulated sequential task execution ($T_1 \to T_2 \to T_3$) using pre-computed synthetic evaluation outputs to verify that watermark progression, evidence accumulation, and repetition invariance operate correctly end-to-end without database corruption.
3. **Full Benchmark Execution:** **Has NOT occurred.** 0 live LLM calls were made, 0 of the 60 benchmark tasks were executed against the model server, and `metadata/scheduled_manifest_v1.0.json` remains strictly absent (`False`).

---

## 6. Safety and Invariant Audit

- **Frozen Documents 12–18:** Strictly 100% unmodified.
- **Database Safety:** Zero connections, migrations, or writes executed against development database `aether_db`. All tests executed against isolated `aether_test_db:5433`.
- **Scheduled Manifest:** `metadata/scheduled_manifest_v1.0.json` remains strictly absent.
- **Git Working Tree:** 0 files staged (`git diff --cached` clean).
- **Virtual Environment:** NumPy 2.2.4 remains strictly isolated in `.venv/Lib/site-packages`.

---

## 7. Conclusion

Phase 6.3B.3.1 has restored absolute consistency across all statistical parameters, mathematical formulations, regression tests, and roadmap documentation. Phase 6 is now rigorously and demonstrably complete.

**Next Milestone:** Phase 7: Dynamic Orchestration and Feedback Loop (awaiting explicit project owner authorization).

