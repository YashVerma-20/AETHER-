# AETHER Document 42 — Phase 6.3B.1.2: Calibration Snapshot Completeness, Watermark, and Identity Verification

**Phase:** Phase 6 — Adaptive Decision Engine  
**Milestone:** Phase 6.3B.1.2: Snapshot Provenance and Completeness Audit  
**Status:** COMPLETE AND FULLY VERIFIED  
**Date:** 2026-11-05  
**Governing Documents:** Documents 12–18 (read-only), 25, 30, 36–41.

---

## 1. Executive Summary

Following the completion of Milestone Phase 6.3B.1.1 (Calibration Snapshot Chronology and Telemetry Gate Consistency Audit), the architectural review identified a crucial pre-condition before posterior sampling and utility maximization could be authorized:
1. **Explicit Snapshot Provenance & Watermark Rigor:** While Phase 6.3B.1.1 successfully barred chronological contamination, it did not verify that snapshots carry unambiguous metadata declaring their protocol split, cutoff watermark, contributing run IDs, frozen status, and deterministic cryptographic fingerprint.
2. **Watermark Strictness:** Calibration task $k$ requires that the snapshot represents $\mathcal{S}(k-1)$ exactly. A snapshot with a watermark later than $k-1$ represents future leakage, while a snapshot with an older watermark ($< k-1$) represents a stale or incomplete snapshot that failed to incorporate the most recent admitted calibration evidence.
3. **Snapshot Identity vs. Watermark:** A watermark is merely an index ceiling; two snapshots can share watermark $w = 4$ while containing different evidence subsets. Snapshot identity must be cryptographically bound to contents via a SHA-256 fingerprint.
4. **Replicate Equality & Immutability:** Replicates $r_1, r_2, r_3$ of calibration task $k$ must receive identical snapshot identities and identical content fingerprints. Mutation of a snapshot post-creation must be fail-closed.
5. **Held-Out $\mathcal{S}_{40}$ Invariant:** All held-out tasks $41 \le k \le 60$ must observe the exact same frozen $\mathcal{S}_{40}$ snapshot identity and bit-for-bit identical content fingerprint.
6. **Authoritative Completeness Verification:** The system must verify that a snapshot includes all eligible, gate-admitted historical records available up to its declared watermark from an authoritative evidence pool, without requiring every benchmark task index to have valid runs.

Milestone Phase 6.3B.1.2 establishes these formal guarantees across `backend/routing/adaptive_selector.py` and `backend/routing/schemas.py`, validated by 8 new rigorous test cases (bringing `test_routing_adaptive_selector.py` to 39 passing tests and the full suite to 251 passing tests).

---

## 2. Explicit Snapshot Provenance & Watermark Architecture

### 2.1 Provenance Specification
Every historical evidence snapshot encapsulates an immutable evidentiary state with five mandatory provenance attributes:

| Attribute | Type | Description | Invariant / Constraints |
|---|---|---|---|
| `protocol_split` | `str` | Dataset partition | Strictly `"CALIBRATION"` or `"HELD_OUT"`. |
| `watermark` | `int` | Maximum included task index | $0 \le w \le 40$. Invariant: $w = k - 1$ for calibration task $k$; $w = 40$ for held-out tasks. |
| `fingerprint` | `str` | Cryptographic content digest | 64-character hexadecimal SHA-256 digest over canonical header and records. |
| `source_run_ids` | `List[str]` | Traceable contributing runs | Sorted, deduplicated list of experimental run UUID strings. |
| `is_frozen` | `bool` | Evaluation freeze flag | Strictly `True` for held-out evaluation ($\mathcal{S}_{40}$); `False` during prequential calibration. |

### 2.2 Calibration Watermark Verification Rules
For calibration task $k \in \{1, \dots, 40\}$:
- **Required Watermark:** Exactly $k - 1$.
- **Future Leakage Rejection:** Any snapshot with $w > k - 1$ is rejected immediately with `ContaminatedSnapshotError`.
- **Stale/Incomplete Watermark Rejection:** Any snapshot with $w < k - 1$ is rejected immediately with `ContaminatedSnapshotError`. A stale snapshot must not silently be accepted as $\mathcal{S}(k-1)$.
- **Task 1 Baseline:** Calibration Task 1 must receive an empty snapshot $\mathcal{S}_0$ with $w = 0$ and 0 records. Any non-empty snapshot or non-zero watermark is rejected.

### 2.3 Held-Out $\mathcal{S}_{40}$ Invariants
For held-out task $k \in \{41, \dots, 60\}$:
- **Required Watermark:** Exactly $40$.
- **Incomplete Rejection:** Watermark $< 40$ raises `ContaminatedSnapshotError` (incomplete calibration evidence).
- **Contamination Rejection:** Watermark $> 40$ raises `ContaminatedSnapshotError` (held-out contamination).
- **Frozen Status:** Must have `is_frozen == True`; unfrozen snapshots are rejected.
- **Universal Identity:** All 20 held-out tasks share the identical `snapshot_id = "S40_FROZEN_HELD_OUT"`, watermark 40, and bit-for-bit identical content fingerprint.

---

## 3. Cryptographic Fingerprinting & Immutability

### 3.1 Deterministic SHA-256 Digest Computation
Snapshot fingerprinting hashes both the provenance header and all enclosed evidence aggregates in canonical order:
```python
def _compute_content_fingerprint(self) -> str:
    hasher = hashlib.sha256()
    # Canonical header
    header = f"{self.snapshot_id}:{self.protocol_split}:{self.watermark}:{self.is_frozen}"
    hasher.update(header.encode("utf-8"))

    # Canonical record serialization sorted by (domain, complexity_tier, topology_signature)
    canonical_records = sorted(
        self._records,
        key=lambda r: (
            r.task_category,
            -1 if r.complexity_level is None else r.complexity_level,
            r.topology_signature,
        ),
    )
    for r in canonical_records:
        rec_canonical = (
            f"|rec|{r.task_category}|{r.complexity_level}|{r.topology_signature}|"
            f"{r.sample_count}|{r.distinct_tasks}|"
            f"{round(r.mean_quality_score, 6) if r.mean_quality_score is not None else 'None'}|"
            f"{round(r.std_quality_score, 6) if r.std_quality_score is not None else 'None'}|"
            f"{round(r.mean_wall_clock_ms, 3) if r.mean_wall_clock_ms is not None else 'None'}|"
            f"{round(r.std_wall_clock_ms, 3) if r.std_wall_clock_ms is not None else 'None'}|"
            f"{round(r.mean_tokens, 2) if r.mean_tokens is not None else 'None'}|"
            f"{round(r.success_rate, 4) if r.success_rate is not None else 'None'}|"
            f"{','.join(sorted(r.distinct_task_ids))}|"
            f"{','.join(sorted(r.source_run_ids))}"
        )
        hasher.update(rec_canonical.encode("utf-8"))

    return hasher.hexdigest()
```

### 3.2 Content Binding vs. Watermark Identity
The implementation guarantees that snapshots sharing identical watermarks (e.g. $w = 4$) with different contents will yield distinct fingerprints (`s1.fingerprint != s2.fingerprint`). Snapshot equivalence is determined strictly by content fingerprint, never by watermark alone.

### 3.3 Active Immutability Guard (`verify_immutability`)
Any attempt to mutate snapshot records or metadata post-creation causes `verify_immutability()` to detect a fingerprint mismatch and fail-closed:
```python
def verify_immutability(self) -> bool:
    current_fp = self._compute_content_fingerprint()
    if current_fp != self.fingerprint:
        raise ContaminatedSnapshotError(
            f"Snapshot mutation detected for snapshot '{self.snapshot_id}'. "
            f"Stored fingerprint '{self.fingerprint}' does not match recomputed '{current_fp}'."
        )
    return True
```

---

## 4. Completeness Verification Against Evidence Pool

### 4.1 Methodology
Prequential completeness requires that $\mathcal{S}(k-1)$ includes **all** eligible historical evidence admitted up to task $k-1$. However, experimental reality dictates that some benchmark tasks may fail admission gates or have zero valid completed runs.

Therefore, completeness cannot assume every task index $1 \le i \le k-1$ exists in the database. Instead, completeness is verified against an **authoritative evidence pool** $\mathcal{P}$ (the set of all gate-admitted historical records):
- For every record in $\mathcal{P}$ belonging to `CALIBRATION` with task index $t \le w$ (and not in `excluded_task_ids`):
  * The task ID $t$ must be present in the snapshot's contributing task set.
  * Every admitted run ID in that record must be present in the snapshot's `source_run_ids`.
- If any admitted evidence up to $w$ present in $\mathcal{P}$ is missing from the snapshot, `verify_completeness_against_pool` raises `ContaminatedSnapshotError`.
- Missing benchmark tasks that have no evidence in $\mathcal{P}$ are validly and safely skipped.

---

## 5. Verification Test Suite Summary

Eight dedicated audit tests were implemented in `TestSnapshotCompletenessAndIdentity` within `backend/tests/test_routing_adaptive_selector.py`:

1. `test_equal_fingerprints_for_three_repetitions`: Confirms replicates $r_1, r_2, r_3$ of calibration task 10 receive identical snapshot ID (`"S9_preq_task_010"`), identical watermark 9, and identical SHA-256 fingerprints.
2. `test_different_snapshots_different_fingerprints_same_watermark`: Confirms two snapshots with identical watermark $w = 4$ but differing records have distinct fingerprints (`s1.fingerprint != s2.fingerprint`).
3. `test_snapshot_mutation_detected`: Verifies that modifying `snapshot._records` post-creation causes `verify_immutability()` to raise `ContaminatedSnapshotError`.
4. `test_calibration_watermark_enforcement`: Confirms calibration task $k=5$ accepts watermark 4, rejects stale watermark 3, and rejects future watermark 5.
5. `test_held_out_watermark_enforcement`: Confirms held-out task 41 accepts watermark 40 with `is_frozen=True`, rejects watermark 39 (incomplete), rejects watermark 41 (> 40), and rejects watermark 40 if `is_frozen=False`.
6. `test_same_frozen_identity_across_all_held_out_tasks`: Confirms held-out tasks 41, 45, and 60 all receive `snapshot_id = "S40_FROZEN_HELD_OUT"`, watermark 40, `is_frozen=True`, and bit-for-bit identical fingerprints.
7. `test_held_out_outcomes_cannot_mutate_or_replace_s40`: Confirms injecting a held-out task outcome into $\mathcal{S}_{40}$ fails validation.
8. `test_completeness_verification_against_pool`: Confirms that `verify_completeness_against_pool` accepts complete snapshots, rejects snapshots omitting tasks present in the pool, and rejects snapshots omitting admitted run IDs.

**Execution Results:**
- `backend/tests/test_routing_adaptive_selector.py`: 39 passed in 0.35s (100% pass rate).
- Full test suite: 251 passed in 3.06s (100% pass rate).

---

## 6. Research Compliance & Methodological Integrity Checklist

| Invariant / Constraint | Verification Status | Evidence |
|---|---|---|
| Explicit Provenance Attributes | VERIFIED | `protocol_split`, `watermark`, `fingerprint`, `source_run_ids`, `is_frozen` in `EvidenceSnapshot` and `EvidenceSnapshotModel`. |
| Exact Calibration Watermark $w = k - 1$ | VERIFIED | `validate_snapshot_chronology` rejects $w > k - 1$ and $w < k - 1$. Tested in `test_calibration_watermark_enforcement`. |
| Replicate Equality ($r_1, r_2, r_3$) | VERIFIED | Tested in `test_equal_fingerprints_for_three_repetitions`. |
| Cryptographic Immutability Guard | VERIFIED | SHA-256 recomputation detects mutation. Tested in `test_snapshot_mutation_detected`. |
| Held-Out Frozen $\mathcal{S}_{40}$ Invariant | VERIFIED | Exact watermark 40, `is_frozen=True`, identical fingerprint across tasks 41–60. Tested in `test_same_frozen_identity_across_all_held_out_tasks`. |
| Completeness Verification Against Pool | VERIFIED | `verify_completeness_against_pool` checks all tasks $\le w$ in pool without requiring every benchmark index. Tested in `test_completeness_verification_against_pool`. |
| Frozen Documents 12–18 Untouched | VERIFIED | `git status --porcelain docs/12* ...` returns 0 changes. |
| Zero Database Mutations to `aether_db` | VERIFIED | All tests run against `aether_test_db:5433`. Production `aether_db` untouched. |
| Zero Staged Changes | VERIFIED | `git diff --cached` returns 0. |
| Scheduled Manifest Absent | VERIFIED | `Test-Path metadata/scheduled_manifest_v1.0.json` returns `False`. |

