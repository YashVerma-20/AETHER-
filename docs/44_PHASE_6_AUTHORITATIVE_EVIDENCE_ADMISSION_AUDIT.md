# Document 44: Phase 6.3B.1.4 — Authoritative Evidence Pool Admission and Aggregate Consistency Audit

**Date:** 2026-11-05  
**Phase:** Phase 6.3B.1.4 (Group C Historical Selector Implementation)  
**Author:** Antigravity Agent  
**Status:** COMPLETE & VERIFIED  

---

## 1. Executive Summary & Objective

In Phase 6.3B.1.3, mandatory snapshot integrity enforcement was established, guaranteeing that any empirical snapshot supplied to `GroupCAdaptiveSelector` is automatically validated against the authoritative evidence pool in PostgreSQL. However, that milestone established completeness assuming that aggregate records in `historical_performance_records` were already valid.

Phase 6.3B.1.4 closes this verification boundary by conducting a rigorous, fail-closed audit of the query path in `retrieve_authoritative_evidence_pool()`. Rather than trusting aggregate-table membership, the system now traverses every contributing source run ID, resolves the complete relational graph (`ExperimentalRun`, `Task`, `TeamSelectionDecision`, `EvaluationResult`), evaluates all **Seven Mandatory Historical Admission Gates** using authoritative historical worker logic, and mathematically verifies consistency between aggregate statistics and underlying source runs.

---

## 2. Relational Evidence Traversal Architecture

When `retrieve_authoritative_evidence_pool(db, max_watermark)` is invoked, it queries `HistoricalPerformanceRecord` filtered strictly by `protocol_origin == 'CALIBRATION'`. For each aggregate record, it resolves the underlying relational hierarchy:

```
HistoricalPerformanceRecord (CALIBRATION)
  │
  ├── source_run_ids (JSONB array of Run UUIDs)
  │     │
  │     ├── [Gate 7] Unique within aggregate & globally unique across aggregates
  │     │
  │     └── For each UUID -> ExperimentalRun:
  │           │
  │           ├── [Gate 1] condition_id == 'GROUP_C'
  │           ├── [Gate 4] run.status == 'COMPLETED'
  │           │
  │           ├── [Gate 6 Part A] -> Task:
  │           │     ├── [Gate 2] protocol_split == 'CALIBRATION' & index <= 40
  │           │     └── [Cell Match] category & complexity match aggregate
  │           │
  │           ├── [Gate 6 Part B] -> TeamSelectionDecision:
  │           │     └── [Topology Match] selected_topology canonical signature == aggregate topology
  │           │
  │           └── [Gate 3 & 4] -> EvaluationResult (AUTOMATED, sequence desc):
  │                 ├── evaluator_type == 'AUTOMATED'
  │                 ├── status == 'SUCCESS'
  │                 ├── task_success in {True, False} (No survivorship bias)
  │                 └── [Gate 5] Telemetry:
  │                       ├── 0 < wall_clock_ms <= 180,000 (extract_run_latency)
  │                       ├── total_tokens >= 0 (extract_run_tokens / snapshot)
  │                       └── 0.0 <= rubric_quality_score <= 1.0 (finite float)
```

If any contributing run fails any admission gate or cannot be fully resolved, `retrieve_authoritative_evidence_pool()` halts immediately by raising a `ContaminatedSnapshotError`.

---

## 3. The Seven Mandatory Admission Gates Audit

The audit enforces the identical semantics established in `backend/evaluation/historical_worker.py` and `backend/routing/adaptive_selector.py`:

| Gate | Description | Governing Invariant | Fail-Closed Error |
|---|---|---|---|
| **Gate 1** | Experimental Condition | `run.condition_id == 'GROUP_C'`. Group A, Group B, and custom runs are permanently barred. | `ContaminatedSnapshotError("failed GATE_1_CONDITION")` |
| **Gate 2** | Dataset Split & Watermark | `task.protocol_split == 'CALIBRATION'` and task index $\le 40$. Held-out data is permanently barred from calibration memory. When `max_watermark` is provided, runs with task index $\le \text{max\_watermark}$ form the effective slice. | `ContaminatedSnapshotError("held-out ... Gate 2 violation")` |
| **Gate 3** | Evaluator Provenance | `eval_result.evaluator_type == 'AUTOMATED'`. Human reviews and unadjudicated records cannot update empirical memory. | `ContaminatedSnapshotError("non-AUTOMATED ... Gate 3 violation")` |
| **Gate 4** | Execution & Evaluator Status | `run.status == 'COMPLETED'`, `eval_result.status == 'SUCCESS'`, and `eval_result.task_success is not None`. Both `task_success=True` and `task_success=False` are admitted. | `ContaminatedSnapshotError("failed GATE_4_EXECUTION_SUCCESS")` |
| **Gate 5** | Complete Telemetry | Wall clock duration $0 < \text{latency} \le 180,000\text{ ms}$; token count $\ge 0$; quality score finite and $0.0 \le Q \le 1.0$. | `ContaminatedSnapshotError("failed GATE_5_COMPLETE_TELEMETRY")` |
| **Gate 6** | Authoritative References | Foreign keys resolve to existing `Task` and `TeamSelectionDecision`. Topology signature matches `r.topology_signature`; cell category and complexity match aggregate. | `ContaminatedSnapshotError("does not match aggregate ... Gate 6 violation")` |
| **Gate 7** | Duplicate Prevention | Run ID must not appear more than once within `source_run_ids`, nor across distinct aggregate records. | `ContaminatedSnapshotError("duplicate source run ... Gate 7 violation")` |

### Survivorship Bias Prevention
Under Gate 4, both operational successes (`task_success=True`) and operational failures (`task_success=False`) are strictly admitted provided the automated evaluator executed successfully (`status='SUCCESS'`). This guarantees that failure rates are accurately measured in historical aggregates, preventing survivorship bias from distorting posterior utility calculations.

---

## 4. Aggregate vs. Source-Run Consistency Verification

Once all source runs are admitted, `retrieve_authoritative_evidence_pool()` verifies that the aggregate statistics stored in `HistoricalPerformanceRecord` match the empirical source runs:

1. **Sample Count Consistency:**
   $$\text{sample\_count} = \text{len}(\text{source\_run\_ids})$$
   Any discrepancy between the stored integer count and the source list length raises `ContaminatedSnapshotError`.

2. **Success Rate Consistency:**
   $$\text{expected\_sr} = \frac{\sum_{i=1}^N \mathbb{I}(\text{task\_success}_i = \text{True})}{N} \times 100.0$$
   Verified against `r.success_rate` within absolute numerical tolerance $10^{-3}$ (0.001%).

3. **Quality Score Mean Consistency:**
   $$\bar{Q} = \frac{1}{N} \sum_{i=1}^N \text{rubric\_quality\_score}_i$$
   Verified against `r.mean_quality_score` within absolute tolerance $10^{-3}$.

4. **Wall Clock Latency Mean Consistency:**
   $$\bar{L} = \frac{1}{N} \sum_{i=1}^N \text{latency\_ms}_i$$
   Verified against `r.mean_wall_clock_ms` within tolerance $10^{-1}$ (0.1 ms).

5. **Token Consumption Mean Consistency:**
   $$\bar{T} = \frac{1}{N} \sum_{i=1}^N \text{tokens}_i$$
   Verified against `r.mean_tokens` within tolerance $10^{-1}$ (0.1 tokens).

6. **Sample Dispersion & Degrees of Freedom:**
   For $N \ge 2$, sample standard deviations are computed using unbiased sample variance ($N-1$ degrees of freedom):
   $$s_Q = \sqrt{\frac{1}{N-1}\sum_{i=1}^N (Q_i - \bar{Q})^2}, \quad s_L = \sqrt{\frac{1}{N-1}\sum_{i=1}^N (L_i - \bar{L})^2}$$
   Verified against `r.std_quality_score` (tol $10^{-3}$) and `r.std_wall_clock_ms` (tol $10^{-1}$).
   For $N = 1$, sample standard deviation is mathematically undefined ($0/0$) and stored as $0.0$; the verifier asserts that stored standard deviations are identically $0.0$.

---

## 5. Schema Limitations and Methodological Documentation

In accordance with AETHER research integrity standards, we explicitly document existing database schema limitations rather than inventing unrecorded values:

1. **Absence of Token Standard Deviation Column:**
   `HistoricalPerformanceRecord` stores `mean_tokens`, but contains no `std_tokens` column. Consequently, token dispersion cannot be verified directly from the aggregate record alone. This empirical schema constraint directly justifies the provisional token coefficient of variation assumption ($\text{CV}_{\text{tokens}} = 0.20$) formalized in Documents 39 and 40.
2. **Degrees of Freedom at $N=1$:**
   Single-observation cells cannot compute sample variance. The schema stores $0.0$, and the Group C selector enforces variance floor bounds ($\sigma_{\text{floor}} = 0.10$) during posterior parameterization rather than treating $0.0$ as zero true uncertainty.
3. **Canonical Topology Signatures:**
   Topologies are derived strictly from authoritative `TeamSelectionDecision.selected_topology` records using `resolve_topology_signature()` (e.g. `Analyst->Writer`), prohibiting heuristic reconstruction from `AgentExecutionRecord`.

---

## 6. Test Suite and Verification Evidence

A dedicated test class, `TestAuthoritativeEvidenceAdmissionAndConsistency`, was implemented in `backend/tests/test_routing_adaptive_selector.py`:

| Test Name | Verified Condition | Outcome |
|---|---|---|
| `test_invalid_group_a_or_b_source_run_rejected` | Rejects aggregate containing `condition_id='GROUP_A'` (Gate 1). | PASSED |
| `test_held_out_source_run_rejected` | Rejects aggregate containing held-out task index 45 / split `HELD_OUT` (Gate 2). | PASSED |
| `test_non_automated_or_unsuccessful_evaluator_rejected` | Rejects `evaluator_type='HUMAN'` (Gate 3) and `status='FAILED'` (Gate 4). | PASSED |
| `test_invalid_telemetry_rejected` | Rejects duration $\le 0$, negative tokens, and out-of-bound quality (Gate 5). | PASSED |
| `test_missing_task_or_topology_references_rejected` | Rejects missing Task/Decision or mismatched topology attribution (Gate 6). | PASSED |
| `test_duplicate_source_run_ids_rejected` | Rejects duplicate run IDs within and across aggregates (Gate 7). | PASSED |
| `test_inconsistent_aggregate_statistics_rejected` | Rejects sample count mismatch and quality mean inconsistency. | PASSED |
| `test_valid_aggregate_with_mixed_success_and_failure_admitted` | Admits aggregate with 1 success + 1 failure; verifies $\text{success\_rate}=50.0\%$. | PASSED |

### Regression Suite Results
- Focused Selector Suite: **54 passed in 0.33s** (`backend/tests/test_routing_adaptive_selector.py`).
- Repository Test Suite: **266 passed in 2.31s** (`backend/tests/`).
- Staged Changes: **0** (`git diff --cached` is clean).
- Scheduled Manifest: `metadata/scheduled_manifest_v1.0.json` remains strictly absent.
- Frozen Documents 12–18: Untouched.

