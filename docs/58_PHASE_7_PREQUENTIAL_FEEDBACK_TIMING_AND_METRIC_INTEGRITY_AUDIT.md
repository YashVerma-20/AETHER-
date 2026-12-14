
# Phase 7.4.1: Prequential Feedback Timing and Metric Integrity Audit

## 1. Executive Summary

Phase 7.4.1 performs a rigorous audit of the execution feedback loop introduced in Phase 7.4. The objective is to verify that:
1. Historical evidence updates adhere strictly to the prequential evaluation protocol established in Documents 12–18.
2. Repetitions $r \in \{1, 2, 3\}$ for any calibration task $k$ ($1 \le k \le 40$) observe an identical snapshot ($S_{k-1}$) without intra-task repetition leakage.
3. Held-out tasks ($41 \le k \le 60$) evaluate against a permanently frozen snapshot ($S_{40}$).
4. Token measurements for Metric M-06 preserve per-field completeness across prompt, completion, and total usage, and missing values are never fabricated or converted to zero.

---

## 2. Complete Execution Call Sequence Trace

The runtime execution flow executes the following deterministic lifecycle:

```mermaid
sequenceDiagram
    autonumber
    actor Client as Benchmark Harness
    participant Route as tasks.py (/api/tasks/execute)
    participant Selector as GroupCAdaptiveSelector
    participant DB as aether_test_db
    participant Pipeline as DynamicPipeline (LangGraph)
    participant Evaluator as EvaluationPipeline
    participant Worker as feedback_integration.py

    Client->>Route: POST /api/tasks/execute (task_key, condition=GROUP_C, rep=r)
    Route->>Selector: retrieve_calibration_snapshot(current_task_id=task_key)
    Selector->>DB: Query HistoricalPerformanceRecord where task_index < k
    DB-->>Selector: Evidence pool (snapshot S_{k-1})
    Selector-->>Route: Team selection decision (topology T*)
    Route->>Pipeline: Execute selected topology T*
    Pipeline-->>Route: Execution artifacts, node traces, token usage
    Route->>Evaluator: Synthesize evaluation (rubric scores, latency, M01-M09)
    Evaluator-->>Route: EvaluationResult (evaluator_status, rubric_quality_score)
    Route->>Worker: collect_execution_feedback(task, run, pipeline_res, eval_res)
    Worker->>Worker: validate_execution_feedback(Seven Mandatory Gates)
    Worker->>DB: integrate_execution_feedback (Atomic transaction, barrier check)
    DB-->>Worker: Status: PENDING_BARRIER (if r < 3) or ACCEPTED (if r == 3)
    Worker-->>Route: HistoricalUpdateSummary
    Route-->>Client: Response payload with historical_update metadata
```

### Critical Invariant Points:
1. **Pre-Execution Snapshot Isolation**: Snapshot $S_{k-1}$ is retrieved and bound *before* pipeline invocation. Evidence from task $k$ cannot exist in the database while task $k$ is executing.
2. **Post-Evaluation Feedback Synthesis**: Feedback integration occurs *strictly after* evaluation synthesis has concluded with `evaluator_status == "SUCCESS"`.
3. **Atomic Commit & Rollback**: Feedback integration occurs inside an isolated PostgreSQL transaction. Any error triggers immediate rollback without partial side-effects.

---

## 3. Repetition-Level Prequential Isolation

Under the approved benchmark design:
- Each calibration task $k \in [1, 40]$ is evaluated over exactly 3 repetitions: $r \in \{1, 2, 3\}$.
- **Repetition Isolation Rule**: All 3 repetitions of task $k$ must make routing decisions based on snapshot $S_{k-1}$. Repetition 2 must *not* observe the outcome of Repetition 1, and Repetition 3 must *not* observe Repetition 1 or 2.
- **Evidence Release**: Accumulated evidence from task $k$ is committed to the historical evidence pool only after all 3 repetitions have completed, releasing snapshot $S_k$ for subsequent task $k+1$.
- **Held-Out Split Invariant**: For held-out tasks $k \in [41, 60]$, the evidence pool is strictly frozen at snapshot $S_{40}$. Any feedback generated during held-out tasks is rejected at Gate 2 (`GATE_2_SPLIT`).

---

## 4. Token Measurement Integrity and M-06 Completeness

The audit inspected attempt-level token accounting across physical model invocations, logical agents, and workflow aggregation:

1. **Completeness Tracking**:
   - `workflow_p_status`: Status of prompt tokens (`COMPLETE`, `UNMEASURED`).
   - `workflow_c_status`: Status of completion tokens (`COMPLETE`, `UNMEASURED`).
   - `workflow_token_status`: Overall token status (`COMPLETE`, `PARTIAL`, `UNMEASURED`).
2. **Zero-Fabrication Invariant**:
   - Missing prompt or completion tokens remain `None`.
   - Partial subtotals are recorded under `known_tokens_subtotal` and are never promoted to `total_tokens`.
   - Zero tokens (`0`) represents a measured zero count, strictly distinguished from unavailable data (`None`).
3. **Metric M-06 Exclusion**:
   - Incomplete or partial token observations are barred from Metric M-06 aggregation.

---

## 5. Audit Conclusions and Directives for Phase 7.4.2

1. **Repetition Barrier Formalization**: To guarantee prequential isolation mechanically, an exact 3-repetition barrier is required:
   - Repetitions 1 and 2 return `PENDING_BARRIER` with zero store updates.
   - Repetition 3 validates all 3 runs atomically and commits the aggregated sample.
   - Any overflow run ($r > 3$) is quarantined with `REPETITION_BARRIER_OVERFLOW`.
2. **Metric-Specific Historical Admission**: Separating run eligibility from token availability ensures valid task success and latency evidence is not discarded when local Ollama completion tokens are unmeasured.

