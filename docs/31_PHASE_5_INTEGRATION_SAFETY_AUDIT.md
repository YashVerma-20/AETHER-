# Document 31: Phase 5 Integration Safety, Trust-Boundary, and Consistency Audit

## 1. Executive Summary

This document presents the independent security, trust-boundary, and transactional consistency audit of the Phase 5 Evaluation Pipeline Integration (`backend/routes/tasks.py`, `backend/evaluation/`, and supporting database models) conducted during Milestone 1.1.

Following the initial pipeline wiring in Milestone 1, this audit resolved critical API trust vulnerabilities, enforced strict evaluator provenance, established robust transactional isolation across failure boundaries, harmonized non-frozen rubric documentation weights with frozen Document 14, and validated system invariants across 167 automated test cases (including 14 dedicated trust-boundary and consistency tests).

---

## 2. API Trust-Boundary Audit: The Seven Security Inquiries

An exhaustive review of `POST /api/tasks/execute`, its Pydantic schemas, database models, and service layer was conducted against the seven P0 security questions:

| # | Question | Pre-Audit Vulnerability | Post-Hardening Enforcement | Status |
|---|---|---|---|---|
| **1** | Can an ordinary client submit arbitrary `rubric_scores`? | Clients could supply continuous floating-point scores (e.g., `0.999`) or malformed dictionaries via `rubric_scores`. | `validate_client_rubric_scores()` rejects non-approved continuous values. Each score must match one of five approved discrete anchors: `0.00`, `0.25`, `0.50`, `0.75`, `1.00`. Out-of-spec scores raise HTTP 400. In addition, when evaluation synthesis is invoked, scores are validated against `RubricCriteria`. | **RESOLVED** |
| **2** | Can a client impersonate `HUMAN` or `ADJUDICATED` evaluators? | The `TaskExecuteRequest` schema permitted arbitrary strings or `HUMAN`/`ADJUDICATED` in `evaluator_type`. | `POST /api/tasks/execute` unconditionally enforces `evaluator_type == "AUTOMATED"`. Any client payload attempting `HUMAN` or `ADJUDICATED` is immediately rejected with HTTP 400. Direct persistence calls enforce evaluator partition isolation. | **RESOLVED** |
| **3** | Can a client select `GROUP_A`, `GROUP_B`, or `GROUP_C` arbitrarily? | Clients could pass arbitrary condition identifiers (e.g., `"GROUP_X"`, `"UNKNOWN"`). | Strict condition whitelist enforcement against `{"GROUP_A", "GROUP_B", "GROUP_C"}`. Any unsupported condition identifier triggers immediate HTTP 400 rejection before execution begins. | **RESOLVED** |
| **4** | Can a client assign a calibration or held-out task to a condition? | Untrusted clients creating ad-hoc tasks via `POST /api/tasks/execute` could specify `protocol_split="CALIBRATION"` or `"HELD_OUT"`. | Ad-hoc tasks created through the execution endpoint are strictly assigned `protocol_split="CUSTOM"`. Only pre-seeded benchmark tasks in the `tasks` catalog retain `"CALIBRATION"` status. Ad-hoc runs can never contaminate empirical memory (Gate 2 permanently blocks them). | **RESOLVED** |
| **5** | Can a client supply an arbitrary `batch_id`? | Clients could supply non-existent UUIDs or attach runs to closed/finalized batches. | Batch validation verifies existence (HTTP 404 if missing) and batch status. If `batch.status != "OPEN"` (e.g., `FINALIZING` or `FINALIZED`), execution is rejected with HTTP 409 Conflict. | **RESOLVED** |
| **6** | Can a client create records associated with another experiment? | Arbitrary batch/condition linking was unconstrained at the route entry point. | Runs are strictly scoped to the verified `batch_id` and verified `condition_id`. Runs cannot cross-link conditions or attach to batches owned by closed experiments. | **RESOLVED** |
| **7** | Does the endpoint have appropriate authorization and ownership checks? | No user authentication headers or RBAC are currently present on the FastAPI router. | Acknowledged as an architectural boundary in the current development phase (local inference / single-researcher execution). Hardened database-level and route-level constraints prevent data corruption even in the absence of auth headers. | **ACKNOWLEDGED & MITIGATED** |

---

## 3. Evaluator Provenance and Client Validation Mechanisms

### 3.1 Evaluator Type Partition Isolation
In accordance with Document 14 (§4) and Document 15 (§2), three distinct evaluator types exist:
1. `AUTOMATED`: Machine-executable deterministic constraints and automated rubric evaluation.
2. `HUMAN`: Single expert human evaluation.
3. `ADJUDICATED`: Consensus evaluation resolved by senior experts.

**Enforcement:**
- The public execution API only executes and records `evaluator_type = "AUTOMATED"`.
- `HUMAN` and `ADJUDICATED` entries are reserved for dedicated expert verification tools and manual adjudication workflows.
- `HistoricalPerformanceRecord` generation (historical worker) rejects non-`AUTOMATED` records via **Gate 3**, preventing subjective human variance from distorting empirical selection weights.

### 3.2 Discrete Anchor Score Validation
To prevent artificial score smoothing or continuous drift:
- Allowed rubric anchor scores are strictly: `0.00`, `0.25`, `0.50`, `0.75`, `1.00`.
- Any submission of continuous numbers outside this set (e.g., `0.85` or `0.92`) is rejected at route entry with HTTP 400.

### 3.3 Protocol Split Partitioning
- Benchmark tasks belong strictly to `CALIBRATION` (40 tasks) or `HELD_OUT` (20 tasks).
- Any runtime ad-hoc execution (dynamic prompt passed to API) defaults to `protocol_split="CUSTOM"`.
- Historical update worker Gate 2 requires `task.protocol_split == "CALIBRATION"`. As a result, ad-hoc runs and held-out runs are completely barred from updating historical memory.

---

## 4. Experiment-Condition and Batch Lifecycle Policies

### 4.1 Batch Lifecycle State Machine
Batches progress strictly through three mutually exclusive states:
$$\text{OPEN} \longrightarrow \text{FINALIZING} \longrightarrow \text{FINALIZED}$$

1. **OPEN**: Runs may be executed and attached.
2. **FINALIZING**: No new runs permitted. Active runs must either complete or be marked abandoned.
3. **FINALIZED**: Permanent read-only state. Aggregates are computed and frozen. Zero modifications or run additions permitted (raises `BatchClosedError` / HTTP 409).

### 4.2 Condition Invariants
- `GROUP_A` (Static Monolithic / Baseline): Standard agent pipeline without dynamic teaming.
- `GROUP_B` (Dynamic Selection / Zero Historical Priors): Adaptive routing without historical memory.
- `GROUP_C` (Full Adaptive Collaboration / History-Informed): Dynamically routes using `HistoricalPerformanceRecord` and updates memory on completion of calibration tasks.

---

## 5. Transaction Boundaries and Savepoint Isolation Guarantees

The evaluation pipeline guarantees transactional safety and data integrity across all failure modes:

```
[ POST /api/tasks/execute ]
         │
         ├── 1. Validation & Input Sanitization
         ├── 2. ExperimentalRun Created & Committed (Transaction A)
         │       └── Run persists with status="RUNNING"
         │
         ├── 3. Pipeline Invocation (LangGraph / Ollama / Python)
         │       ├── If Crash: Run status -> "FAILED", committed immediately
         │       └── If Success: Run status -> "COMPLETED", latency recorded
         │
         ├── 4. Evaluation Synthesis (Constraints + Rubric)
         │       └── Generates EvaluationResult object
         │
         ├── 5. Evaluation Persistence (Transaction B)
         │       ├── Acquires advisory/row lock on run
         │       ├── Allocates monotonic evaluation_sequence
         │       └── Commits EvaluationResult
         │
         ├── 6. Aggregation Service (Independent Transaction C)
         │       ├── Recomputes 5-state accounting
         │       └── Upserts TaskEvaluationAggregate
         │
         └── 7. Historical Update Worker (Savepoint Transaction D)
                 ├── Uses session.begin_nested() savepoint
                 ├── Evaluates 7 Mandatory Eligibility Gates
                 └── Commits historical record or rolls back cleanly
```

### 5.1 Savepoint Isolation for Historical Worker
The historical update worker executes inside an explicit SQLAlchemy savepoint (`db.begin_nested()`). If any failure occurs during historical calculation or database insertion, the savepoint rolls back without affecting the committed `ExperimentalRun`, `EvaluationResult`, or `TaskEvaluationAggregate` records.

---

## 6. Failure Recovery Behavior Across Five Boundaries

Targeted integration tests validated the recovery behavior across each system boundary:

| Boundary | Injected Failure | Verified System Recovery Behavior | Test Status |
|---|---|---|---|
| **Boundary 1: Pipeline Invocation** | Unhandled exception/crash during LangGraph agent execution. | `ExperimentalRun` remains committed with `status="FAILED"`. `EvaluationResult` records `task_success=False`, `task_success_reason="PIPELINE_ERROR"`, and error diagnostic details. System returns HTTP 500 without orphan records. | **PASSED** |
| **Boundary 2: Evaluation Synthesis** | Synthesizer receives incomplete or null rubric dimensions. | `EvaluationResult` records `status="INSUFFICIENT_EVIDENCE"` and `task_success=None` (indeterminate). Indeterminate results are preserved without converting to false task failures. | **PASSED** |
| **Boundary 3: Evaluation Persistence** | Database session rollback or persistence error during evaluation commit. | Clean transactional rollback. `ExperimentalRun` remains safely committed in its prior state; no partial or corrupted `EvaluationResult` rows exist. | **PASSED** |
| **Boundary 4: Aggregation Failure** | Aggregator encounters arithmetic or database error during aggregate upsert. | `ExperimentalRun` and `EvaluationResult` remain fully committed and accessible. Aggregation retry idempotently recalculates metrics upon next invocation. | **PASSED** |
| **Boundary 5: Historical Worker** | Database error or exception inside `process_run_for_historical_store()`. | Worker catches exception, rolls back to internal savepoint, logs diagnostic error, and returns `HistoricalUpdateResult(status=ERROR)`. Prior run and evaluation records remain 100% intact. | **PASSED** |

---

## 7. Aggregation and Historical-Memory Consistency Guarantees

### 7.1 Monotonic Sequence Allocation
Concurrent or sequential evaluations on the same run allocate strictly increasing sequence numbers:
$$\text{seq}_{k+1} = \text{seq}_k + 1$$
Partitioned by `(run_id, evaluator_type)`. Verified under concurrent write simulation.

### 7.2 Aggregation Retry Idempotence
Re-running `aggregate_task_condition()` $N$ times produces identical aggregates. It strictly applies the 5-state accounting identity:
$$N_{assigned} = N_{completed} + N_{failed} + N_{timed\_out} + N_{abandoned} + N_{unobserved}$$
Zero double-counting of token consumption, wall-clock latency, or rubric quality scores.

### 7.3 Gate 7 Duplicate Update Prevention
The historical update worker strictly enforces **Gate 7**:
- First processing attempt: `status = ACCEPTED` (updates historical record, increments sample count).
- Re-processing the same run: `status = ALREADY_PROCESSED`, `failed_gate = GATE_7_DUPLICATE_PREVENTION`.
- The sample count and empirical statistics in `HistoricalPerformanceRecord` remain unchanged.

---

## 8. Rubric Weight Harmonization Across Non-Frozen Artifacts

During this audit, non-frozen documentation and script generators were aligned with the frozen, authoritative weights defined in **Document 14** ($w_1=0.35, w_2=0.25, w_3=0.20, w_4=0.20$):

$$Q = 0.35 \times C_{corr} + 0.25 \times C_{comp} + 0.20 \times C_{coher} + 0.20 \times C_{relev}$$

Updated files:
- `docs/27_PHASE_5_BENCHMARK_QUALITY_AUDIT.md`: Corrected formula display.
- `docs/28_PHASE_5_HUMAN_EXPERT_REVIEW_PACKET.md`: Corrected formula and all 11 task weight annotations.
- `scripts/build_audit_report.py`: Aligned weight generator constants.
- `scripts/build_human_review_packet.py`: Aligned weight generator constants.

*Note: Frozen specification Documents 12–18 remained completely untouched.*

---

## 9. Architectural Limitations and Phase 6 Recommendations

1. **Authentication and Authorization**: The current REST API does not validate JWT or API keys. In a multi-user environment, RBAC middleware should be introduced. For the local execution harness, route validation and split partitioning provide adequate protection.
2. **Worker Concurrency**: In high-throughput settings, Postgres row-level locking (`SELECT ... FOR UPDATE`) on `HistoricalPerformanceRecord` prevents race conditions during aggregate weight updates.

---

## 10. Test Execution and Verification Summary

All verification tests were executed against the isolated `aether_test_db` on PostgreSQL port 5433:

| Test Suite | Total Tests | Passed | Failed | Execution Time |
|---|---|---|---|---|
| `backend/tests/test_integration_safety_and_consistency.py` | 14 | 14 | 0 | 0.31s |
| `backend/tests/test_evaluation_integration.py` | 10 | 10 | 0 | 0.22s |
| `backend/tests/test_telemetry_consistency.py` | 12 | 12 | 0 | 0.18s |
| `backend/tests/test_baseline_pipeline.py` | 11 | 11 | 0 | 0.15s |
| **Complete Backend Test Suite (All 12 Modules)** | **167** | **167** | **0** | **1.88s** |

All safety, trust-boundary, and transactional consistency criteria for Milestone 1.1 are fully satisfied.

