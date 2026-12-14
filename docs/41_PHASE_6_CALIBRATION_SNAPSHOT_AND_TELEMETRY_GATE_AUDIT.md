# AETHER Document 41 — Phase 6.3B.1.1: Calibration Snapshot Chronology and Telemetry Gate Consistency Audit

**Phase:** Phase 6 — Adaptive Decision Engine  
**Milestone:** Phase 6.3B.1.1: Corrective Audit and Test Milestone  
**Status:** COMPLETE AND FULLY VERIFIED  
**Date:** 2026-11-05  
**Governing Documents:** Documents 12–18 (read-only), 25, 30, 36–40.

---

## 1. Executive Summary

During the architectural review of Milestone Phase 6.3B.1 (Group C Historical Evidence Retrieval and Selector Foundation), two evidence-integrity concerns were identified:
1. **Calibration Snapshot Chronology:** The initial current-task exclusion mechanism (`for_task_repetition(current_task_id)`) was insufficient on its own to guarantee strict chronological prequential isolation across calibration tasks. Specifically, while it excluded runs belonging to the current task $k$, it did not prevent future calibration task outcomes ($> k$) or held-out task outcomes ($> 40$) from contaminating the snapshot, nor did it enforce that Task 1 receives an empty snapshot ($S_0 = \emptyset$).
2. **Telemetry Gate Consistency:** In `validate_run_admission`, the operational check on Gate 5 (Complete Telemetry) used an ad-hoc unrounded duration without the 180,000 ms ceiling cap (`TIMEOUT_CEILING_MS = 180_000`) specified in Document 13 and enforced by `backend/evaluation/historical_worker.py`. Furthermore, `total_tokens` defaulted silently to `0` when missing (`None`), weakening Gate 5 relative to the historical worker.

This milestone resolved both concerns through focused, non-destructive code updates, rigorous pure-validator interfaces, and 10 new automated unit and integration tests (bringing the selector suite to 31 tests, and the full project regression suite to 243 tests, 100% passing).

---

## 2. Calibration Snapshot Chronology Enforcement

### 2.1 The Prequential Isolation Requirement
Under the approved Chronological Prequential Protocol (Documents 37–40):
- Calibration tasks are dispatched in canonical benchmark order: $t_1, t_2, \dots, t_{40}$.
- For any calibration task $k \in \{1, \dots, 40\}$, the adaptive selector must use **only** evidence admitted prior to task $k$:
  $$\mathcal{S}(k-1) = \bigcup_{i=1}^{k-1} \mathcal{D}_i$$
- Outcomes from task $k$ and all subsequent tasks $k, k+1, \dots, 40$ must **never** be visible.
- Replicate runs $r_1, r_2, r_3$ of task $k$ must observe the **exact same** historical pre-task snapshot $\mathcal{S}(k-1)$. Intra-task feedback loops (e.g. replicate $r_1$ informing $r_2$) are strictly barred.
- Task 1 must receive an empty snapshot: $\mathcal{S}_0 = \emptyset$.
- Held-out evaluation tasks $t_{41}, \dots, t_{60}$ must observe the immutable frozen snapshot $\mathcal{S}_{40}$. Held-out task outcomes must never enter any historical snapshot.

### 2.2 Canonical Task Chronology Ordering
Database insertion order or primary key UUIDs cannot be assumed to reflect benchmark chronology. To establish a trustworthy, deterministic ordering without altering the database schema, `backend/routing/adaptive_selector.py` introduces:
- `get_benchmark_catalog_mapping()`: Loads and caches the authoritative mapping from `metadata/benchmark_catalog_v1.0.json`.
- `resolve_task_chronology_index(task, db)`: Resolves any task identifier (task index integer, task key string, task UUID, or `Task` ORM object) to its canonical tuple:
  $$(\text{task\_index}, \text{protocol\_split})$$
  * Tasks $1 \le \text{task\_index} \le 40 \implies \text{protocol\_split} = \text{"CALIBRATION"}$
  * Tasks $41 \le \text{task\_index} \le 60 \implies \text{protocol\_split} = \text{"HELD\_OUT"}$

### 2.3 Snapshot Scoping (`EvidenceSnapshot.for_task_repetition`)
The scoping interface in `EvidenceSnapshot` was updated to enforce:
1. **Calibration Task 1:** Immediately returns an empty snapshot $\mathcal{S}_0$ with 0 records:
   $$\text{snapshot\_id} = \text{"S0\_task\_001\_empty"}$$
2. **Calibration Task $k > 1$:** Filters all historical records, retaining only distinct contributing tasks where:
   $$\text{contributor\_index} < k \quad \land \quad \text{contributor\_split} = \text{"CALIBRATION"}$$
   The resulting snapshot is assigned `snapshot_id = f"S{k-1}_preq_task_{k:03d}"`.
   Because this filtering depends strictly on $k$, all three repetitions $r_1, r_2, r_3$ of task $k$ receive **identical** snapshot contents.
3. **Held-Out Task $k \ge 41$:** Filters records to retain only calibration evidence ($\text{contributor\_index} \le 40$), setting `is_frozen = True` and assigning `snapshot_id = "S40_FROZEN_HELD_OUT"`.

### 2.4 Fail-Closed Contamination Rejection (`validate_snapshot_chronology`)
Rather than silently filtering or ignoring contaminated snapshots supplied from callers or external processes, `validate_snapshot_chronology()` actively inspects any supplied snapshot:
- If a snapshot supplied to calibration task $k$ contains:
  * Outcomes from task $k$ $\implies$ raises `ContaminatedSnapshotError`.
  * Outcomes from future calibration tasks $> k$ $\implies$ raises `ContaminatedSnapshotError`.
  * Outcomes from held-out tasks $\ge 41$ $\implies$ raises `ContaminatedSnapshotError`.
- If a non-empty snapshot is supplied to calibration task 1 $\implies$ raises `ContaminatedSnapshotError`.
- If a snapshot supplied to held-out task $k$ contains held-out outcomes $\ge 41$ $\implies$ raises `ContaminatedSnapshotError`.

---

## 3. Telemetry Gate Consistency Audit

### 3.1 Side-by-Side Comparison: Historical Worker vs. Selector Admission

| Dimension | `historical_worker.py` (Gate 5) | `adaptive_selector.py` (Previous) | `adaptive_selector.py` (Harmonized) | Status |
|---|---|---|---|---|
| **Latency Derivation** | Derived strictly from `(completed_at - started_at)` via `extract_run_latency`. | Ad-hoc unrounded delta `(completed_at - started_at) * 1000.0`. | Calls `extract_run_latency(run)` directly. | **ALIGNED** |
| **Execution Cap** | Capped at `TIMEOUT_CEILING_MS = 180_000` (180 seconds) per Document 13. | No cap applied (arbitrarily large durations were admitted). | Strictly capped at `TIMEOUT_CEILING_MS = 180_000`. | **ALIGNED** |
| **Non-Positive Latency** | Rejected if `wall_clock <= 0` or timestamps missing. | Rejected if `wall_clock <= 0` or timestamps missing. | Rejected if `wall_clock <= 0` or timestamps missing. | **ALIGNED** |
| **Token Extraction** | Calculated from `AgentExecutionRecord` via `calculate_token_consumption`. | Read from `telemetry_snapshot` or `run.total_tokens`. | Calculates from `AgentExecutionRecord` with fallback to `telemetry_snapshot`. | **ALIGNED** |
| **Missing Tokens (`None`)** | **Rejected** (`failed_gate = GATE_5`). | Defaulted silently to `0` (weakening Gate 5). | **Rejected** (`failed_gate = GATE_5`). Zero default removed. | **ALIGNED** |
| **Negative Tokens (`< 0`)** | **Rejected** (`failed_gate = GATE_5`). | **Rejected** (`failed_gate = GATE_5`). | **Rejected** (`failed_gate = GATE_5`). | **ALIGNED** |
| **Quality Score ($Q$)** | Requires $0.0 \le Q \le 1.0$ and non-null. | Checked $0.0 \le Q \le 1.0$ and non-null. | Requires $0.0 \le Q \le 1.0$, non-null, and rejects `NaN`/`Inf`. | **ALIGNED** |
| **Operational Status** | Requires `run.status == 'COMPLETED'`. | Requires `run.status == 'COMPLETED'`. | Requires `run.status == 'COMPLETED'`. | **ALIGNED** |
| **Evaluator Status** | Requires `eval_result.status == 'SUCCESS'`. | Requires `eval_result.status == 'SUCCESS'`. | Requires `eval_result.status == 'SUCCESS'`. | **ALIGNED** |
| **Task Success Null** | Rejected if `task_success is None`. | Rejected if `task_success is None`. | Rejected if `task_success is None`. | **ALIGNED** |

### 3.2 Verification of the 180,000 ms Execution Cap
In `backend/evaluation/historical_worker.py`:
```python
TIMEOUT_CEILING_MS = 180_000

def extract_run_latency(run: ExperimentalRun) -> Optional[int]:
    if run.started_at is None or run.completed_at is None:
        return None
    diff_seconds = (run.completed_at - run.started_at).total_seconds()
    if diff_seconds <= 0:
        return None
    duration_ms = int(round(diff_seconds * 1000))
    if duration_ms <= 0:
        return None
    return min(duration_ms, TIMEOUT_CEILING_MS)
```
`validate_run_admission` now imports and executes `extract_run_latency(run)` directly. Runs with duration exceeding 180,000 ms (e.g. 250,000 ms) are admitted with `wall_clock_ms = 180_000`, matching the historical worker exactly without inventing new rejection bounds or silently allowing uncapped latencies.

---

## 4. Test Verification Matrix

All 31 unit and integration tests in `backend/tests/test_routing_adaptive_selector.py` passed in 0.32s.

| Test ID | Test Function | Purpose & Validation | Outcome |
|---|---|---|---|
| **GATE-01** | `test_gate_1_condition_enforcement` | Rejection of non-Group-C runs (Group A, B, CUSTOM). | **PASSED** |
| **GATE-02** | `test_gate_2_split_enforcement` | Rejection of held-out and custom split tasks from admission. | **PASSED** |
| **GATE-03** | `test_gate_3_evaluator_type_enforcement` | Rejection of HUMAN and non-automated evaluations. | **PASSED** |
| **GATE-04** | `test_gate_4_evaluator_status_and_task_success` | Rejection of failed/indeterminate evaluations; admission of both True/False outcomes. | **PASSED** |
| **GATE-05A** | `test_gate_5_zero_and_negative_duration_rejected` | Rejection of 0ms, negative durations, and missing timestamps. | **PASSED** |
| **GATE-05B** | `test_gate_5_duration_above_accepted_maximum_capped` | Verification that durations > 180,000 ms are capped to 180,000 ms. | **PASSED** |
| **GATE-05C** | `test_gate_5_negative_and_missing_tokens_rejected` | Rejection of negative tokens (`-1`) and missing tokens (`None`). | **PASSED** |
| **GATE-05D** | `test_gate_5_invalid_and_missing_quality_rejected` | Rejection of $Q < 0$, $Q > 1$, `None`, `NaN`, and `Inf`. | **PASSED** |
| **GATE-05E** | `test_gate_5_valid_boundary_values_admitted` | Admission of boundary values ($1\text{ms}, 180000\text{ms}, 0\text{ tokens}, Q=0.0, Q=1.0$). | **PASSED** |
| **GATE-05F** | `test_gate_5_additional_historical_worker_invalid_cases` | Rejection of TIMED_OUT or FAILED runs under Gate 4. | **PASSED** |
| **GATE-06** | `test_gate_6_authoritative_references` | Rejection of missing task or missing/empty decision topology. | **PASSED** |
| **GATE-07** | `test_gate_7_duplicate_prevention` | Rejection of runs already incorporated into source run IDs. | **PASSED** |
| **CHRON-01** | `test_1_deliberate_supply_valid_earlier_tasks` | Calibration task 5 receives snapshot with tasks 1..4 $\implies$ admitted. | **PASSED** |
| **CHRON-02** | `test_2_deliberate_supply_current_task_outcomes_rejected` | Snapshot containing current task 5 outcomes $\implies$ raises `ContaminatedSnapshotError`. | **PASSED** |
| **CHRON-03** | `test_3_deliberate_supply_future_calibration_task_rejected` | Snapshot containing future task 7 outcomes $\implies$ raises `ContaminatedSnapshotError`. | **PASSED** |
| **CHRON-04** | `test_4_deliberate_supply_held_out_snapshot_with_calibration_evidence` | Held-out task 45 receives frozen $S_{40}$ $\implies$ admitted. | **PASSED** |
| **CHRON-05** | `test_5_deliberate_supply_held_out_snapshot_contaminated_with_held_out_outcomes` | Held-out task 45 receives snapshot with held-out task 42 $\implies$ raises `ContaminatedSnapshotError`. | **PASSED** |
| **CHRON-05B** | `test_deliberate_supply_calibration_snapshot_contaminated_with_held_out` | Calibration task 5 receives snapshot with held-out task 50 $\implies$ raises `ContaminatedSnapshotError`. | **PASSED** |
| **CHRON-06** | `test_6_three_repetitions_receive_identical_snapshot_contents` | Replicates $r_1, r_2, r_3$ of task 10 receive identical $S_9$ snapshots. | **PASSED** |
| **CHRON-07** | `test_calibration_task_1_receives_empty_snapshot_and_rejects_non_empty` | Task 1 receives empty $S_0$; non-empty snapshot $\implies$ raises `ContaminatedSnapshotError`. | **PASSED** |
| **HIER-01** | `test_tier_1_exact_cell_match` | Tier 1 exact cell lookup ($\gamma = 1.00$). | **PASSED** |
| **HIER-02** | `test_tier_2_domain_topology_fallback` | Tier 2 domain topology lookup ($\gamma = 0.50$). | **PASSED** |
| **HIER-03** | `test_tier_3_global_topology_fallback` | Tier 3 global topology lookup ($\gamma = 0.20$). | **PASSED** |
| **HIER-04** | `test_tier_4_fallback_delegation` | Tier 4 fallback delegation when cold start is detected ($\gamma = 0.00$). | **PASSED** |
| **COLD-01** | `test_compound_cold_start_scenarios` | Evaluation of $(N_{\text{tasks}} < 3) \lor (N_{\text{runs}} < 5)$. | **PASSED** |
| **FALL-01** | `test_clean_group_b_cold_start_delegation` | Group B delegation with condition `GROUP_C` preserved. | **PASSED** |
| **FALL-02** | `test_infeasible_task_handling_halts` | Unsupported capabilities halt as `INFEASIBLE_TASK` without Group A fallback. | **PASSED** |
| **SAFE-01** | `test_condition_safety_guard_rejects_non_group_c` | Invocations with non-Group-C raise `ValueError`. | **PASSED** |
| **TOPO-01** | `test_candidate_topology_writer_guarantee` | All candidate topologies contain Writer. | **PASSED** |
| **PERS-01** | `test_persist_adaptive_decision_success` | Relational persistence to `team_selection_decisions` and explanations. | **PASSED** |
| **PERS-02** | `test_persist_missing_run_id_raises` | Persistence without `run_id` raises `ValueError`. | **PASSED** |

---

## 5. Full Regression Suite Results

Executing the entire automated backend test suite:
```
pytest backend/tests -q
```
**Outcome:** **243 passed, 0 failed, 0 errors in 3.05s** (up from 233).

---

## 6. Safety and Boundary Checklist

- [x] **No posterior sampling or PFCU implemented** (deferred to Phase 6.3B.2).
- [x] **No modification to Group A or Group B selection methodology**.
- [x] **No modification to frozen Documents 12–18** (`git status docs/1*` clean).
- [x] **Zero database writes to development database `aether_db`** (5 tasks, 5 runs, 3 conditions; rev `bee8c24b9098`).
- [x] **Isolated test database `aether_test_db` used exclusively**.
- [x] **Scheduled manifest `metadata/scheduled_manifest_v1.0.json` strictly absent** (`False`).
- [x] **No files staged (`git diff --cached` clean, 0 files)**.
- [x] **No Git commit or push executed**.
- [x] **Preserved all existing uncommitted work**.

