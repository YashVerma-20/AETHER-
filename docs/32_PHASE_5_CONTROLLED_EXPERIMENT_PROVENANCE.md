# Document 32: Phase 5 Controlled Experiment Provenance and Execution Governance

## 1. Executive Summary

This document establishes the formal execution governance and experiment provenance architecture for AETHER (Milestone 1.2). Prior to this milestone, ad-hoc execution requests could inject client-supplied rubric scores, request experimental conditions, and risk cross-contaminating empirical memory.

The governance framework implemented in `backend/routes/tasks.py` and validated across 175 test cases establishes an impermeable cryptographic and relational barrier separating **Custom Execution** (untrusted client requests, previews, and ad-hoc runs) from **Controlled Benchmark Execution** (authentic, reproducible experimental runs across Groups A, B, and C).

---

## 2. Trusted vs. Untrusted Execution Pathways

The execution engine exposes two strictly partitioned operational pathways:

```
                          [ POST /api/tasks/execute ]
                                       │
                    Is task_key in DB & protocol_split 
                        in ('CALIBRATION', 'HELD_OUT')?
                                   /       \
                                 YES        NO
                                 /           \
               [ Pathway A: CONTROLLED ]    [ Pathway B: CUSTOM ]
               ─────────────────────────    ─────────────────────
               • Registered Benchmark Task  • Ad-Hoc / Custom Task
               • Trusted Metadata from DB   • protocol_split = CUSTOM
               • Batch ID Mandatory         • condition_id = CUSTOM
               • Evaluator = REVIEWER_AGENT • Evaluator = UNTRUSTED_PREVIEW
               • Cell Aggregation Enabled   • Cell Aggregation Blocked
               • Group C Calibration Only   • Historical Store Blocked
```

### 2.1 Pathway A: Controlled Benchmark Execution
A run executes under Pathway A **only if** the referenced task is a pre-registered benchmark task in the `tasks` catalog with `protocol_split in ('CALIBRATION', 'HELD_OUT')`.
- **Identity Lock**: Task UUID, title, prompt, domain category, complexity level, deterministic constraints, and protocol split originate exclusively from the authoritative database record.
- **Client Mutability Rejection**: Any attempt by client payloads to override `protocol_split`, `category`, or `complexity_level` is rejected with HTTP 400.
- **Batch Enforcement**: Execution requires an open `batch_id`. The condition (`GROUP_A`, `GROUP_B`, or `GROUP_C`) is governed by the batch's verified experiment configuration.
- **Rubric Provenance**: Client-supplied `rubric_scores` are strictly forbidden (raises HTTP 400). Qualitative rubric evaluations must originate server-side from the designated trusted evaluator (`Reviewer` agent).
- **Repetition Governance**: Enforces the $R=3$ technical repetition limit per cell. Once 3 completed runs exist for a task-condition cell, further runs are rejected with HTTP 409 Conflict.

### 2.2 Pathway B: Custom Execution (Ad-Hoc / Preview)
All executions targeting unregistered tasks, ad-hoc prompts, or tasks marked `protocol_split='CUSTOM'` execute under Pathway B.
- **Condition Quarantine**: Custom tasks are strictly assigned `condition_id = "CUSTOM"`. Any attempt to request or impersonate `GROUP_A`, `GROUP_B`, or `GROUP_C` is immediately rejected with HTTP 400.
- **Protocol Split Isolation**: Ad-hoc tasks cannot self-declare `CALIBRATION` or `HELD_OUT` splits (HTTP 400).
- **Batch Attachment Barrier**: Custom tasks cannot attach to experiment batches configured for controlled experimental groups (HTTP 400).
- **Rubric Score Quarantine**: If client-supplied rubric scores are provided for preview purposes, they are recorded with `evaluator_id = "UNTRUSTED_CLIENT_PREVIEW"` and `rubric_version = "preview"`. They are permanently barred from contributing to experimental evidence.
- **Complete Downstream Exclusion**: Custom runs never trigger task-condition cell aggregation (`aggregate_task_condition` is skipped) and never update historical performance memory (`process_run_for_historical_store` is skipped).

---

## 3. Automated Rubric Provenance and Quarantine Policies

### 3.1 Evaluator Identity Governance
Document 14 (§4) and Document 15 (§2) designate authoritative evaluators. In Milestone 1.2:
- Public clients can only execute under `evaluator_type = "AUTOMATED"`. Any attempt to pass `"HUMAN"` or `"ADJUDICATED"` raises HTTP 400.
- For controlled benchmark runs, `evaluator_id` is derived from the server-side pipeline:
  - `"REVIEWER_AGENT"`: When the Reviewer agent generates an operational rubric assessment.
  - `"AUTOMATED_EVALUATOR"`: Reserved for deterministic constraint engines and verified LLM judges.
- If a client supplies `rubric_scores` for a controlled benchmark task, the API fails closed (HTTP 400), preventing any external client from forging automated evaluation evidence.

### 3.2 Indeterminate Preservation
If the server-side Reviewer agent produces incomplete scores or fails to complete all four dimensions ($C_{corr}, C_{comp}, C_{coher}, C_{relev}$):
- `rubric_quality_score` remains `None`.
- `synthesize_task_success()` preserves `task_success = None` with reason `"INDETERMINATE_MISSING_QUALITY_EVALUATION"`.
- Indeterminate outcomes are never converted into false task failures.

---

## 4. Experiment Assignment, Batch, and Condition Integrity

### 4.1 Batch Experiment Configuration
An `ExperimentBatch` acts as the trusted provenance anchor for controlled benchmark runs:
1. **Lifecycle State Machine**: Batches must be `OPEN`. Attempting attachment to `FINALIZING` or `FINALIZED` batches raises HTTP 409 Conflict.
2. **Configuration Metadata**: The batch must possess structured `audit_metadata` declaring:
   - `"condition_id"` (or `"assigned_condition"`): Strictly one of `GROUP_A`, `GROUP_B`, or `GROUP_C`.
   - Optional scopes: `"domain"`, `"protocol_split"`, `"task_keys"`.
3. **Consistency Verification**: If a client specifies `condition_id` that conflicts with the batch's configured condition, the request is rejected with HTTP 400 (`"Condition mismatch"`).

### 4.2 Batch Membership Scoping
When an experiment batch restricts its task set via `audit_metadata`:
- `task_keys`: Tasks outside the whitelist are rejected with HTTP 400.
- `domain`: Tasks outside the batch domain category are rejected with HTTP 400.
- `protocol_split`: Tasks outside the batch split are rejected with HTTP 400.

---

## 5. Historical Memory Governance (Seven Mandatory Gates)

Group C empirical experience updates (`HistoricalPerformanceRecord`) are governed by seven relational and statistical gates inside an explicit transaction savepoint:

| Gate | Criterion | Enforcement Mechanism |
|---|---|---|
| **Gate 1** | Experimental Condition | Strictly requires `run.condition_id == "GROUP_C"`. Group A, Group B, and Custom runs are rejected. |
| **Gate 2** | Protocol Split | Strictly requires `task.protocol_split == "CALIBRATION"`. Held-out data and custom tasks are permanently barred. |
| **Gate 3** | Evaluator Type | Strictly requires `evaluator_type == "AUTOMATED"`. Human and adjudicated variance cannot shift selection priors. |
| **Gate 4** | Execution Status | Strictly requires `run.status == "COMPLETED"`, `eval.status == "SUCCESS"`, and `task_success is not None`. |
| **Gate 5** | Complete Telemetry | Requires positive calendar duration ($M_5 > 0$), complete agent token consumption ($C_{token} \ge 0$), and valid rubric quality ($0.0 \le Q \le 1.0$). |
| **Gate 6** | Source References | Requires valid foreign keys and authoritative `TeamSelectionDecision` topology signature. |
| **Gate 7** | Duplicate Prevention | Checks `record.source_run_ids`. Re-processing returns `ALREADY_PROCESSED` without double-counting. |

---

## 6. Verification Outcomes: Seven Attack and Misuse Cases

The seven attack and misuse cases were empirically verified against `aether_test_db` in `backend/tests/test_controlled_experiment_provenance.py`:

| Attack / Misuse Case | Tested Action | HTTP Status | Database Verification Outcome | Test Status |
|---|---|---|---|---|
| **1. Custom task requests Group C** | Unregistered task requests `condition_id="GROUP_C"`. | **400 Bad Request** | Zero runs created; zero records in `historical_performance_records`. | **PASSED** |
| **2. Calibration task with client rubric** | Registered calibration task submitted with client `rubric_scores`. | **400 Bad Request** | Zero runs created; zero evaluation results; zero historical updates. | **PASSED** |
| **3. Condition inconsistent with batch** | Batch configured for Group A; client requests Group B. | **400 Bad Request** | Zero runs attached to batch; zero runs executed. | **PASSED** |
| **4. Protocol split mutation** | Task registered as `HELD_OUT`; client requests `CALIBRATION`. | **400 Bad Request** | Task in DB retains `HELD_OUT`; zero calibration runs created. | **PASSED** |
| **5. Unrelated batch attachment** | Task category or key not in restricted batch `audit_metadata`. | **400 Bad Request** | Zero runs attached to batch. | **PASSED** |
| **6. Validly formatted untrusted score** | Client passes valid discrete anchors for benchmark task. | **400 Bad Request** | Failed closed; untrusted client scores rejected. | **PASSED** |
| **7. Unauthorized historical updates** | Group A, Group B, Held-Out, and Custom runs executed. | **200 OK** | All historical update summaries are `None`; zero rows in `historical_performance_records`. | **PASSED** |

---

## 7. Known Architectural Limitations & Remaining Prerequisites

1. **Authentication Tokens**: The FastAPI server currently operates without JWT / Bearer authentication headers. While database-level constraints and route validation provide robust execution-pathway separation, RBAC tokens should be considered if deployed in a multi-tenant network environment.
2. **Remaining Prerequisites Before Live Empirical Execution**:
   - Seeding the verified 60-task benchmark catalog into the production database `aether_db`.
   - Generating and cryptographically freezing `metadata/scheduled_manifest_v1.0.json` with SHA-256 digests.
   - Performing database migrations on `aether_db`.
   - Formal owner authorization to begin Phase 6 (Execution Harness & Manifest Scheduling).

---

## 8. Summary of Test Verification

- **Targeted Provenance Suite**: `backend/tests/test_controlled_experiment_provenance.py` (8/8 passed in 0.30s).
- **Integration Test Suite**: `backend/tests/test_evaluation_integration.py` (10/10 passed in 0.56s).
- **Safety & Consistency Suite**: `backend/tests/test_integration_safety_and_consistency.py` (14/14 passed in 0.33s).
- **Baseline Pipeline Suite**: `backend/tests/test_baseline_pipeline.py` (11/11 passed in 0.41s).
- **Complete Backend Test Suite (All 13 Modules)**: **175 passed in 2.12s**.
- **Staged Git Changes**: 0 files (`git diff --cached` clean).
- **Frozen Documents 12–18**: 100% untouched.
- **Production Database `aether_db`**: 100% untouched.

