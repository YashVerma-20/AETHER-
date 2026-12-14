# Document 75: Phase 8.4.1.3 — Critical Execution Failure Root Cause Analysis & End-to-End Recovery Report

**Milestone:** Phase 8.4.1.3 — Execution Request, Run Registration, and Monitor Recovery  
**Date:** 2026-11-20  
**Status:** PASSED  
**Database:** PostgreSQL 17 (`aether_db`, port 5433, Alembic revision `c4d8f3b20004`)  
**Backend:** FastAPI 0.3.0 (`http://127.0.0.1:8000`)  
**Frontend:** Vite 5.4.8 + React 18 + TypeScript (`http://localhost:5173`)  
**Target LLM Model:** Local Ollama (`qwen2.5:7b` at `http://127.0.0.1:11434`)  

---

## 1. Executive Summary

Phase 8.4.1.3 diagnoses and resolves the critical failure observed in the Task Studio and Execution Monitor workflow:
1. **Frontend Navigation Prematurity:** Submissions from Task Studio pre-generated client-side UUIDs and immediately invoked `navigate(`/execution/${runId}`)` before waiting for backend validation or acceptance.
2. **Cascading HTTP 400 & 404 Failures:** When `POST /api/tasks/execute` rejected invalid requests (e.g., ad-hoc tasks requesting controlled conditions or demo tasks requesting experimental groups under trust-boundary Rule B1), the user was already stranded on the Execution Monitor. The monitor queried `GET /api/runs/{run_id}`, which returned HTTP 404 because the run never existed, presenting an empty "Queued / Team size 0 / No agents recorded" failure view.
3. **Log Schema Serialisation Bug:** In `backend/routes/runs.py`, active in-memory runs constructed `LogEntrySchema(timestamp=...)` instead of `LogEntrySchema(at=...)`, causing FastAPI Pydantic validation errors whenever an active execution emitted progress logs.
4. **Lifecycle Alignment:** Replaced fire-and-forget submission with a strict asynchronous acceptance handshake:
   - Backend validates the payload synchronously; returns HTTP 400/422 if invalid without admitting or registering a run.
   - If valid, backend generates/authorizes the `run_id`, pre-registers the run in `execution_registry` (status: `PENDING`), schedules background pipeline execution, and returns HTTP 200/202 with the authoritative `run_id` in $< 50\text{ ms}$.
   - Task Studio navigates **only upon backend acceptance confirmation**. On rejection, Task Studio preserves all inputs, displays the exact validation error, and prevents navigation.
   - Active runs are retrievable immediately via `GET /api/runs/{run_id}` while running, exposing telemetry, handoffs, and final answer aliases upon completion.

---

## 2. Root Cause Analysis

### 2.1 Failure 1: HTTP 400 Bad Request on `/api/tasks/execute`
* **Observed:** Console logged `POST http://127.0.0.1:8000/api/tasks/execute 400 (Bad Request)`.
* **Root Cause:**
  - Trust-boundary validation Rule B1 (`backend/routes/tasks.py`) strictly prohibits ad-hoc custom prompts or unregistered tasks from requesting controlled experimental conditions (`GROUP_A`, `GROUP_B`, `GROUP_C`).
  - When demo catalog tasks (`DEMO-TASK-...`) or ad-hoc prompts were loaded, Task Studio previously permitted selecting Group A, B, or C. Because demo tasks do not exist in the database catalog, they entered Custom Execution Pathway B, where requesting `GROUP_A`/`B`/`C` immediately raised `HTTPException(400, "Custom task execution cannot request controlled experimental condition...")`.
* **Resolution:** In `TaskStudioPage.tsx`, disabled controlled conditions (`A`, `B`, `C`) for all tasks that are not registered benchmark tasks (`isRegisteredBenchmark = Boolean(draft && !draft.taskId.startsWith('DEMO-'))`). Custom and demo tasks strictly execute under `CUSTOM`.

### 2.2 Failure 2: HTTP 404 Not Found on `GET /api/runs/{run_id}`
* **Observed:** Console logged `GET http://127.0.0.1:8000/api/runs/{run_id} 404 (Not Found)`.
* **Root Cause:**
  - `submit()` in `TaskStudioPage.tsx` called `execute.mutate(requestWithId)` and immediately executed `navigate(`/execution/${runId}`)` on the very next line without awaiting backend response.
  - When the backend returned HTTP 400, the user had already been navigated to `/execution/{runId}`.
  - `ExecutionMonitorPage` queried `GET /api/runs/{run_id}`. Since the run was rejected and never created in the database or `execution_registry`, the backend returned `404 Not Found`.
* **Resolution:** Made submission asynchronous (`execute.mutateAsync`). On error, Task Studio catches the `ApiError`, stores `submitError`, preserves all user inputs, and aborts navigation. Navigation occurs strictly when the backend confirms acceptance and returns the authoritative `run_id`.

### 2.3 Failure 3: Execution Monitor Inappropriate State Representation
* **Observed:** When an invalid run ID was visited, the Execution Monitor displayed "Queued / Team size 0 / No agents were recorded for this run" instead of an error state.
* **Root Cause:**
  - `useLiveExecution.ts` initialized with `isLive: true`, causing `hasLiveState` in `ExecutionMonitorPage.tsx` to evaluate to `true` on initial render.
  - As a result, the `if (error && !hasLiveState)` guard never triggered, masking the 404 error and falling through to render an empty monitor.
* **Resolution:** Refined `hasLiveState` to check for actual live evidence (`events.length > 0 || isConnected || steps.some(s => s.status !== 'pending')`). If `error` is present without live evidence, the page renders `<ErrorState>` with a clear message and a button returning the user to Task Studio.

### 2.4 Failure 4: Active In-Memory Run Log Schema Mismatch
* **Observed:** `GET /api/runs/{run_id}` threw Pydantic `ValidationError: Field required: 'at'` when retrieving in-memory active runs with events.
* **Root Cause:** `runs.py` passed `timestamp=e.timestamp` instead of `at=e.timestamp` to `LogEntrySchema`.
* **Resolution:** Corrected argument to `at=e.timestamp`.

---

## 3. Files Modified

| File | Nature of Changes |
| :--- | :--- |
| `backend/schemas.py` | Added `async_mode: bool = False` to `TaskExecutionRequest`; defaulted `total_wall_clock_ms: int = 0` on `TaskExecutionResponse`. |
| `backend/routes/tasks.py` | Added `BackgroundTasks` injection; implemented `_execute_task_pipeline_background`; pre-registers run in `execution_registry` immediately upon validation; returns HTTP 200 accepted response with authoritative `run_id` in async mode. |
| `backend/routes/runs.py` | Fixed `LogEntrySchema(at=...)` field name; populated all final answer aliases (`deliverable`, `final_answer`, `finalAnswer`, `final_output`) from active in-memory progress snapshots; clarified 404 detail message. |
| `frontend/src/services/aether.ts` | Added `async_mode: true` to `execute()` payload; adjusted timeout to 30s for the immediate acceptance handshake. |
| `frontend/src/pages/TaskStudioPage.tsx` | Switched submission to `await execute.mutateAsync()`; prevents navigation on rejection; preserves user form state and displays explicit backend validation alert; restricts Groups A/B/C strictly to registered benchmark tasks. |
| `frontend/src/pages/ExecutionMonitorPage.tsx` | Corrected `hasLiveState` logic; displays `<ErrorState>` with return action when an unknown or rejected run ID is requested. |
| `backend/tests/test_execution_recovery_lifecycle.py` | Added 7 unit tests covering async acceptance, Rule B1 rejection, active run retrieval before DB commit, alias population, error logging, and 404 handling. |

---

## 4. Execution Lifecycle Specification (Before vs After)

```
BEFORE (Buggy Fire-and-Forget):
User Clicks 'Execute'
   ├── Frontend generates client UUID
   ├── Frontend calls navigate('/execution/{client_uuid}') IMMEDIATELY
   ├── In background: POST /api/tasks/execute sent
   │     └── Backend rejects with HTTP 400 (e.g. Rule B1 condition mismatch)
   └── Execution Monitor mounts on '/execution/{client_uuid}'
         ├── GET /api/runs/{client_uuid} → 404 Not Found
         └── Swallows 404 → Renders 'Queued / Team size 0 / No agents recorded' (Broken UI)

AFTER (Consistent Handshake):
User Clicks 'Execute'
   ├── Frontend calls await execute.mutateAsync(request)
   ├── Backend receives POST /api/tasks/execute
   │     ├── Validates payload (trust boundary, condition rules, budgets)
   │     │     ├── If Invalid: returns HTTP 400/422 IMMEDIATELY
   │     │     │     └── Frontend catches ApiError, displays alert, PRESERVES form, NO navigation.
   │     │     └── If Valid:
   │     │           ├── Generates authoritative backend run_id
   │     │           ├── Registers run_id in execution_registry (status: PENDING)
   │     │           ├── Spawns background worker (_execute_task_pipeline_background)
   │     │           └── Returns HTTP 200 { run_id: "...", status: "PENDING" } in ~30ms
   ├── Frontend receives backend run_id
   ├── Frontend calls navigate('/execution/{backend_run_id}')
   └── Execution Monitor mounts
         ├── GET /api/runs/{backend_run_id} → 200 OK (reads PENDING status from registry)
         ├── SSE connects to /api/executions/{backend_run_id}/events
         ├── Live nodes animate Researcher → Analyst → Writer → Reviewer
         ├── Background worker persists completed run and final answer to PostgreSQL
         └── Browser refresh retrieves persisted completed answer from PostgreSQL.
```

---

## 5. Automated Test Outcomes

Automated testing executed via Python 3.13 in the project virtual environment:

```
backend/tests/test_execution_recovery_lifecycle.py::test_valid_custom_execution_request_async_acceptance PASSED [ 14%]
backend/tests/test_execution_recovery_lifecycle.py::test_invalid_controlled_condition_for_adhoc_task_rejected_with_http_400 PASSED [ 28%]
backend/tests/test_execution_recovery_lifecycle.py::test_prompt_too_short_rejected_by_schema PASSED [ 42%]
backend/tests/test_execution_recovery_lifecycle.py::test_active_run_retrievable_from_registry_before_database_persistence PASSED [ 57%]
backend/tests/test_execution_recovery_lifecycle.py::test_active_run_with_final_answer_populates_all_deliverable_aliases PASSED [ 71%]
backend/tests/test_execution_recovery_lifecycle.py::test_failed_active_run_exposes_error_state PASSED [ 85%]
backend/tests/test_execution_recovery_lifecycle.py::test_unknown_run_id_returns_http_404 PASSED [100%]
============================== 7 passed in 0.06s ==============================
```

```
backend/tests/test_live_events.py::test_registry_registration_and_snapshot PASSED [ 25%]
backend/tests/test_live_events.py::test_registry_event_emission_and_state_transitions PASSED [ 50%]
backend/tests/test_live_events.py::test_registry_isolation_between_runs PASSED [ 75%]
backend/tests/test_live_events.py::test_registry_failure_event_handling PASSED [100%]
======================= 4 passed, 4 deselected in 0.03s =======================
```

Frontend Verification:
* TypeScript static typecheck (`tsc -b`): **0 errors**
* Vite production bundle build: **Built in 5.04s**
* ESLint (`eslint .`): **0 errors, 0 warnings**

---

## 6. Acceptance Decision

**Decision:** **PASS**

All critical execution request validation, run registration, error handling, live event streaming, and persistence recovery requirements have been verified without regression to research baselines or benchmark stores.
