# Phase 5 – Evaluation Engine Architecture

## Revision History
| Date | Author | Summary |
|---|---|---|
| 2026‑11‑01 | Antigravity (AGY) | Initial architecture document (commit 1b7c1ae). |
| 2026‑11‑01 | Antigravity (AGY) | R1: Experimental‑condition isolation, rubric scoring pathways, failed‑run aggregation, versioned evaluation results, historical store separation, API permission clarification, database audit classification, interface corrections. |
| 2026‑11‑01 | Antigravity (AGY) | R2: Weighted composite rubric formula; Pareto eligibility vs dominance separation; append‑only immutable evaluation records; FINAL_DATASET removed from evaluation API; historical store provenance tightened; metric responsibility separation (M‑01/M‑02/M‑03/M‑04); consistency audit. |
| 2026‑11‑01 | Antigravity (AGY) | R3: PostgreSQL-safe concurrency via parent `ExperimentalRun` row locking; explicit M-03 indeterminate task success behavior when quality is unavailable (no silent pass/fail); strict independent latest-valid-result selection partitioned by `(run_id, evaluator_type)` with zero cross-type substitution. |
| 2026‑11‑01 | Antigravity (AGY) | R4: Complete M-03 missing-input behavior handling null C_rules with explicit `INDETERMINATE_MISSING_CONSTRAINT_EVALUATION` and pipeline termination precedence; added Evaluation Coverage alongside TSR over evaluable runs, defining exact run counts to ensure indeterminate evaluations remain transparent. |
| 2026‑11‑01 | Antigravity (AGY) | R5 (Final Denominator Clarification): Anchored evaluation coverage to frozen protocol denominator N_scheduled_runs (R=3); established strict accounting identity N_scheduled_runs = N_successful + N_failed + N_indeterminate + N_unobserved; specified detection and reporting of unobserved runs without silent omission or conflation with failures. |
| 2026‑11‑01 | Antigravity (AGY) | R6 (Scheduled Replicate Identity & Lifecycle Clarification): Defined stable repetition identity (task_id, condition_id, replicate_index) with R=3 associated with experimental_runs.run_number; specified duplicate prevention via unique constraint and schedule-manifest design for detecting absent replicates; corrected outcome classification into 5 lifecycle states (UNOBSERVED, IN_PROGRESS, INDETERMINATE, SUCCESS, FAILED); defined IN_PROGRESS treatment before and after batch finalization boundary with transition to ABANDONED_EXECUTION_UNRESOLVED_AT_FINALIZATION; preserved all R5 metrics. |
| 2026‑11‑01 | Antigravity (AGY) | R7 (Final Lifecycle Accounting Correction): Corrected abandoned-run classification by separating N_abandoned from N_unobserved; established 5 mutually exclusive final accounting categories (SUCCESS, FAILED, INDETERMINATE, UNOBSERVED, ABANDONED) and identity N_scheduled_runs = N_successful + N_failed + N_indeterminate + N_unobserved + N_abandoned; defined batch-finalization boundary event, active execution check, and cancellation recording without arbitrary timeouts; updated Aggregator, DTO, and test specifications. |
| 2026‑11‑01 | Antigravity (AGY) | R8 (Final Consistency Correction): Made batch finalization concurrency-safe using PostgreSQL row locking (FOR UPDATE) and conditional atomic updates with explicit expected prior states to prevent completed runs from being overwritten by ABANDONED; defined late-completion handling and audit preservation; corrected TaskConditionSummary DTO default to batch_finalized: bool = False with explicit authoritative state binding. |
| 2026‑11‑01 | Antigravity (AGY) | R9 (Batch-Level Concurrency & Reconciliation Correction): Defined batch-level serialization protocol preventing execution creation from racing with finalization; established authoritative batch lifecycle states (OPEN, FINALIZING, FINALIZED); specified batch lock acquisition (FOR UPDATE / CAS), dispatch freezing, schedule manifest reconciliation post-freeze, atomic accounting validation, and transaction rollback/retry semantics; documented future experiment_batches schema support. |
| 2026‑11‑01 | Antigravity (AGY) | R10 (Final Rollback Semantics Clarification): Clarified failed batch finalization default contract: atomic transaction rollback leaves the batch OPEN (never FINALIZED); removed contradictory FAILED_FINALIZATION state from rolled-back transaction; specified separate independently committed audit logging for failed attempts; confirmed FINALIZED requires complete commit of reconciliation, accounting, and audit data. |
| 2026‑11‑01 | Antigravity (AGY) | Acceptance & Documentation Reconciliation: Resolved whole-document audit findings; added experiment_batches and batch_id to Section 10 database audit table; corrected Section 12 sequential numbering; verified authoritative batch lifecycle and atomic rollback contract; confirmed zero blockers for Task 5.1 acceptance. |

---

## 1. Executive Summary

The Evaluation Engine translates the frozen Phase 5 research specifications into a modular, testable service that operates on top of the existing Phase 3 database foundation and Phase 4 multi‑agent workflow. It isolates deterministic constraint checks from subjective rubric scoring, preserves every attempted run (including failures), aggregates technical repetitions where possible, and exposes a minimal public API for evaluating experimental runs and retrieving task‑level summaries. No new application code, migrations, or external services are introduced by this document.

---

## 2. Existing Architecture Audit
| Component | File(s) | Key Entities / Tables | Observations |
|---|---|---|---|
| **SQLAlchemy models** | `backend/models.py` | `Task`, `ExperimentalCondition`, `ExperimentalRun`, `AgentExecutionRecord`, `PerformanceMeasurement`, `TeamSelectionDecision`, `DecisionExplanation`, `HistoricalPerformanceRecord` | Provides full telemetry and a one‑to‑one `PerformanceMeasurement` per run. Columns already exist for deterministic telemetry (`wall_clock_ms`, `total_*_tokens`), constraint validation (`constraint_success`, `constraint_details`), and rubric scores (`rubric_quality_score`, `rubric_correctness`, `rubric_completeness`, `rubric_coherence`). No `rubric_relevance` column exists yet. |
| **Pydantic schemas** | `backend/schemas.py` | `TaskExecutionResponse` | Includes basic telemetry but no evaluation‑result fields. |
| **API routes** | `backend/routes/tasks.py` | – | Implements task execution (`POST /api/tasks/run`). No evaluation endpoints exist. |
| **Agent pipeline** | `backend/agents/pipeline.py` | – | Persists `AgentExecutionRecord` and `PerformanceMeasurement`. Deterministic constraint evaluation is currently performed inline and writes the result into `PerformanceMeasurement.constraint_success`. |
| **Database migrations** | `alembic/versions/...` | – | No schema for `rubric_relevance` or evaluation aggregates; these are planned but not yet materialised. |
| **Tests** | `tests/` | – | Existing tests cover task execution and basic telemetry persistence but not evaluation logic. |
| **HistoricalPerformanceRecord** | `backend/models.py` | `historical_performance_records` | Stores Group C experience aggregates. Has a composite unique index on `(task_category, complexity_level, topology_signature, protocol_origin)`. Fields include `mean_wall_clock_ms`, `mean_quality_score`, `mean_tokens`, `success_rate`, `source_run_ids` (JSONB), `protocol_origin`. |

*No existing code provides a separate evaluation service; the new design will add a thin layer that reads persisted data and writes supplemental evaluation records.*

---

## 3. Proposed Component Architecture

```mermaid
flowchart TD
    API["Evaluation API"] --> Orchestrator
    Orchestrator --> DB["DB Session"]
    DB --> Run["ExperimentalRun + AgentExecutionRecords"]
    Run --> TelemetryCalc["Telemetry & Metrics Calculator (M‑01, M‑05…M‑10)"]
    Run --> ConstraintEval["Deterministic Constraint Evaluator (M‑02)"]
    Run --> RubricEval["Rubric Quality Evaluator (M‑04)"]
    TelemetryCalc --> EvalResult["evaluation_results (append‑only)"]
    ConstraintEval --> EvalResult
    RubricEval --> EvalResult
    EvalResult --> TaskSuccess["Task Success Synthesizer (M‑03)"]
    EvalResult --> Aggregator["Task‑Level Aggregator"]
    Aggregator --> AggTable["task_evaluation_aggregates"]
    Aggregator -.->|"controlled, Group C calibration only"| HistStore["HistoricalPerformanceRecord"]
```

### 3.1 Evaluation Orchestrator

* **Responsibility** – Accept a request to evaluate an `ExperimentalRun` in any terminal state (`COMPLETED`, `FAILED`, `TIMED_OUT`) by run‑id, retrieve persisted execution data, invoke sub‑components in sequence, persist append‑only evaluation result records (see §4), and optionally trigger the task‑level aggregator.
* **Inputs** – `run_id: UUID`, `evaluator_type: EvaluatorType` (see §3.3).
* **Outputs** – `EvaluationResultResponse` DTO (see §6).
* **Dependencies** – Telemetry & Metrics Calculator, Deterministic Constraint Evaluator, Rubric Quality Evaluator, Task Success Synthesizer, Task‑Level Aggregator, DB session.
* **Error conditions** – Run not found (404), run not in a terminal state (400), evaluator provenance invalid (422), database error (500).

### 3.2 Deterministic Constraint Evaluator (M‑02 only)

* **Responsibility** – Apply programmatic constraint rules (AST, regex, keyword, length, JSON schema) from `Task.deterministic_constraints` to the run's `final_output`. Compute the constraint compliance score M‑02 (`C_rules`). This module evaluates **only M‑02**; it does not compute pipeline completion (M‑01), output quality (M‑04), or overall task success (M‑03).
* **Inputs** – `ExperimentalRun` (including `final_output`), `Task.deterministic_constraints` (JSONB).
* **Outputs** – `(constraint_success: bool | None, constraint_score: float, constraint_details: dict)`.
  * `constraint_success` = `True` if all rules pass, `False` if any rule fails, `None` if the run produced no output (FAILED/TIMED_OUT).
  * `constraint_score` = proportion of rules passed (M‑02 formula).
  * `constraint_details` = per‑rule pass/fail dict with rule codes and messages.
* **Dependencies** – Constraint rule definitions in `Task.deterministic_constraints`.
* **Error conditions** – Malformed constraint JSON, unsupported rule type.

### 3.3 Rubric‑Based Quality Evaluator (M‑04)

This module scores subjective output quality across four dimensions using the frozen rubric anchors `{0.00, 0.25, 0.50, 0.75, 1.00}` and the **approved weighted composite formula** (from `docs/13_PHASE_5_METRIC_DICTIONARY.md`, M‑04):

```
Q_out = 0.35 × correctness + 0.25 × completeness + 0.20 × coherence + 0.20 × relevance
```

**If any of the four required dimensions is missing (`null`), the composite `Q_out` is `null`.** No renormalisation of remaining weights occurs. Individual dimension scores that are available are preserved and stored even when the composite cannot be computed.

Three evaluator types are accepted:

```python
from enum import Enum

class EvaluatorType(Enum):
    AUTOMATED = "AUTOMATED"
    HUMAN = "HUMAN"
    ADJUDICATED = "ADJUDICATED"
```

**Pathway A – Automated LLM‑as‑judge (`AUTOMATED`)**
* Provenance: local Ollama model; exact model and prompt version are **unresolved decisions** (see §12). The frozen rubric specifies `qwen2.5:7b-instruct-q4_K_M`, Temp=0.0, Seed=42, Context=4096 as the candidate configuration.
* Scoring anchors: each dimension must be one of `{0.00, 0.25, 0.50, 0.75, 1.00}`.
* Missing scores → stored as `null`; evaluation status set to `INCOMPLETE`.
* Failure (model crash, unparseable JSON) → evaluation status set to `FAILED`, error recorded, result still persisted for auditability.
* Automated scores are never treated as ground truth.

**Pathway B – Independent Human Evaluation (`HUMAN`)**
* Provenance: human auditor identifier (`evaluator_id`) recorded.
* Scores must be provided explicitly by the auditor.
* Stored with `evaluator_type=HUMAN`.

**Pathway C – Adjudicated Human Consensus (`ADJUDICATED`)**
* Two independent auditors provide scores; a third adjudicator resolves disagreements per the frozen consensus procedure.
* Stored with `evaluator_type=ADJUDICATED`.
* No historical‑memory write is permitted for any human‑derived source.

**Removed: `FINAL_DATASET`** – See §4.1.

### 3.4 Telemetry and Metrics Calculator (M‑01, M‑05 … M‑10)

* **Responsibility** – Derive operational and computational metrics from persisted execution telemetry. This module computes:
  * **M‑01: Pipeline completion** (`R_pipeline`) – binary, from `ExperimentalRun.status`.
  * **M‑05: Wall‑clock latency** (`T_wall`) – from `started_at`, `completed_at` timestamps.
  * **M‑06: Token consumption** (`C_token`) – aggregated from `AgentExecutionRecord` token counts.
  * **M‑08a: Unique‑agent utilisation** (`U_agents`) – distinct agent roles / 4.0.
  * **M‑08b: Total invocation count** (`K_total`) – count of `AgentExecutionRecord` rows.
  * **M‑09a: Reviewer defect detection flag** (`D_detected`) – from reviewer output JSON (diagnostic telemetry only).
  * **M‑10a: Decision record completeness** (`X_complete`) – schema validation of `TeamSelectionDecision` (Groups B/C only).
* **Missing telemetry** – any field that cannot be computed is stored as `null`.
* This module does **not** compute M‑02 (constraint compliance), M‑04 (output quality), or M‑03 (overall task success).

### 3.5 Task Success Synthesizer (M‑03)

* **Responsibility** – Compute the **Overall Operational Task Success** metric M‑03, which is a derived operational gate combining outputs from three strictly separated evaluation modules:

```
S_task = R_pipeline × I(C_rules ≥ τ_rules) × I(Q_out ≥ τ_qual)
```

where:
  * `R_pipeline` (M‑01) – Pipeline completion status from the Telemetry & Metrics Calculator. This is a strictly **binary** indicator: $R_{\text{pipeline}} = \mathbb{I}(\text{status} == \text{"COMPLETED"}) \in \{0, 1\}$. If the run aborted, crashed, or hit a timeout (`FAILED`, `TIMED_OUT`), $R_{\text{pipeline}} = 0$; otherwise $1$.
  * `C_rules` (M‑02) – Deterministic constraint compliance score from the Deterministic Constraint Evaluator ($C_{\text{rules}} \in [0.0, 1.0]$ or `null` if unparseable/omitted).
  * `Q_out` (M‑04) – Subjective composite output quality score from the Rubric Quality Evaluator ($Q_{\text{out}} \in [0.0, 1.0]$ or `null` if any required rubric dimension is unavailable).
  * `τ_rules = 0.85` (provisional threshold pending calibration validation).
  * `τ_qual = 0.70` (provisional threshold pending calibration validation; corresponds to Rubric Anchor 0.75 Competent).

* **Complete Treatment of Missing and Unavailable Inputs**:
  Evaluation data gaps must never be silently classified as success or failure:
  1. **Pipeline Termination Precedence:** Pipeline failure or timeout ($R_{\text{pipeline}} = 0$) takes absolute precedence. An execution that crashes or times out is a definitive operational failure ($S_{\text{task}} = 0$, reason `FAILED_PIPELINE_TERMINATION`), regardless of whether constraints or rubric scores were computable.
  2. **Missing Constraint Evaluation:** If the pipeline completed ($R_{\text{pipeline}} = 1$) but deterministic constraint checks are unavailable or unparseable ($C_{\text{rules}}$ is `null`), $S_{\text{task}}$ cannot be determined. Setting $S_{\text{task}} = 0$ would falsely penalize pipeline reliability, while setting $S_{\text{task}} = 1$ would bypass verification. Thus, $S_{\text{task}} = \text{null}$ with reason `INDETERMINATE_MISSING_CONSTRAINT_EVALUATION`.
  3. **Constraint Failure Precedence:** If constraints were evaluated and violated ($R_{\text{pipeline}} = 1 \land C_{\text{rules}} < \tau_{\text{rules}}$), the run fails deterministic criteria: $S_{\text{task}} = 0$ with reason `FAILED_DETERMINISTIC_CONSTRAINTS`, regardless of quality scoring availability.
  4. **Missing Quality Evaluation:** If the pipeline completed ($R_{\text{pipeline}} = 1$) and deterministic constraints passed ($C_{\text{rules}} \ge \tau_{\text{rules}}$), but $Q_{\text{out}}$ is `null` (e.g., unparseable judge output, missing rubric dimensions, or incomplete scoring), $S_{\text{task}}$ is set to `null` with reason `INDETERMINATE_MISSING_QUALITY_EVALUATION`.
  5. **Quality Failure:** If constraints passed ($C_{\text{rules}} \ge \tau_{\text{rules}}$) but output quality falls below threshold ($Q_{\text{out}} < \tau_{\text{qual}}$), $S_{\text{task}} = 0$ with reason `FAILED_OUTPUT_QUALITY`.
  6. **Verified Operational Success:** If all gates are definitively satisfied ($R_{\text{pipeline}} = 1 \land C_{\text{rules}} \ge \tau_{\text{rules}} \land Q_{\text{out}} \ge \tau_{\text{qual}}$), $S_{\text{task}} = 1$ with reason `PASSED`.

* **Complete Run-Level Outcome Matrix**:
  | Operational State | $R_{\text{pipeline}}$ | $C_{\text{rules}}$ | $Q_{\text{out}}$ | $S_{\text{task}}$ | `task_success_reason` | Classification |
  |---|---|---|---|---|---|---|
  | Pipeline Crash / Timeout | $0$ | Any / Null | Any / Null | $0$ | `FAILED_PIPELINE_TERMINATION` | Evaluable Failure |
  | Missing Constraints | $1$ | Null | Any / Null | Null | `INDETERMINATE_MISSING_CONSTRAINT_EVALUATION` | Indeterminate Evaluation |
  | Constraint Violation | $1$ | $< \tau_{\text{rules}}$ | Any / Null | $0$ | `FAILED_DETERMINISTIC_CONSTRAINTS` | Evaluable Failure |
  | Missing Quality Score | $1$ | $\ge \tau_{\text{rules}}$ | Null | Null | `INDETERMINATE_MISSING_QUALITY_EVALUATION` | Indeterminate Evaluation |
  | Quality Score Failure | $1$ | $\ge \tau_{\text{rules}}$ | $< \tau_{\text{qual}}$ | $0$ | `FAILED_OUTPUT_QUALITY` | Evaluable Failure |
  | Verified Task Success | $1$ | $\ge \tau_{\text{rules}}$ | $\ge \tau_{\text{qual}}$ | $1$ | `PASSED` | Evaluable Success |

* **Implementation Logic**:
  ```python
  def synthesize_task_success(
      r_pipeline: int,
      c_rules: Optional[float],
      q_out: Optional[float],
      tau_rules: float = 0.85,
      tau_qual: float = 0.70,
  ) -> Tuple[Optional[bool], str]:
      """Pure synthesizer aligning formula semantics with outcome matrix."""
      if r_pipeline == 0:
          return False, "FAILED_PIPELINE_TERMINATION"
      if c_rules is None:
          return None, "INDETERMINATE_MISSING_CONSTRAINT_EVALUATION"
      if c_rules < tau_rules:
          return False, "FAILED_DETERMINISTIC_CONSTRAINTS"
      if q_out is None:
          return None, "INDETERMINATE_MISSING_QUALITY_EVALUATION"
      if q_out < tau_qual:
          return False, "FAILED_OUTPUT_QUALITY"
      return True, "PASSED"
  ```

* **Operational Reliability, Scheduled Replicate Identity, and Evaluation Accounting**:
  To ensure scientific transparency, eliminate data-gap ambiguities, and prevent scheduled runs from being silently omitted or misclassified, evaluation accounting is governed by the frozen experimental design schedule and a formal state lifecycle:

  - **Stable Scheduled-Repetition Identity**:
    Every prescribed experimental unit is uniquely and immutably identified by the triple:
    $$\text{Replicate Identity} = (\text{task\_id}, \text{condition\_id}, \text{replicate\_index})$$
    where:
    * `task_id` $\in \text{Tasks}$ ($N = 60$ distinct research evaluation benchmark tasks).
    * `condition_id` $\in \{\text{"GROUP\_A"}, \text{"GROUP\_B"}, \text{"GROUP\_C"}\}$ (the three experimental treatment conditions).
    * `replicate_index` $\in \{1, \dots, R\}$ with $R = 3$ (the valid replicate index range is strictly integers $1, 2, 3$).
    * Total prescribed experimental universe: $60 \times 3 \times 3 = 540$ scheduled technical repetitions ($N_{\text{scheduled\_total}} = 540$).

  - **Relational Schema Mapping and Future Schema Support**:
    * **Current Phase 3 Association:** In `backend/models.py`, table `experimental_runs` models executed runs with columns `task_id` (foreign key to `tasks.id`), `condition_id` (foreign key to `experimental_conditions.id`), and `run_number` (`Integer, nullable=False`). The scheduled `replicate_index` corresponds directly to `experimental_runs.run_number`.
    * **Duplicate Execution Prevention:** Duplicate execution records for the same scheduled repetition are prevented at the relational layer by composite unique index:
      `Index("ix_runs_task_condition_runnum", "task_id", "condition_id", "run_number", unique=True)`
      Any concurrent or duplicate attempt to insert an execution record for an existing `(task_id, condition_id, run_number)` raises a PostgreSQL `IntegrityError` (unique constraint violation). At the application layer, the task execution orchestrator checks for an existing run record prior to dispatching pipeline workers.
    * **Future Schema Support (Batch Coordination & Schedule Manifest Persistence):** In Phase 3, rows in `experimental_runs` are created dynamically as executions initiate; unobserved or absent scheduled runs do not exist as pre-populated rows, and batches are tracked logically. To support auditable schedule tracking and batch-level serialization, future schema migrations (Task 5.2 or later) will formalize:
      1. A dedicated `experiment_batches` table containing `(id, name, status, created_at, finalization_started_at, finalized_at, finalized_by, audit_metadata)` with `status IN ('OPEN', 'FINALIZING', 'FINALIZED')`;
      2. A foreign key column `batch_id` on `experimental_runs` referencing `experiment_batches.id`; and
      3. A dedicated `scheduled_replicates` manifest table or materialized view joining `tasks CROSS JOIN experimental_conditions CROSS JOIN generate_series(1, 3)` to materialize the complete experimental schedule.

  - **Schedule Manifest Design**:
    The evaluation engine defines an explicit Schedule Manifest ($\mathcal{M}_{\text{scheduled}}$) representing the complete ground-truth universe of prescribed repetitions:
    $$\mathcal{M}_{\text{scheduled}} = \{ (t, c, r) \mid t \in \text{Tasks}, c \in \text{Conditions}, r \in \{1, 2, 3\} \}$$
    The aggregator performs an outer join (or set difference) between $\mathcal{M}_{\text{scheduled}}$ and the set of recorded `experimental_runs`. Any manifest tuple lacking a corresponding execution record after batch completion is identified unambiguously as an unobserved (absent) repetition ($N_{\text{unobserved}}$).

  - **Pre-Finalization vs. Post-Finalization Operational Lifecycle States**:
    Every experimental unit progresses through strictly defined lifecycle phases:
    * **Pre-Finalization Operational State:**
      - **`IN_PROGRESS`:** An execution record exists in `experimental_runs` with non-terminal status (`status IN ('PENDING', 'RUNNING')`). This is strictly an interim operational state during active execution, **not** a final accounting category.
    * **Five Mutually Exclusive Final Accounting Categories:**
      Upon reaching the batch finalization boundary, every scheduled repetition belongs to exactly one of the following five mutually exclusive categories:
      1. **`SUCCESS` ($N_{\text{successful}}$):** Definitive task success ($S_{\text{task}} = 1$, reason `PASSED`: pipeline completed, $C_{\text{rules}} \ge \tau_{\text{rules}}$, $Q_{\text{out}} \ge \tau_{\text{qual}}$).
      2. **`FAILED` ($N_{\text{failed}}$):** Definitive task failure ($S_{\text{task}} = 0$, reasons: `FAILED_PIPELINE_TERMINATION`, `FAILED_DETERMINISTIC_CONSTRAINTS`, `FAILED_OUTPUT_QUALITY`).
      3. **`INDETERMINATE` ($N_{\text{indeterminate}}$):** An execution record exists, has reached a terminal execution status (`status IN ('COMPLETED', 'FAILED', 'TIMED_OUT')`), but required evaluation inputs are unavailable ($S_{\text{task}} = \text{null}$; reason `INDETERMINATE_MISSING_CONSTRAINT_EVALUATION` or `INDETERMINATE_MISSING_QUALITY_EVALUATION`).
      4. **`UNOBSERVED` ($N_{\text{unobserved}}$):** No execution record exists in `experimental_runs` for the scheduled repetition at the batch finalization boundary (i.e., the prescribed run was never dispatched or failed before database insertion).
      5. **`ABANDONED` ($N_{\text{abandoned}}$):** An execution record exists in `experimental_runs` but remains unresolved (non-terminal) at the defined finalization boundary.

  - **Formal Definition of the Batch Finalization Boundary and Batch-Level Concurrency Protocol**:
    To eliminate ambiguity between legitimate ongoing execution and abandoned execution, prevent race conditions during state transitions, and guarantee that new execution records cannot be inserted while the finalizer is classifying absent scheduled repetitions as `UNOBSERVED`, the batch finalization boundary is governed by a strict, two-tier concurrency and serialization protocol:

    * **Authoritative Batch Lifecycle State Machine**:
      Every experimental execution batch possesses an authoritative lifecycle state tracked at the parent batch level:
      1. **`OPEN` (Dispatchable):** Active state where new runs can be scheduled, dispatched, and created. Active workers execute pipelines. `in_progress_count` tracks active runs. If a finalization transaction fails and rolls back, the batch remains `OPEN`, enabling clean retries.
      2. **`FINALIZING` (Transient In-Transaction State):** Entered strictly within an active finalization transaction after acquiring an exclusive lock (`FOR UPDATE`). Dispatch is frozen across the system; new creation requests are rejected. If the transaction rolls back, this state is undone and automatically reverts to `OPEN`.
      3. **`FINALIZED` (Closed & Immutable):** Established **only** upon successful commit of the finalization transaction containing completed run reconciliation, verified schedule manifest diff, validated 5-state accounting identity, and persisted audit data (`batch_finalized = True`).

    * **Trigger Event / Explicit Operation:**
      A batch is closed exclusively by an explicit, auditable operation:
      1. An orchestrator batch sweep completion event confirming all scheduled dispatches have either concluded or been processed;
      2. An explicit operator CLI command or API call (e.g., `POST /api/experiments/batches/{batch_id}/finalize`); or
      3. The expiration of an explicitly documented batch execution window configuration.
      *No arbitrary timeout duration is introduced or assumed by the evaluation engine without a separate, documented configuration decision.*

    * **Two-Tier Serialization Protocol (Batch-Level Freeze + Row-Level Reconciliation)**:
      Row-level locks on existing `experimental_runs` rows alone cannot prevent concurrent inserts of previously absent scheduled repetitions. Therefore, finalization coordinates at the parent batch level:

      - **Phase 1: Batch Lock Acquisition & Dispatch Freezing (Tier 1):**
        The finalization process begins by opening an explicit PostgreSQL transaction and acquiring an exclusive lock on the parent batch record:
        ```sql
        -- Acquire exclusive lock and transition to FINALIZING
        SELECT id, status FROM experiment_batches
        WHERE id = :batch_id AND status = 'OPEN'
        FOR UPDATE;

        UPDATE experiment_batches
        SET status = 'FINALIZING',
            finalization_started_at = :now,
            finalized_by = :operator_id
        WHERE id = :batch_id AND status = 'OPEN';
        ```
        (Alternatively, via atomic compare-and-swap CAS: `UPDATE experiment_batches SET status = 'FINALIZING' WHERE id = :batch_id AND status = 'OPEN' RETURNING id`).
        If the batch is not in `OPEN` status, the finalization request is rejected (HTTP 409 Conflict).

      - **Coordination with Execution Dispatch & Record Creation:**
        Whenever the task execution orchestrator attempts to dispatch a run and create an `experimental_runs` row, it must coordinate with the same batch record within its insertion transaction:
        ```sql
        -- Dispatch check: verify parent batch is OPEN
        SELECT status FROM experiment_batches
        WHERE id = :batch_id
        FOR SHARE;
        ```
        If the batch is `FINALIZING` or `FINALIZED`, the creation is rejected immediately (`BatchClosedError`), preventing any execution from being initiated. Because the finalizer holds an exclusive `FOR UPDATE` lock while transitioning `OPEN -> FINALIZING`, no concurrent dispatch transaction can acquire a shared lock or insert new runs. Once `FINALIZING` is committed, all future dispatch requests fail.

      - **Phase 2: Concurrency-Safe Active Run Reconciliation (Tier 2):**
        Once dispatch is frozen and creation of new runs is impossible, the finalizer reconciles all already-created runs belonging to the batch using row-level locking or conditional atomic updates:
        ```sql
        -- Lock all active non-terminal runs for this batch
        SELECT id, status FROM experimental_runs
        WHERE batch_id = :batch_id AND status IN ('PENDING', 'RUNNING')
        FOR UPDATE;
        ```
        - If a locked row remains `PENDING` or `RUNNING`, it is transitioned to `status = 'ABANDONED'` with reason `ABANDONED_EXECUTION_UNRESOLVED_AT_FINALIZATION` and timestamped.
        - If a concurrent worker completed and committed immediately prior to lock acquisition (status is now `COMPLETED`, `FAILED`, or `TIMED_OUT`), the finalizer leaves it untouched; the run proceeds through normal evaluation.
        - If a worker attempts to commit a late completion after the finalizer has marked the run `ABANDONED`, the worker's conditional update (`WHERE id = :run_id AND status = 'RUNNING'`) matches zero rows and fails. The late completion is rejected, logged to the execution audit trail, and the run remains definitively `ABANDONED` ($N_{\text{abandoned}}$).

      - **Phase 3: Schedule Manifest Reconciliation Post-Dispatch-Freeze:**
        Only **after** dispatch is frozen and active runs are reconciled does the finalizer compare the recorded runs against the frozen Schedule Manifest ($\mathcal{M}_{\text{scheduled}}$, $N=540$):
        - Any scheduled tuple $(t, c, r) \in \mathcal{M}_{\text{scheduled}}$ that has **no** record in `experimental_runs` is classified as `UNOBSERVED` ($N_{\text{unobserved}}$). Because dispatch is strictly frozen in Phase 1, **it is impossible for a new run to be inserted for this tuple after this check**.
        - Existing unresolved records are classified as `ABANDONED` ($N_{\text{abandoned}}$).
        - Terminal records are evaluated and classified as `SUCCESS` ($N_{\text{successful}}$), `FAILED` ($N_{\text{failed}}$), or `INDETERMINATE` ($N_{\text{indeterminate}}$).

      - **Phase 4: Atomic Accounting Validation & Audit Persistence:**
        Before closing the transaction, the finalizer asserts the 5-state accounting identity:
        $$N_{\text{scheduled\_runs}} = N_{\text{successful}} + N_{\text{failed}} + N_{\text{indeterminate}} + N_{\text{unobserved}} + N_{\text{abandoned}}$$
        If the counts do not sum to $N_{\text{scheduled\_runs}}$ (e.g. 540 across all cells, or 3 per cell), or if any replicate is unassigned or double-counted, an `AccountingIntegrityError` is raised, triggering an immediate transaction `ROLLBACK`.
        Upon validation, the finalizer persists the complete audit record (finalization timestamp, trigger event, operator identity, breakdown of all 5 counts).

      - **Phase 5: Transition to `FINALIZED` and Commit:**
        The parent batch status is transitioned to `FINALIZED`:
        ```sql
        UPDATE experiment_batches
        SET status = 'FINALIZED',
            finalized_at = :now,
            audit_metadata = :audit_json
        WHERE id = :batch_id AND status = 'FINALIZING';
        ```
        The transaction commits. Only now is `batch_finalized = True` emitted in DTOs and reports.

    * **Transaction Rollback, Retries, and Partial-State Protection**:
      The semantics of failed batch finalization are strictly governed by an atomic transaction contract:
      1. **Atomic Transaction Scope:** All finalization operations (Phases 1–5: batch lock, dispatch freeze, active run reconciliation, manifest diff, accounting validation, and audit record creation) execute within a single atomic database transaction.
      2. **Complete Rollback on Failure:** If any reconciliation, accounting validation, audit-persistence, or database operation fails (e.g., deadlock, accounting discrepancy, constraint violation):
         - The entire transaction rolls back completely (`ROLLBACK`).
         - All interim updates—including transitions of `experimental_runs` to `ABANDONED` and `experiment_batches` to `FINALIZING`—are fully undone by the database engine.
      3. **Batch Remains `OPEN`:** Upon rollback, the batch record remains `OPEN`; it must **never** be reported as `FINALIZED` (`batch_finalized` remains strictly `False`), and interim metrics continue to be reported as non-final.
      4. **Independent Audit/Error Logging:** The failed finalization attempt may be recorded separately through an independently committed audit/error record (e.g. in a separate logging transaction or external audit log), capturing the failure reason, stack trace, and timestamp, without implying that the failed finalization transaction committed or altering the `OPEN` batch state.
      5. **Safe Idempotent Retries:** Because the batch cleanly remains `OPEN` and no partial state persists, an operator or automated orchestrator retry may safely attempt finalization again once the underlying issue is resolved.
      6. **Authoritative `FINALIZED` Establishment:** `FINALIZED` is established **only and strictly** by a successful commit containing the completed reconciliation, validated 5-state accounting, required audit data, and final batch-state transition.

    * **Mutual Exclusivity of Lifecycle States**:
      A run can **never** be counted as both `IN_PROGRESS` and `ABANDONED`. `IN_PROGRESS` exists strictly before the finalization boundary. Once finalized, $N_{\text{in\_progress}} = 0$, and every scheduled repetition belongs to exactly one final accounting category.

    * **Protection Against Misrepresenting Infrastructure Stops as Agent Failures:**
      Neither `UNOBSERVED` runs nor `ABANDONED` runs may be silently counted as agent failures ($S_{\text{task}} = 0$). Unresolved runs at finalization reflect orchestration halts, worker crashes, or environment boundaries—not agent reasoning or task performance failures.

  - **Post-Finalization Mutually Exclusive Accounting Identity**:
    The fundamental accounting identity is applied **strictly after the batch has reached its defined finalization boundary**, when every scheduled repetition $(t, c, r) \in \mathcal{M}_{\text{scheduled}}$ belongs to exactly one of the five mutually exclusive final categories:
    $$N_{\text{scheduled\_runs}} = N_{\text{successful}} + N_{\text{failed}} + N_{\text{indeterminate}} + N_{\text{unobserved}} + N_{\text{abandoned}}$$
    where:
    * $N_{\text{scheduled\_runs}} = 3$ per task-condition cell ($540$ total across 60 tasks $\times$ 3 conditions).
    * $N_{\text{evaluable}} = N_{\text{successful}} + N_{\text{failed}}$ (all runs yielding a definitive binary task success outcome).
    * $N_{\text{observed}} = N_{\text{evaluable}} + N_{\text{indeterminate}} + N_{\text{abandoned}}$ (all runs that produced a persisted execution record in `experimental_runs`).
    * $N_{\text{in\_progress}} = 0$ (all runs are fully resolved into final categories; zero lingering active states).
    * Every scheduled repetition ($r \in \{1, \dots, R\}$) maps to exactly one of the five final categories, ensuring zero double-counting, zero missing units, and exact conservation across the entire scheduled universe.

  - **Task Success Rate ($\text{TSR}$):** Computed strictly over evaluable runs:
    $$\text{TSR} = \begin{cases} \frac{N_{\text{successful}}}{N_{\text{evaluable}}} \times 100\% & \text{if } N_{\text{evaluable}} > 0 \\ \text{null / N/A} & \text{if } N_{\text{evaluable}} = 0 \end{cases}$$

  - **Evaluation Coverage ($C_{\text{eval}}$):** Proportion of prescribed experimental runs that yielded a definitive evaluable outcome:
    $$\text{Evaluation Coverage} = \begin{cases} \frac{N_{\text{evaluable}}}{N_{\text{scheduled\_runs}}} \times 100\% & \text{if } N_{\text{scheduled\_runs}} > 0 \\ \text{null / N/A} & \text{if } N_{\text{scheduled\_runs}} = 0 \end{cases}$$
    *Both $N_{\text{unobserved}}$ and $N_{\text{abandoned}}$ directly reduce Evaluation Coverage* through the frozen scheduled-run denominator ($N_{\text{scheduled\_runs}}$), signaling data or execution gaps with total transparency without distorting TSR.

  - **Mandatory Co-Reporting Rule:** TSR, Evaluation Coverage, $N_{\text{indeterminate}}$, $N_{\text{unobserved}}$, and $N_{\text{abandoned}}$ (alongside $N_{\text{successful}}$, $N_{\text{failed}}$, and $N_{\text{scheduled\_runs}}$) **must always be reported together** for every experimental condition.
* This module is a pure function with no database writes of its own; its output (`task_success`, `task_success_reason`) is stored within the evaluation result record.

### 3.6 Task‑Level Aggregator

The aggregator operates **incrementally** and produces a `task_condition_summary` as soon as any runs exist, including failed runs. It does **not** require all three repetitions to be completed.

* **Inputs** – All `ExperimentalRun` rows and their associated evaluation results for a given `(task_id, condition_id)`.
* **Computed fields**:
  * `scheduled_repetitions` – total repetitions prescribed by design ($N_{\text{scheduled\_runs}} = 3$).
  * `observed_repetitions` – total runs found in `experimental_runs` ($N_{\text{observed}} = N_{\text{evaluable}} + N_{\text{indeterminate}} + N_{\text{abandoned}}$).
  * `completed_repetitions` – runs with status `COMPLETED`.
  * `failed_count`, `timed_out_count` – breakdown of non‑completed pipeline runs.
  * `in_progress_count` – count of non-terminal runs (`PENDING`, `RUNNING`) observed prior to batch finalization boundary; $0$ post-finalization.
  * `operational_completion_rate` – `completed_repetitions / scheduled_repetitions`.
  * `successful_evaluations_count` – count of runs with $S_{\text{task}} = 1$ ($N_{\text{successful}}$).
  * `failed_evaluations_count` – count of runs with $S_{\text{task}} = 0$ ($N_{\text{failed}}$).
  * `indeterminate_evaluations_count` – count of runs with $S_{\text{task}} = \text{null}$ ($N_{\text{indeterminate}}$).
  * `unobserved_runs_count` – count of missing scheduled replicates with no execution record ($N_{\text{unobserved}}$).
  * `abandoned_runs_count` – count of unresolved execution records at batch finalization boundary ($N_{\text{abandoned}}$).
  * `evaluable_runs_count` – count of evaluable runs ($N_{\text{evaluable}} = N_{\text{successful}} + N_{\text{failed}}$).
  * `task_success_rate` – $\text{TSR} = \frac{N_{\text{successful}}}{N_{\text{evaluable}}} \times 100\%$ (or `null / N/A` if $N_{\text{evaluable}} = 0$).
  * `evaluation_coverage` – $C_{\text{eval}} = \frac{N_{\text{evaluable}}}{N_{\text{scheduled\_runs}}} \times 100\%$ (or `null / N/A` if $N_{\text{scheduled\_runs}} = 0$).
  * `batch_finalized` – boolean flag explicitly populated from authoritative batch state (defaults to `False` if unfinalized; missing state cannot imply finalization; final accounting and evaluation coverage are non-final while open).
  * `mean_quality` – mean of `Q_out` over completed runs with non‑null quality scores.
  * `mean_latency_ms` – mean of `wall_clock_ms` over completed runs with non‑null latency.
  * `mean_total_tokens` – mean of `total_tokens` over completed runs with non‑null token counts.
  * `telemetry_completeness` – flags for each Pareto objective indicating whether data is available.
  * `aggregation_status` – `COMPLETE` (3/3 completed), `PARTIAL` (1–2/3 completed), `UNAVAILABLE` (0/3 completed).
  * `pareto_eligibility` – see §3.7.
* **Outputs** – Updated (or newly created) row in the planned `task_evaluation_aggregates` table.
* **Edge cases**:
  * **Zero completed runs** – quality/latency/token means are `null`; `aggregation_status = UNAVAILABLE`.
  * **One or two completed runs** – aggregates computed over available completed runs; `aggregation_status = PARTIAL`.
  * **All three completed** – full aggregates; `aggregation_status = COMPLETE`.
  * **Missing telemetry** – affected fields stay `null`; aggregates compute over non‑null subset.

### 3.7 Pareto Analysis: Eligibility and Dominance

**These are distinct concepts and must not be conflated.**

**Pareto eligibility** – A task‑condition cell is eligible for ordinary tri‑objective Pareto comparison **only** when:
1. `aggregation_status = COMPLETE` (all three technical repetitions completed).
2. All three Pareto‑objective task‑level means are non‑null: `mean_quality`, `mean_latency_ms`, `mean_total_tokens`.

A cell that fails either condition is marked `pareto_eligible = False`. It remains in the experimental dataset and in operational reliability analysis, but is excluded from mathematical Pareto dominance comparisons and recorded as `UNAVAILABLE_DUE_TO_INCOMPLETE_DATA`.

**Pareto dominance** – The frozen three‑objective dominance definition from `docs/12_PHASE_5_EVALUATION_SPECIFICATION.md` §3.1:

Condition X Pareto‑dominates Condition Y on task i (X ≻ᵢ Y) iff **both** cells are Pareto‑eligible, and:
* (Q̄ₓ ≥ Q̄ᵧ ∧ T̄ₓ ≤ T̄ᵧ ∧ C̄ₓ ≤ C̄ᵧ) ∧ (Q̄ₓ > Q̄ᵧ ∨ T̄ₓ < T̄ᵧ ∨ C̄ₓ < C̄ᵧ)

Objectives: maximise quality (↑), minimise latency (↓), minimise tokens (↓).

A single successful individual repetition does **not** constitute task‑level Pareto dominance; dominance operates strictly on task‑level means aggregated over R=3 technical replicates.

**Incomplete‑cell cells** remain in the dataset for:
* Operational reliability analysis (pipeline completion rate, failure counts).
* TSR calculation.
* Descriptive reporting.

They are excluded from:
* Ordinary continuous Pareto dominance calculations.
* Dominance rate statistics.

The count of unavailable comparisons (`N_unavail`) is reported alongside the empirical Pareto frontier.

### 3.8 Historical Data Boundary

| Experimental Condition | Historical Access for Team‑Selection | Evaluation Result Access |
|---|---|---|
| **Group A** (fixed baseline) | **No** historical performance retrieval – selection policy is `FIXED_PIPELINE`. | Full access to own evaluation results. |
| **Group B** (rule‑based adaptive) | **No** historical performance retrieval – selection uses deterministic rules only. | Full access to own evaluation results. |
| **Group C** (history‑aware) | Read‑only access **only** to calibration‑partition aggregates (`protocol_split == "CALIBRATION"`). Held‑out outcomes are never written to or read from the historical store. | Full access to own evaluation results. |

The historical data boundary applies specifically to **team‑selection** access. Retrieval of a condition's own evaluation summaries is always permitted for all groups.

---

## 4. Versioned Evaluation Result Storage (Append‑Only Design)

Instead of over‑loading `PerformanceMeasurement`, we propose a separate **append‑only** table `evaluation_results` (planned, **not** created yet).

### 4.0 Columns

| Column | Type | Nullable | Description |
|---|---|---|---|
| `id` | UUID PK | No | Record identifier. |
| `run_id` | UUID FK → `experimental_runs` | No | Source run. |
| `evaluator_type` | String/Enum | No | `AUTOMATED`, `HUMAN`, or `ADJUDICATED`. |
| `evaluation_sequence` | Integer | No | Monotonically increasing sequence per `(run_id, evaluator_type)`, starting at 1. |
| `rubric_version` | String | No | e.g., `v1.0`. |
| `model_name` | String | Yes | Populated for `AUTOMATED`. |
| `model_prompt_version` | String | Yes | Populated for `AUTOMATED`. |
| `evaluator_id` | String | Yes | Human auditor identifier (for `HUMAN` and `ADJUDICATED`). |
| `evaluation_timestamp` | DateTime (UTC) | No | When the evaluation was performed. |
| `rubric_correctness` | Float | Yes | Anchor value or `null`. |
| `rubric_completeness` | Float | Yes | Anchor value or `null`. |
| `rubric_coherence` | Float | Yes | Anchor value or `null`. |
| `rubric_relevance` | Float | Yes | Anchor value or `null`. |
| `rubric_quality_score` | Float | Yes | Weighted composite Q_out, or `null` if any dimension is missing. |
| `constraint_success` | Boolean | Yes | Overall constraint pass/fail. |
| `constraint_score` | Float | Yes | M‑02 proportion of rules passed. |
| `constraint_details` | JSONB | Yes | Per‑rule pass/fail details. |
| `pipeline_completion` | Boolean | Yes | M‑01 binary flag. |
| `task_success` | Boolean | Yes | M‑03 derived gate (`true`, `false`, or `null` if indeterminate). |
| `task_success_reason` | String | Yes | Reason code (`PASSED`, `FAILED_PIPELINE_TERMINATION`, `FAILED_DETERMINISTIC_CONSTRAINTS`, `FAILED_OUTPUT_QUALITY`, `INDETERMINATE_MISSING_QUALITY_EVALUATION`). |
| `telemetry_snapshot` | JSONB | Yes | Snapshot of M‑05…M‑10 computed values. |
| `status` | String/Enum | No | `SUCCESS`, `INCOMPLETE`, `FAILED`. |
| `error_message` | Text | Yes | Error details if status is FAILED. |

### 4.1 Append‑Only Semantics and Concurrency Architecture

* **Immutability** – Once persisted, an evaluation result row is never modified, updated, or deleted. Every evaluation execution creates an entirely new record, ensuring a complete, tamper-proof audit trail.
* **Database-Level Uniqueness Constraint** – A composite unique index on `(run_id, evaluator_type, evaluation_sequence)` enforces sequence uniqueness and physical isolation at the relational engine level.
* **PostgreSQL-Safe Concurrency and Sequence Allocation**:
  - The aggregate query pattern `SELECT MAX(...) FOR UPDATE` is prohibited in PostgreSQL because aggregate functions cannot take row-level locking clauses.
  - **Serialization Mechanism:** Concurrency is serialized by acquiring an exclusive row-level lock on the stable parent record in `experimental_runs` within an active transaction before sequence determination:
    ```sql
    -- Step 1: Serialize concurrent evaluation requests on the parent run record
    SELECT id FROM experimental_runs WHERE id = :run_id FOR UPDATE;
    ```
  - **Sequence Allocation:** While holding the exclusive parent row lock, the transaction determines the next sequence number for the target evaluator type:
    ```sql
    -- Step 2: Determine next sequence number for this specific evaluator type
    SELECT COALESCE(MAX(evaluation_sequence), 0) + 1
    FROM evaluation_results
    WHERE run_id = :run_id AND evaluator_type = :evaluator_type;
    ```
  - **Insert with Allocated Sequence:** The new record is inserted with `evaluation_sequence = next_sequence`.
  - **Uniqueness Conflict Recovery:** If an unexpected uniqueness collision occurs (e.g., external uncoordinated inserts), the transaction rolls back, catches the `UniqueViolation` (SQLSTATE `23505`), and executes an automatic retry (re-acquiring the parent lock up to 3 attempts). If retries exhaust, an explicit `EvaluationError(status_code=409, message="Concurrent evaluation sequence conflict")` is raised.
  - **Immutable Retention:** Failed or conflicting attempts never overwrite earlier successful evaluations; previous sequence records remain completely untouched.

* **Independent Latest-Valid-Result Selection (Zero Cross-Type Substitution)**:
  - Reporting and analysis modules must select the latest valid result **strictly independently for each `(run_id, evaluator_type)` pair**.
  - **Strict No-Substitution Rule:** Under no circumstances may `AUTOMATED`, `HUMAN`, or `ADJUDICATED` records be combined, substituted, or coalesced into an untyped single "score". Automated benchmark analyses consume only `AUTOMATED` evaluations; human agreement studies consume only `HUMAN` and `ADJUDICATED` evaluations.
  - **Exact Selection Query (per evaluator_type):**
    ```sql
    -- Query: Latest successful result for a designated run and evaluator type
    SELECT *
    FROM evaluation_results
    WHERE run_id = :run_id
      AND evaluator_type = :evaluator_type
      AND status = 'SUCCESS'
    ORDER BY evaluation_sequence DESC
    LIMIT 1;
    ```
  - **Diagnostic Fallback Query:** If no `SUCCESS` record exists for the requested evaluator type, reporting queries retrieve the latest attempt for transparency:
    ```sql
    -- Fallback Query: Latest record of any status for diagnostics
    SELECT *
    FROM evaluation_results
    WHERE run_id = :run_id
      AND evaluator_type = :evaluator_type
    ORDER BY evaluation_sequence DESC
    LIMIT 1;
    ```

* **Human and Adjudicated Independence**:
  - `HUMAN` and `ADJUDICATED` evaluations maintain independent sequence spaces and independent records from `AUTOMATED` runs.
  - An automated re-evaluation never overwrites, invalidates, or increments sequence counters for human audit results.
* **Duplicate Request Behavior**:
  - For `AUTOMATED`: A new evaluation run generates a new evaluation record with `evaluation_sequence = current_max + 1`.
  - For `HUMAN` and `ADJUDICATED`: Submitting duplicate scores for an already evaluated auditor on the same run returns an HTTP `409 Conflict`. Human scores are fixed empirical audit artifacts.

### 4.2 Final Research Dataset (Separated from Evaluation API)

`FINAL_DATASET` is **not** an evaluator type accepted by `POST /api/evaluation/evaluate-run`. The final research‑analysis dataset is a **derived, read‑only research artifact** assembled offline after all experimental runs, automated evaluations, and human audits are complete.

Its creation is a controlled analysis operation:
* A CLI command or script aggregates the latest valid `AUTOMATED`, `HUMAN`, and `ADJUDICATED` evaluation results per run.
* The output is a static export (CSV/JSON) for statistical analysis.
* It is not stored in `evaluation_results` and does not interact with the evaluation API.

---

## 5. Historical Store Update Process (Controlled)

Updates to `historical_performance_records` are performed by a controlled background worker and are **never automatic** consequences of evaluation.

### 5.1 Eligibility Checks (all must pass)

| Check | Requirement | Rejection Behaviour |
|---|---|---|
| **Condition** | `run.condition_id == 'GROUP_C'` | Rejected; only Group C uses historical memory. |
| **Partition** | `task.protocol_split == 'CALIBRATION'` | Rejected; held‑out results must never enter calibration history. |
| **Evaluator provenance** | `evaluator_type == 'AUTOMATED'` | Rejected; `HUMAN` and `ADJUDICATED` scores must never enter Group C historical memory. |
| **Evaluation status** | `status == 'SUCCESS'` | Rejected; incomplete or failed evaluations are not eligible. |
| **Required telemetry** | `wall_clock_ms`, `total_tokens`, and `rubric_quality_score` are all non‑null | Rejected; partial telemetry is not eligible. |
| **Source run reference** | Valid FK to `experimental_runs.id` | Rejected; orphaned records are not eligible. |
| **Duplicate prevention** | `run_id` not already present in `source_run_ids` of the matching historical aggregate | Rejected; prevents double‑counting. |

### 5.2 Update Procedure

1. Worker queries for eligible evaluation results not yet reflected in the historical store.
2. For each eligible result, it finds or creates the matching `HistoricalPerformanceRecord` by `(task_category, complexity_level, topology_signature, protocol_origin='CALIBRATION')`.
3. It incrementally updates `sample_count`, `mean_wall_clock_ms`, `mean_quality_score`, `mean_tokens`, `success_rate`, and appends the `run_id` to `source_run_ids`.
4. If any check in §5.1 fails, the result is skipped and a warning is logged. No exception is raised.

---

## 6. API Contracts

### 6.1 `POST /api/evaluation/evaluate-run`

* **Request** (`application/json`)
```json
{
  "run_id": "<uuid>",
  "evaluator_type": "AUTOMATED" | "HUMAN" | "ADJUDICATED",
  "human_scores": {
    "correctness": 0.75,
    "completeness": 1.00,
    "coherence": 0.75,
    "relevance": 0.75,
    "evaluator_id": "auditor_01"
  }
}
```
`human_scores` is required when `evaluator_type` is `HUMAN` or `ADJUDICATED`, and must not be provided for `AUTOMATED`.

* **Response (200)** – `EvaluationResultResponse` JSON (includes `evaluation_id`, `evaluation_sequence`, full scores and metrics).
* **Errors**:
  * 404 – Run not found.
  * 400 – Run not in terminal state, or `human_scores` provided for `AUTOMATED`.
  * 409 – Duplicate `HUMAN` or `ADJUDICATED` evaluation already exists for this run.
  * 422 – Invalid scores (not valid anchors), missing required fields.
  * 500 – Internal error.

### 6.2 `GET /api/evaluation/task-summary/{task_id}`

* **Query** – `condition_id` optional (default: all conditions).
* **Response** – Summary object containing:
  * Per‑run evaluation results (all attempted runs including failed/timed‑out).
  * Aggregate statistics as defined in §3.6 (attempted/completed counts, means, operational rates).
  * `aggregation_status`, `pareto_eligible`.
  * Segregated latest evaluations per evaluator type (`latest_automated_evaluations`, `latest_human_evaluations`, `latest_adjudicated_evaluations`), strictly enforcing the zero cross-type substitution rule.
* **Permissions** – All groups (A, B, C) may retrieve their own task‑level summary. This endpoint does **not** expose historical team‑selection data.
* **Errors** – 404 (task not found), 400 (invalid condition), 500.

---

## 7. Metric Responsibility Separation

| Metric | Responsible Module | Source | Output Type & Operational Definition |
|---|---|---|---|
| **M‑01** Pipeline completion (`R_pipeline`) | Telemetry & Metrics Calculator | `ExperimentalRun.status` | Strictly binary $\{0, 1\}$. $1$ if `status == "COMPLETED"`; $0$ if `FAILED` or `TIMED_OUT`. Unaffected by quality scoring. |
| **M‑02** Constraint compliance (`C_rules`) | Deterministic Constraint Evaluator | `Task.deterministic_constraints` + `final_output` | Continuous scalar $[0.0, 1.0]$. Proportion of programmatic rules satisfied. $0.0$ if run failed or emitted no output. |
| **M‑03** Overall task success (`S_task`) | Task Success Synthesizer | Derived from M‑01, M‑02, M‑04 | Discrete ternary $\{1, 0, \text{null}\}$ with explicit `task_success_reason`. $1$ if all gates pass; $0$ if pipeline crashed, timed out, violated constraints, or failed quality; $\text{null}$ (INDETERMINATE) if completed but $C_{\text{rules}}$ is missing, or completed and constraints met but $Q_{\text{out}}$ is missing. |
| **M‑04** Composite output quality (`Q_out`) | Rubric Quality Evaluator | LLM judge / human auditor scores | Continuous scalar $[0.0, 1.0]$ or $\text{null}$. Weighted composite $Q_{\text{out}} = 0.35\cdot\text{corr} + 0.25\cdot\text{comp} + 0.20\cdot\text{coh} + 0.20\cdot\text{rel}$. Evaluates to $\text{null}$ if any required dimension is missing. |
| **M‑05** Wall‑clock latency (`T_wall`) | Telemetry & Metrics Calculator | `started_at`, `completed_at` timestamps | Integer milliseconds ($T_{\text{wall}} > 0$). Capped at 180,000 ms on timeout. |
| **M‑06** Token consumption (`C_token`) | Telemetry & Metrics Calculator | `AgentExecutionRecord` token fields | Integer cumulative tokens $\ge 0$. `null` if server telemetry omitted. |
| **M‑07a** Pareto dominance | Task‑Level Aggregator | Derived from task‑level means | Strict 3D non-dominated sorting across eligible cells $(Q̄ \uparrow, T̄ \downarrow, C̄ \downarrow)$. |
| **M‑07b** Efficiency index (`J_eff`) | Task‑Level Aggregator | Derived from Q̄, T̄, T_ref | Continuous scalar $J_{\text{eff}} = \bar{Q}_{\text{task}} \times (T_{\text{ref}} / \bar{T}_{\text{task}})$. |
| **M‑08a** Unique‑agent utilisation | Telemetry & Metrics Calculator | `AgentExecutionRecord` distinct roles | Continuous scalar $[0.25, 1.0]$. Distinct agent roles / 4.0. |
| **M‑08b** Total invocations | Telemetry & Metrics Calculator | `AgentExecutionRecord` count | Integer count $\ge 1$. Sum of executed node steps. |
| **M‑09a** Reviewer defect flag | Telemetry & Metrics Calculator | Reviewer output JSON | Binary $\{0, 1\}$. Diagnostic telemetry only. |
| **M‑09b/c** Defect precision/recall | Pending human validation | Human reference standards | Continuous scalar $[0.0, 1.0]$ or `N/A` on empty prediction/reference sets. |
| **M‑10a** Decision completeness | Telemetry & Metrics Calculator | `TeamSelectionDecision` schema | Binary compliance percentage $[0\%, 100\%]$. |
| **M‑10b** Human understandability | Pending human validation | Likert scale expert review | Likert scalar $[1.0, 5.0]$. |

---

## 8. Testing Strategy

| Test Category | Description | Deterministic? | Fixtures |
|---|---|---|---|
| Constraint evaluation | Verify each rule type (keyword block, length limits, JSON schema, AST, forbidden terms) passes/fails as expected. | Yes | Mock `ExperimentalRun` with crafted `final_output` and `deterministic_constraints`. |
| Weighted composite formula | Verify `Q_out = 0.35*corr + 0.25*comp + 0.20*coh + 0.20*rel`; verify `null` when any dimension missing; verify no renormalisation. | Yes | Parametrised anchor combinations including partial nulls. |
| Rubric scoring pathways | A) Automated returns anchor values with provenance; B) Human scores supplied with evaluator_id; C) Adjudicated consensus stored independently. | Yes | Mock evaluator invocations, stub model output, human score dicts. |
| Metrics calculation | Compute wall‑clock, token totals, unique agents, invocation count from synthetic `AgentExecutionRecord`s. | Yes | In‑memory DB rows. |
| Task success (M‑03) complete matrix | Verify truth table across all operational states: 1) $R_{\text{pipeline}}=0 \implies S_{\text{task}}=0$ (`FAILED_PIPELINE_TERMINATION`); 2) completed run with null $C_{\text{rules}} \implies S_{\text{task}}=\text{null}$ (`INDETERMINATE_MISSING_CONSTRAINT_EVALUATION`); 3) $C_{\text{rules}} < 0.85 \implies S_{\text{task}}=0$ (`FAILED_DETERMINISTIC_CONSTRAINTS`); 4) completed run with null $Q_{\text{out}} \implies S_{\text{task}}=\text{null}$ (`INDETERMINATE_MISSING_QUALITY_EVALUATION`); 5) $Q_{\text{out}} < 0.70 \implies S_{\text{task}}=0$ (`FAILED_OUTPUT_QUALITY`); 6) all pass $\implies S_{\text{task}}=1$ (`PASSED`). | Yes | Parametrised inputs verifying all 6 branches. |
| TSR, Coverage, and Lifecycle Accounting | Verify stable repetition identity `(task_id, condition_id, replicate_index)` ($1..R$); verify duplicate insertion rejected by `ix_runs_task_condition_runnum`; verify `IN_PROGRESS` runs are tracked during execution and not counted as unobserved or abandoned; verify two-tier batch finalization concurrency: simulate race condition between execution dispatch/insertion and finalization, asserting dispatch is rejected once batch is FINALIZING (preventing late insertion of previously absent replicates); simulate worker completion races to assert atomic state resolution (no completed run overwritten as ABANDONED); assert transaction rollback on error (batch remains OPEN for retry, failure logged independently, partially finalized batch never reported as finalized); verify 5-state accounting identity $N_{\text{scheduled\_runs}} = N_{\text{successful}} + N_{\text{failed}} + N_{\text{indeterminate}} + N_{\text{unobserved}} + N_{\text{abandoned}}$ ($R=3$); assert Evaluation Coverage (null if denominator is 0) and TSR (null if denominator is 0); verify `batch_finalized` defaults to False and is explicitly bound to authoritative batch state. | Yes | Aggregator test fixtures with concurrent dispatch/finalization races, active, indeterminate, absent, and abandoned runs. |
| Concurrency and sequence allocation | Simulate concurrent evaluation requests on the same `run_id`: assert serialization via `SELECT ... FOR UPDATE` on parent `experimental_runs`, correct sequential assignment of `evaluation_sequence`, and database-level unique index enforcement on `(run_id, evaluator_type, evaluation_sequence)`. | Yes | Multithreaded concurrent DB test client. |
| Independent latest-result selection | Ensure latest AUTOMATED, HUMAN, and ADJUDICATED records are selected strictly independently by `evaluator_type` with zero cross-type substitution or fallback. Verify human duplicate submission returns 409. | Yes | Persisted `evaluation_results` rows across multiple sequence numbers and evaluator types. |
| Missing telemetry | Runs with NULL token counts or latency → metrics remain `null` and aggregates skip missing values. | Yes | Partial `AgentExecutionRecord`s. |
| Task‑level aggregation edge cases | Zero, one, two, three completed runs; verify `aggregation_status`, computed means, failure counts. | Yes | Varying sets of evaluation results. |
| Pareto eligibility | Verify `pareto_eligible = False` for partial/unavailable cells; verify dominance only between eligible cells. | Yes | Mock task‑level aggregates with varying completeness. |
| Historical store eligibility | Attempt update for Group B → rejected; Group C held‑out → rejected; HUMAN source → rejected; verify successful calibration automated update. | Yes | Mock condition, partition, and evaluator type combinations. |
| Integration API | End‑to‑end POST → DB persistence → GET summary including failed runs and segregated latest evaluations. | Yes | Test client with temporary SQLite. |
| Human‑audit path | Provide human scores and verify they are stored with correct provenance and never copied to historical store. | Yes | Mock audit JSON. |
| Error paths | Run missing, DB error simulation, malformed request, invalid anchor values, concurrency conflict retry exhaustion. | Yes | pytest fixtures to raise exceptions. |

---

## 9. Research‑Protocol Safeguards

* **Group A isolation** – No historical performance retrieval; fixed pipeline selection.
* **Group B isolation** – No historical performance retrieval; rule‑based selection only.
* **Calibration‑only for Group C** – Historical reads limited to calibration partition (`protocol_split == 'CALIBRATION'`).
* **Human audit scores** – Stored only in `evaluation_results` with `evaluator_type = HUMAN` or `ADJUDICATED`; never copied to `historical_performance_records`.
* **Held‑out leakage prevention** – Evaluation results from held‑out runs (`protocol_split == 'HELD_OUT'`) are never used to update historical aggregates.
* **Evaluation‑result access** – All groups may retrieve their own evaluation summaries; the historical data boundary applies only to team‑selection access.

---

## 10. Database Audit Classification

| Table / Field | Current Status | Classification |
|---|---|---|
| `performance_measurements` (existing columns: `wall_clock_ms`, `total_*_tokens`, `constraint_success`, `constraint_details`, `rubric_quality_score`, `rubric_correctness`, `rubric_completeness`, `rubric_coherence`, `evaluated_by`) | Verified in `backend/models.py` | Existing and verified |
| `experimental_runs` (existing columns: `status`, `final_output`, `started_at`, `completed_at`, `error_message`) | Verified in `backend/models.py` | Existing and verified |
| `agent_execution_records` (existing columns: `agent_name`, `execution_order`, `prompt_tokens`, `completion_tokens`, `latency_ms`, `status`) | Verified in `backend/models.py` | Existing and verified |
| `historical_performance_records` (existing columns: `task_category`, `complexity_level`, `topology_signature`, `protocol_origin`, `source_run_ids`, `mean_wall_clock_ms`, `mean_quality_score`, `mean_tokens`, `success_rate`) | Verified in `backend/models.py`; composite unique index on `(task_category, complexity_level, topology_signature, protocol_origin)` exists | Existing and verified |
| `rubric_relevance` (planned column on `performance_measurements`) | Not present in models or migrations | Planned migration (Task 5.4) |
| `task_evaluation_aggregates` (planned table) | Not present | Planned migration |
| `evaluation_results` (proposed append‑only table, §4) | Not present | Newly proposed (migration required) |
| `experiment_batches` (planned table; columns: `id`, `name`, `status`, `created_at`, `finalization_started_at`, `finalized_at`, `finalized_by`, `audit_metadata` with `status IN ('OPEN', 'FINALIZING', 'FINALIZED')`) | Not present in models or migrations | Planned migration (Task 5.2/5.3) |
| `batch_id` (planned FK column on `experimental_runs` referencing `experiment_batches.id`) | Not present in models or migrations | Planned migration |

*No unique constraints beyond those already defined in the models are assumed. The proposed unique index on `(run_id, evaluator_type, evaluation_sequence)` is a new migration requirement.*

---

## 11. Interface Specifications (Pseudocode)

```python
from enum import Enum
from typing import Optional, List
from uuid import UUID
from datetime import datetime
from pydantic import BaseModel, Field

# --- Enums ---
class EvaluatorType(Enum):
    AUTOMATED = "AUTOMATED"
    HUMAN = "HUMAN"
    ADJUDICATED = "ADJUDICATED"

class EvaluationStatus(Enum):
    SUCCESS = "SUCCESS"
    INCOMPLETE = "INCOMPLETE"
    FAILED = "FAILED"

class AggregationStatus(Enum):
    COMPLETE = "COMPLETE"      # 3/3 completed
    PARTIAL = "PARTIAL"        # 1-2/3 completed
    UNAVAILABLE = "UNAVAILABLE"  # 0/3 completed

# --- DTOs ---
class EvaluationResultResponse(BaseModel):
    evaluation_id: UUID
    run_id: UUID
    evaluator_type: EvaluatorType
    evaluation_sequence: int
    rubric_version: str
    model_name: Optional[str] = None
    model_prompt_version: Optional[str] = None
    evaluator_id: Optional[str] = None
    evaluation_timestamp: datetime
    rubric_correctness: Optional[float] = None
    rubric_completeness: Optional[float] = None
    rubric_coherence: Optional[float] = None
    rubric_relevance: Optional[float] = None
    rubric_quality_score: Optional[float] = None  # null if any dimension missing
    constraint_success: Optional[bool] = None
    constraint_score: Optional[float] = None
    pipeline_completion: Optional[bool] = None
    task_success: Optional[bool] = None
    task_success_reason: Optional[str] = None
    telemetry_snapshot: Optional[dict] = None
    status: EvaluationStatus
    error_message: Optional[str] = None
    errors: List[str] = Field(default_factory=list)

class TaskConditionSummary(BaseModel):
    task_id: UUID
    condition_id: str
    scheduled_repetitions: int = 3     # N_scheduled_runs (prescribed R=3)
    observed_repetitions: int          # N_observed = N_evaluable + N_indeterminate + N_abandoned
    completed_repetitions: int         # status == "COMPLETED"
    failed_count: int                  # status == "FAILED"
    timed_out_count: int               # status == "TIMED_OUT"
    in_progress_count: int = 0         # Active runs before batch finalization; 0 post-finalization
    batch_finalized: bool = False      # Explicitly populated from authoritative batch state; False indicates open batch (final accounting non-final)
    operational_completion_rate: float # completed / scheduled_repetitions
    successful_evaluations_count: int  # N_successful (S_task == 1)
    failed_evaluations_count: int      # N_failed (S_task == 0)
    indeterminate_evaluations_count: int  # N_indeterminate (S_task == null)
    unobserved_runs_count: int         # N_unobserved (no execution record exists at finalization)
    abandoned_runs_count: int = 0      # N_abandoned (execution record exists but unresolved at finalization)
    evaluable_runs_count: int          # N_evaluable = N_successful + N_failed
    task_success_rate: Optional[float] = None  # TSR = N_successful / N_evaluable * 100 (null if N_evaluable == 0)
    evaluation_coverage: Optional[float] = None  # C_eval = N_evaluable / N_scheduled_runs * 100 (null if N_scheduled_runs == 0)
    mean_quality: Optional[float] = None
    mean_latency_ms: Optional[float] = None
    mean_total_tokens: Optional[float] = None
    aggregation_status: AggregationStatus
    pareto_eligible: bool
    latest_automated_evaluations: List[EvaluationResultResponse] = Field(default_factory=list)
    latest_human_evaluations: List[EvaluationResultResponse] = Field(default_factory=list)
    latest_adjudicated_evaluations: List[EvaluationResultResponse] = Field(default_factory=list)
    all_evaluations: List[EvaluationResultResponse] = Field(default_factory=list)
```

**Transaction boundaries** – The orchestrator wraps each evaluation in a single database transaction. On success → commit. On error → rollback and persist a FAILED evaluation record in a separate transaction.

**Error semantics** – Each module raises a custom `EvaluationError(status_code, message)` that the orchestrator translates to the appropriate HTTP status code.

---

## 12. Implementation Sequence (for subsequent Phase 5 tasks)

1. Add migration for `rubric_relevance` column on `performance_measurements`.
2. Add migration for `evaluation_results` table (including unique index on `(run_id, evaluator_type, evaluation_sequence)`).
3. Add migration for `task_evaluation_aggregates` table.
4. Add `experiment_batches` table migration, foreign key `batch_id` on `experimental_runs`, and schedule manifest generation for auditable tracking of all 540 scheduled repetitions and batch-level serialization.
5. Implement the Deterministic Constraint Evaluator module.
6. Implement the Telemetry & Metrics Calculator module.
7. Implement the Rubric Quality Evaluator (automated pathway first).
8. Implement the Task Success Synthesizer.
9. Implement the Orchestrator and Task‑Level Aggregator.
10. Define the new API routes (`evaluate-run`, `task-summary`).
11. Implement the controlled historical‑store worker.
12. Write unit and integration tests per the testing matrix.
13. Verify all protocol safeguards with end‑to‑end tests.

---

## 13. Risks, Assumptions, and Unresolved Decisions

| Category | Detail |
|---|---|
| **Assumption** | All deterministic constraints can be expressed as simple JSON rules; more complex logical combinations would need a richer engine (future work). |
| **Risk** | Concurrent evaluation sequences – mitigated by acquiring an exclusive row lock on the stable parent `ExperimentalRun` record (`SELECT id FROM experimental_runs WHERE id = :run_id FOR UPDATE`) before sequence determination, backed by a DB-level composite unique constraint `(run_id, evaluator_type, evaluation_sequence)`. |
| **Unresolved Decision** | Exact Ollama model configuration and prompt version for the automated LLM‑judge pathway. The frozen rubric specifies `qwen2.5:7b-instruct-q4_K_M`, Temp=0.0, Seed=42, Context=4096 as the candidate, but this has not been validated against the current hardware. |
| **Assumption** | Rubric anchors `{0.00, 0.25, 0.50, 0.75, 1.00}` are exhaustive; any future refinement will require a schema migration. |
| **Risk** | Integer token‑count overflow – current `Integer` column limit (2,147,483,647) is sufficient for expected token volumes. |
| **Assumption** | The provisional thresholds τ_rules=0.85 and τ_qual=0.70 are subject to calibration validation; they may be adjusted after calibration analysis but before held‑out evaluation. |
| **Unresolved Decision** | Whether `evaluation_results` should store computed M‑07b (J_eff) per‑run or only at the task‑aggregate level. Current design stores it only in `task_evaluation_aggregates`. |

---

*This document is the definitive architectural reference for the Phase 5 Evaluation Engine. All revisions must respect the frozen Phase 5 research specifications (`docs/12`, `docs/13`, `docs/14`).*
