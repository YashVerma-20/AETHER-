# AETHER — Phase 6.3B.3: Adaptive Pipeline End-to-End Integration and Multi-Task Sequence Validation

**Document Identifier:** `DOC-048`  
**Phase:** 6.3B.3  
**Date:** 2026-11-05  
**Status:** ACCEPTED / COMPLETED  
**Authors:** AETHER System Architecture & Agentic Engineering Team  
**Governing Documents:** Documents 12–18, 36–47  

---

## 1. Executive Summary and Authorization

Milestone Phase 6.3B.3 was explicitly authorized by the project owner on 2026-11-05 to implement and validate the end-to-end integration of the Group C history-informed adaptive selector across the approved 60-task benchmark sequence (Tasks 1–40 calibration, Tasks 41–60 held-out).

The primary objective was to verify that:
1. Historical evidence is admitted only through the approved seven eligibility gates.
2. Calibration tasks use strictly chronological prequential snapshots ($S_0 \to \text{Task } 1 \to S_1 \to \dots \to S_{40}$).
3. All three repetitions ($r_1, r_2, r_3$) of a task use the identical prior snapshot $S(k-1)$.
4. Calibration evidence is frozen after Task 40 ($S_{40}$, watermark=40, `is_frozen=True`, canonical ID `S40_FROZEN_HELD_OUT`).
5. Held-out tasks 41–60 all use the exact frozen $S_{40}$ snapshot with bit-for-bit identical fingerprints.
6. Held-out outcomes never influence Group C's historical evidence or future decisions (Gate 2 fail-closed).
7. Group A, Group B, and Group C remain methodologically separated across execution, selection, and evidence pathways.
8. API and orchestration integration in `backend/routes/tasks.py` makes routing dynamic and fail-closed.
9. A deterministic synthetic test harness verifies these invariants across 20 distinct integration test cases in `backend/tests/test_adaptive_pipeline_e2e.py`.

All 20 test cases in `backend/tests/test_adaptive_pipeline_e2e.py` and all 74 tests in `backend/tests/test_routing_adaptive_selector.py` passed with 100% compliance. The full test suite reached **306 passed tests** (0 failures, 0 regressions).

> [!IMPORTANT]
> This milestone was strictly an integration and synthetic validation milestone. **No live LLM benchmark experiments were launched, and no empirical benchmark data was recorded.** Live benchmark execution remains gated to future phase milestones.

---

## 2. Architecture and Orchestration Integration

### 2.1 Route Handler Conditioning in `backend/routes/tasks.py`
In `backend/routes/tasks.py`, the previous hardcoded `TeamSelectionDecision` was replaced with conditional routing that branches strictly on `condition_id`:

```python
if condition_id == "GROUP_A":
    decision = TeamSelectionDecision(
        run_id=run.id,
        task_id=task.id,
        condition_id="GROUP_A",
        selected_topology=["Researcher", "Analyst", "Writer", "Reviewer"],
        candidate_topologies=[["Researcher", "Analyst", "Writer", "Reviewer"]],
        confidence_score=1.0,
    )
    # Fixed baseline invariant explanation...

elif condition_id == "GROUP_B":
    analyzer = TaskAnalyzer()
    task_analysis = analyzer.analyze_task(
        task_prompt=task_prompt,
        task_key=task.task_key if task else None,
        task_id=str(task.id) if task else None,
        declared_category=task.category if task else task_category,
        declared_complexity=task.complexity_level if task else task_complexity,
        deterministic_constraints=payload.deterministic_constraints,
        db_task=task,
    )
    heuristic_res = select_team_heuristically(
        task_analysis=task_analysis,
        run_id=run.id,
        task_id=task.id,
    )
    persist_team_selection_decision(
        db=db,
        task_id=task.id,
        decision_result=heuristic_res,
        run_id=run.id,
    )

elif condition_id == "GROUP_C":
    analyzer = TaskAnalyzer()
    task_analysis = analyzer.analyze_task(
        task_prompt=task_prompt,
        task_key=task.task_key if task else None,
        task_id=str(task.id) if task else None,
        declared_category=task.category if task else task_category,
        declared_complexity=task.complexity_level if task else task_complexity,
        deterministic_constraints=payload.deterministic_constraints,
        db_task=task,
    )
    adaptive_res = select_team_adaptively(
        task_analysis=task_analysis,
        condition_id="GROUP_C",
        current_task_id=task.task_key if (task and task.task_key) else (str(task.id) if task else None),
        task_id=task.id,
        run_id=run.id,
        run_number=run_number,
        db_session=db,
    )
    persist_adaptive_selection_decision(
        db=db,
        task_id=task.id,
        decision_result=adaptive_res,
        run_id=run.id,
    )
```

### 2.2 Fail-Closed Transactional Boundary
If any error occurs during task analysis, snapshot retrieval, posterior sampling, or decision persistence during controlled execution, the database session immediately executes `db.rollback()` and raises `HTTPException(status_code=500)` with detailed diagnostics. Zero inconsistent or partially written records persist.

### 2.3 Historical Evidence Worker Gating
Historical experience updates remain strictly quarantined in `backend/routes/tasks.py`:
```python
if is_controlled and condition_id == "GROUP_C" and getattr(task, "protocol_split", "") == "CALIBRATION":
    hw_res = process_run_for_historical_store(
        db=db,
        run_id=run.id,
        evaluator_type=payload.evaluator_type,
    )
```
Neither Group A, Group B, Custom executions, nor Group C held-out tasks are ever submitted to the historical update worker.

---

## 3. Sequence and Isolation Invariants

```mermaid
graph TD
    subgraph Calibration Tasks [Calibration Split: Tasks 1 to 40]
        S0["S0 (Empty Snapshot, w=0)"] --> T1["Task 001 (r1, r2, r3)"]
        T1 --> A1["Admit r1, r2, r3 via 7 Gates"]
        A1 --> S1["S1 (w=1)"]
        S1 --> T2["Task 002 (r1, r2, r3)"]
        T2 --> A2["Admit r1, r2, r3 via 7 Gates"]
        A2 --> Dots["..."]
        Dots --> S40["S40 Frozen Snapshot (w=40, is_frozen=True)"]
    end

    subgraph Held-Out Evaluation [Held-Out Split: Tasks 41 to 60]
        S40 --> T41["Task 041"]
        S40 --> T42["Task 042"]
        S40 --> T60["Task 060"]
        T41 -.->|BLOCKED Gate 2| Store["Historical Experience Store"]
        T42 -.->|BLOCKED Gate 2| Store
        T60 -.->|BLOCKED Gate 2| Store
    end

    subgraph Independent Baselines [Methodological Separation]
        GA["Group A (Fixed Baseline)"] -.->|BLOCKED Gate 1| Store
        GB["Group B (Static Heuristics)"] -.->|BLOCKED Gate 1| Store
    end
```

### 3.1 Prequential Sequence ($S_0 \to S_{40}$)
1. **Task 1 ($S_0$):** Calibration Task 1 receives an empty snapshot with 0 records and watermark 0 (`S0_task_001_empty`). It delegates to Group B via cold-start fallback while recording `condition_id="GROUP_C"`.
2. **Monotonic Accumulation:** For each subsequent calibration task $k$, the snapshot watermark is strictly $k-1$. Outcomes from tasks $\ge k$ are strictly excluded.
3. **Repetition Invariance:** All 3 repetitions ($r_1, r_2, r_3$) of task $k$ evaluate under the exact same snapshot $S(k-1)$ with bit-for-bit identical content fingerprints.
4. **Frozen Held-Out Isolation ($S_{40}$):** At Task 40, calibration terminates. Held-out tasks 41–60 all receive the canonical snapshot `S40_FROZEN_HELD_OUT` (`watermark=40`, `is_frozen=True`).
5. **Bidirectional Held-Out Firewall:**
   - Held-out outcomes cannot update historical memory (Gate 2 fail-closed).
   - Held-out tasks cannot observe outcomes from other held-out tasks (e.g., Task 42 cannot see Task 41).

---

## 4. Test Suite and Verification Matrix

The test suite in `backend/tests/test_adaptive_pipeline_e2e.py` enforces 20 dedicated integration tests:

| Test Identifier | Name / Target | Invariant Verified | Outcome |
|:---|:---|:---|:---:|
| **E2E-01** | `test_01_empty_initial_snapshot_for_task_1` | Task 1 begins with empty snapshot $S_0$ (w=0, records=[]); delegates to Group B cold-start. | **PASSED** |
| **E2E-02** | `test_02_successful_chronological_accumulation` | Chronological evidence accumulation across Tasks 1..k grows monotonically without omissions. | **PASSED** |
| **E2E-03** | `test_03_rejection_of_current_task_leakage` | Prequential isolation prevents current task outcomes from entering its snapshot. | **PASSED** |
| **E2E-04** | `test_04_rejection_of_future_task_leakage` | Snapshots containing future tasks or exceeding permitted watermark are rejected. | **PASSED** |
| **E2E-05** | `test_05_same_snapshot_across_three_repetitions` | All three repetitions $r_1, r_2, r_3$ of task $k$ share the exact same pre-task snapshot $S(k-1)$. | **PASSED** |
| **E2E-06** | `test_06_correct_watermark_progression` | Monotonic watermark progression $S_0 \dots S_{40}$; stale or future watermarks fail closed. | **PASSED** |
| **E2E-07** | `test_07_duplicate_run_rejection` | Duplicate source run rejection at worker and pool resolution levels (Gate 7). | **PASSED** |
| **E2E-08** | `test_08_invalid_telemetry_rejection` | Historical store rejects records with invalid telemetry (Gate 5). | **PASSED** |
| **E2E-09** | `test_09_calibration_only_historical_updates` | Only calibration tasks update historical store; custom tasks fail Gate 2. | **PASSED** |
| **E2E-10** | `test_10_exact_s40_freeze` | $S_{40}$ calibration freeze requires `is_frozen=True`, `watermark=40`, ID=`S40_FROZEN_HELD_OUT`. | **PASSED** |
| **E2E-11** | `test_11_shared_frozen_snapshot_across_all_held_out_tasks` | All held-out tasks (41–60) share identical frozen $S_{40}$ snapshot and identical fingerprint. | **PASSED** |
| **E2E-12** | `test_12_held_out_update_rejection` | Held-out task runs are rejected by historical store (Gate 2). | **PASSED** |
| **E2E-13** | `test_13_held_out_cross_task_leakage_rejection` | Held-out tasks cannot receive outcomes from other held-out tasks. | **PASSED** |
| **E2E-14** | `test_14_group_a_isolation` | Group A runs execute fixed baseline, never update historical store, fail Gate 1 if attempted. | **PASSED** |
| **E2E-15** | `test_15_group_b_isolation` | Group B runs execute heuristic selector, never query/update historical store, fail Gate 1. | **PASSED** |
| **E2E-16** | `test_16_group_c_fallback_provenance` | Group C fallback records provenance, delegates to Group B, preserves `condition_id="GROUP_C"`. | **PASSED** |
| **E2E-17** | `test_17_candidate_order_reproducibility` | Deterministic candidate ordering and tie-breaking produce 100% reproducible selections. | **PASSED** |
| **E2E-18** | `test_18_snapshot_fingerprint_integrity` | Snapshot immutability guard detects field tampering and raises `ContaminatedSnapshotError`. | **PASSED** |
| **E2E-19** | `test_19_failure_and_recovery_behavior` | Controlled execution fails closed on selector error (HTTP 500, rollback, 0 persisted rows). | **PASSED** |
| **E2E-20** | `test_20_no_accidental_development_database_writes` | Database safety isolation blocks direct connections to development engine under pytest. | **PASSED** |

---

## 5. Statistical and Methodological Integrity

1. **Approved Statistical Constants:**
   - Provisional token dispersion prior: $CV_{\text{tokens}} = 0.20$
   - Variance floor: $\sigma_{\text{floor}} = 0.10$
   - Constrained utility weights: $w_Q = 0.40, w_S = 0.30, w_T = 0.15, w_C = 0.15$
   - Normalization denominators: $T_{\text{norm}} = 45{,}000\text{ ms}, C_{\text{norm}} = 2{,}500\text{ tokens}$
   - Tie-breaking margin: $\epsilon = 10^{-6}$
2. **PFCU Semantics:** Preserved as Pareto-Filtered Constrained Utility without unapproved feasibility probability cutoffs or Monte Carlo sample loops.
3. **Log-Normal Posterior Expectation:** Preserved without artificial truncation ceiling $X_{\text{ceiling}}$, eliminating downward distortion.
4. **Virtual Environment Isolation:** Preserved with isolated NumPy 2.2.4 and `include-system-site-packages = false`.
5. **Database Safety:** Zero connections or writes to development database `aether_db`; all tests executed on isolated `aether_test_db:5433`.
6. **Frozen Specifications:** Documents 12–18 remain 100% unmodified.

---

## 6. Conclusion and Next Milestones

Phase 6.3B.3 completes the implementation, integration, and validation of the Phase 6 Adaptive Decision Engine. Group A (fixed baseline), Group B (deterministic heuristic), and Group C (Bayesian PFCU adaptive) are fully integrated into the backend runtime, with strict prequential isolation, seven-gate evidence admission, and fail-closed security.

**Canonical AETHER Roadmap:**
- **Phase 6:** Adaptive Decision Engine (Completed).
- **Phase 7:** Dynamic Orchestration and Feedback Loop (Next).
- **Phase 8:** Frontend Integration.
- **Phase 9:** Testing, Reliability and Security.
- **Phase 10:** Controlled Experiments and Research Analysis (Gated Live Execution).
- **Phase 11:** Optimization and Demonstration.
- **Phase 12:** Documentation and Research Submission.

> [!NOTE]
> Phase 7 implements dynamic orchestration workflows and feedback loops; live controlled benchmark execution occurs exclusively in Phase 10 upon explicit owner authorization.

