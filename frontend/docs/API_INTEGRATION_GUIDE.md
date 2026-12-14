# API integration guide

> None of this was tested against the real backend. The backend's routes, Pydantic schemas and SQLAlchemy models were **not inspected**. Field names below are the frontend's proposed contract.

## Layers
1. `src/api/client.ts`: `request()` (base URL from env, JSON, timeouts, `ApiError`), `EndpointUnavailableError`.
2. `src/api/endpoints.ts`: registry; `exists: true` only for confirmed endpoints.
3. `src/services/aether.ts`: one function per read; returns `Sourced<T>` (`source: 'api' | 'demo'`).
4. `src/services/normalize.ts`: maps raw payloads to domain types; tolerant of snake_case/camelCase; unknown values become `null`.
5. `src/hooks/queries.ts`: TanStack Query hooks used by pages.

To activate an endpoint once the backend ships it: set `exists: true` in the registry, then make the response match the type (or add a mapper in `normalize.ts`). The page switches from demo to real data automatically and the Demo badge disappears.

## Confirmed endpoints
### `GET /health`, `GET /health/database`
Any 2xx counts as reachable unless the body's `status` is `down`, `error`, `unhealthy`, `fail`, `failed` or `disconnected`. Network errors count as unreachable. The body is shown verbatim as detail.

### `POST /api/tasks/execute`
**The request body sent is a guess** — verify against the real schema:
```json
{ "description": "…", "category": "Technology", "complexity": "medium", "group": "C",
  "task_id": null, "constraints": { "max_tokens": null, "max_latency_ms": null } }
```
The response goes through `normalizeExecution`, which looks for: `run_id | runId | execution_id | id` (required), `agents | steps | agent_results | agent_executions[]` with `role | agent | agent_name`, `status`, `attempts`, `latency_ms`, `input_tokens`, `output_tokens`, `error`, `output`; plus `group | condition`, `status`, `total_latency_ms`, `total_tokens`, `final_output | deliverable`, `selection_rationale`.
If no run ID is found, Task studio shows the raw response so the mapper can be written. Timeout is 15 minutes.

## Required endpoints (do not exist yet)
All types are in `src/types/domain.ts`. `null` = not measured.

| Endpoint | Returns | Screens |
|---|---|---|
| `GET /api/dashboard/summary` | `DashboardSummary` | Dashboard |
| `GET /api/tasks` | `BenchmarkTask[]` (with `split`: `calibration` / `held_out`, `status`: `ready` / `review_pending` / `retired`) | Catalog, Studio |
| `GET /api/runs` | `ExecutionRun[]`, newest first | Monitor, Topology, Evaluation, Reports |
| `GET /api/runs/{runId}` | `ExecutionRun` incl. `steps`, `handoffs`, `rationale`, `evaluation`, `logs` | same |
| `GET /api/adaptive/overview` | `AdaptiveOverview`: `posteriors` (alpha, beta, thompsonSample per agent), `pareto`, `decisions`, `groups`, `coldStart`, `eligibleEvidence` | Adaptive |
| `GET /api/history/overview` | `HistoryOverview`: `agents`, `snapshots` (`contributesToLearning` must be false for held-out), `heatmap`, `trend`, `repetitionBarrier` | History |
| `GET /api/system/logs` | `LogEntry[]` | Diagnostics |
| `GET /api/system/models` | `{ name, available }[]` (Ollama) | Diagnostics, top bar |

Backend responsibilities the frontend relies on (it never computes these itself):
- Posterior parameters and Thompson samples; the UI only draws Beta(α, β).
- Pareto frontier membership (`onFrontier`).
- Calibration/held-out eligibility; the UI raises an integrity warning if a held-out snapshot claims to contribute to learning.
- Rubric scores as defined by the frozen rubric; the UI applies no weights.
- Writer presence; the topology page warns if a run has no Writer.

## Future: streaming
For a live monitor, add `GET /api/runs/{runId}/events` (SSE) emitting step and handoff status changes. Merge each event into the cached `ExecutionRun` (`queryClient.setQueryData`), and the existing components will animate real transitions.

## CORS
Allow the frontend origin in FastAPI's `CORSMiddleware`, or proxy `/api` and `/health` through `vite.config.ts` `server.proxy`.
