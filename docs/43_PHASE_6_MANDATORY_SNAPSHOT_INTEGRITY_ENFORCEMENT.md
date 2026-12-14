# AETHER Document 43 — Phase 6.3B.1.3: Mandatory Snapshot Integrity Enforcement Audit

**Phase:** Phase 6 — Adaptive Decision Engine  
**Milestone:** Phase 6.3B.1.3: Mandatory Snapshot Integrity Enforcement Audit  
**Status:** COMPLETE AND FULLY VERIFIED  
**Date:** 2026-11-05  
**Governing Documents:** Documents 12–18 (read-only), 25, 30, 36–42.

---

## 1. Executive Summary

Milestone Phase 6.3B.1.2 established cryptographic content fingerprinting, exact watermark bounds, replicate equality, and pool completeness verification. However, an architectural enforcement audit revealed critical bypass risks:
1. **Vulnerability in Caller-Supplied Evidence Pools:** In Phase 6.3B.1.2, `verify_completeness_against_pool(available_pool, db)` relied directly on a caller-supplied `available_pool`. If a caller passed an arbitrary, truncated pool (e.g. containing only task 1 while the database contained tasks 1, 2, and 3), the validator evaluated completeness only relative to that incomplete list, falsely certifying completeness.
2. **Selector Bypass Risk:** In `GroupCAdaptiveSelector.select_team`, when a caller directly supplied an `EvidenceSnapshot`, the selector executed `validate_snapshot_chronology` but did **not** automatically verify completeness against the authoritative PostgreSQL experience store. An incomplete or modified snapshot could bypass completeness checks simply by being passed directly to `select_team`.
3. **Disparate Validation Boundaries:** Without an authoritative pool constructor and mandatory multi-guard enforcement, public entry points could diverge in their evidentiary guarantees.

This milestone resolves all identified enforcement gaps. It introduces the authoritative evidence pool query `retrieve_authoritative_evidence_pool()`, implements the Six Mandatory Snapshot Integrity and Completeness Guards (`validate_snapshot_mandatory_integrity()`), binds every public selection entry point to this fail-closed boundary, and validates enforcement with 7 new automated tests (bringing `test_routing_adaptive_selector.py` to 46 passing tests and the full project regression suite to 258 passing tests).

---

## 2. Trace of the Authoritative Evidence Source

### 2.1 Audit Questions & Architectural Findings

| Question | Architectural Status & Audit Finding | Implementation Evidence |
|---|---|---|
| **Where is `available_pool` constructed?** | Previously constructed ad-hoc by callers. Corrected to originate centrally and authoritatively from `retrieve_authoritative_evidence_pool(db, max_watermark)`. | `backend/routing/adaptive_selector.py` |
| **Does it originate from authoritative records and admitted runs?** | Yes. Queries `historical_performance_records` with `protocol_origin == 'CALIBRATION'`. Each aggregate's `source_run_ids` are joined against `experimental_runs` and `tasks`. | `retrieve_authoritative_evidence_pool()` |
| **Does the query apply all seven admission gates?** | Yes. All source records are produced by `HistoricalPerformanceWorker` which applies Gates 1–7. Additionally, `retrieve_authoritative_evidence_pool()` revalidates Gate 1 (`condition_id == 'GROUP_C'`), Gate 2 (`protocol_split == 'CALIBRATION'`), Gate 6 (valid `task_id` and non-null FKs), and Gate 7 (duplicate prevention). | `backend/routing/adaptive_selector.py` |
| **Does it include every eligible record up to watermark?** | Yes. Evaluates all calibration records; for any task index $t \le \text{max\_watermark}$, all admitted records are incorporated. | `retrieve_authoritative_evidence_pool()` |
| **Are duplicate or unresolved source records rejected?** | Yes. Dangling run UUIDs, non-UUID strings, or duplicate run occurrences across partitions fail closed immediately with `ContaminatedSnapshotError`. | `retrieve_authoritative_evidence_pool()` |
| **Can the caller supply an arbitrary incomplete pool?** | **No longer possible.** When `db` is available, `verify_completeness_against_pool` checks caller pools against `retrieve_authoritative_evidence_pool(db)` and rejects truncated pools. When `db is None` with `require_authoritative=True`, caller pools fail closed. | `verify_completeness_against_pool()` |

### 2.2 Authoritative Evidence Pool Construction Logic
```python
def retrieve_authoritative_evidence_pool(
    db: Session,
    max_watermark: Optional[int] = None,
) -> List[HistoricalTopologyAggregate]:
    """Retrieve the authoritative historical evidence pool from PostgreSQL.

    Strict Invariants:
      1. Protocol Origin: strictly 'CALIBRATION'.
      2. Authoritative Run Resolution: Each source_run_id must resolve to an existing
         ExperimentalRun and Task. Any unresolvable reference raises ContaminatedSnapshotError.
      3. Contamination Rejection: Any record containing held-out runs raises ContaminatedSnapshotError.
      4. Duplicate Prevention: Duplicate run IDs across records are rejected (Gate 7).
      5. Watermark Filtering: If max_watermark is provided, only calibration tasks with
         task_index <= max_watermark are included.
    """
    ...
```

---

## 3. The Six Mandatory Snapshot Integrity and Completeness Guards

Every public Group C selection path executes the mandatory validation sequence before candidate scoring, evidence retrieval, or fallback evaluation:

```mermaid
flowchart TD
    Start["Public Selection Call (select_team)"] --> G1["Guard 1: verify_immutability() (SHA-256 Digest Recomputed)"]
    G1 --> G2["Guard 2: validate_declared_split() (CALIBRATION vs. HELD_OUT)"]
    G2 --> G3["Guard 3: validate_snapshot_chronology() (Prequential Isolation, Contamination Check)"]
    G3 --> G4["Guard 4: validate_watermark_bounds() (Exact Cutoff w = k - 1 or w = 40)"]
    G4 --> G5["Guard 5: validate_frozen_status() (is_frozen == True for Held-Out)"]
    G5 --> G6["Guard 6: validate_snapshot_identity() (S40_FROZEN_HELD_OUT or S{k-1})"]
    G6 --> G7["Guard 7: verify_authoritative_completeness() (Checked vs. PostgreSQL Pool)"]
    G7 --> Proceed["Proceed to Candidate Scoring & Decision Generation"]
```

### 3.1 Guard Details
1. **Guard 1 (Immutability):** Recomputes SHA-256 digest over canonical metadata headers and sorted record serializations. Any post-creation record modification raises `ContaminatedSnapshotError`.
2. **Guard 2 (Split Alignment):** Rejects any snapshot whose `protocol_split` does not match the target task's split (e.g. held-out snapshot supplied to calibration task).
3. **Guard 3 (Chronology & Prequential Content):** Rejects outcomes from current task $k$, future calibration tasks $> k$, and held-out tasks $> 40$. Enforces Task 1 empty baseline ($\mathcal{S}_0 = \emptyset$).
4. **Guard 4 (Exact Watermark Cutoff):** For calibration task $k$, strictly requires $w = k - 1$. Rejects stale watermarks ($w < k - 1$) and future leakage ($w > k - 1$). For held-out tasks, strictly requires $w = 40$.
5. **Guard 5 (Frozen Execution Status):** Strictly requires `is_frozen == True` for all held-out tasks ($41 \le k \le 60$). Calibration tasks must have `is_frozen == False`.
6. **Guard 6 (Canonical Identity Consistency):** Strictly requires `snapshot_id == "S40_FROZEN_HELD_OUT"` for all held-out tasks. Calibration task 1 requires `S0` prefix.
7. **Guard 7 (Authoritative Completeness):** Verifies snapshot against `retrieve_authoritative_evidence_pool(db)`. If any admitted evidence up to watermark $w$ present in PostgreSQL is missing from the snapshot, raises `ContaminatedSnapshotError`.

---

## 4. Public Group C Selection Entry Points Audited

Two public selection entry points exist in `backend/routing`:
1. `GroupCAdaptiveSelector.select_team(task_analysis, condition_id, snapshot, ...)`
2. `select_team_adaptively(task_analysis, condition_id, snapshot, ...)` (convenience functional wrapper)

**Audit Findings:**
- Both entry points require a non-null target task reference (`task_key`, `task_id`, or `current_task_id`). Missing task references fail closed with `ValueError`.
- Both entry points invoke `validate_snapshot_mandatory_integrity()` with live database session `db`.
- Callers cannot bypass integrity checks by constructing an `EvidenceSnapshot` directly: any caller-supplied snapshot is fully subjected to all seven guards before candidate evaluation.
- Both entry points produce bit-for-bit identical results on valid snapshots and fail closed with identical exceptions on corrupted or incomplete snapshots.

---

## 5. Verification Test Suite Summary

Seven dedicated enforcement tests were implemented under `TestMandatorySnapshotIntegrityEnforcement` in `backend/tests/test_routing_adaptive_selector.py`:

1. `test_incomplete_caller_supplied_pool_cannot_establish_authoritative_completeness`: Confirms that passing a caller-supplied pool missing database records raises `ContaminatedSnapshotError`.
2. `test_incomplete_snapshot_rejected_before_selection`: Confirms that supplying an incomplete snapshot to `select_team` fails closed before selection.
3. `test_snapshot_with_mutated_record_rejected_before_selection`: Confirms that modifying snapshot records post-creation raises `ContaminatedSnapshotError` before selection.
4. `test_stale_snapshot_rejected_before_selection`: Confirms that supplying a stale snapshot ($w=3 < 4$ for task 5) raises `ContaminatedSnapshotError` before selection.
5. `test_snapshot_with_valid_fingerprint_but_incorrect_provenance_rejected`: Confirms that a snapshot with valid fingerprint but incorrect protocol split or watermark cutoff is rejected before selection.
6. `test_all_held_out_selections_enforce_same_frozen_s40_identity`: Confirms that held-out tasks reject non-canonical snapshot IDs, reject unfrozen snapshots, and enforce bit-for-bit identical fingerprints across tasks 41–60.
7. `test_all_group_c_public_entry_points_enforce_same_boundary`: Confirms that `GroupCAdaptiveSelector.select_team` and `select_team_adaptively` enforce the exact same validation boundary.

**Execution Results:**
- `backend/tests/test_routing_adaptive_selector.py`: **46 passed** in 0.37s (100% pass rate).
- Full test suite: **258 passed** in 2.16s (100% pass rate).

---

## 6. Research Compliance & Methodological Integrity Checklist

| Invariant / Constraint | Verification Status | Evidence |
|---|---|---|
| Authoritative Evidence Pool Query | VERIFIED | `retrieve_authoritative_evidence_pool(db)` joins `HistoricalPerformanceRecord`, `ExperimentalRun`, and `Task`. |
| Incomplete Caller Pool Rejection | VERIFIED | `verify_completeness_against_pool` checks caller pools against authoritative DB pool. |
| Automatic Pre-Selection Validation | VERIFIED | `validate_snapshot_mandatory_integrity()` called on all `select_team` paths. |
| Fingerprint & Immutability Enforcement | VERIFIED | Tested in `test_snapshot_with_mutated_record_rejected_before_selection`. |
| Watermark Strictness Enforcement | VERIFIED | Tested in `test_stale_snapshot_rejected_before_selection`. |
| Frozen S40 Identity Enforcement | VERIFIED | Tested in `test_all_held_out_selections_enforce_same_frozen_s40_identity`. |
| Entry Point Consistency | VERIFIED | Tested in `test_all_group_c_public_entry_points_enforce_same_boundary`. |
| Frozen Documents 12–18 Untouched | VERIFIED | `git status --porcelain docs/12* ...` returns 0 changes. |
| Zero Database Mutations to `aether_db` | VERIFIED | All tests run against `aether_test_db:5433`. Production `aether_db` untouched. |
| Zero Staged Changes | VERIFIED | `git diff --cached` returns 0. |
| Scheduled Manifest Absent | VERIFIED | `Test-Path metadata/scheduled_manifest_v1.0.json` returns `False`. |

