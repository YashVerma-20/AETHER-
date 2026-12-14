/**
 * Service layer. Every read returns Sourced<T> so the UI always knows
 * whether it is showing backend data or labelled demo data.
 *
 *  - Endpoints that exist are always called for real.
 *  - Endpoints that do not exist yet return demo data only when
 *    VITE_USE_DEMO_DATA=true; otherwise they throw EndpointUnavailableError.
 *  - Health checks never fall back to demo data.
 */
import { buildPath, EndpointUnavailableError, request, ApiError } from '../api/client';
import { ENDPOINTS, type EndpointKey } from '../api/endpoints';
import { env } from '../config/env';
import { demoAdaptive, demoDashboard, demoHistory, demoRuns, demoTasks } from '../mocks/demoData';
import type {
  AdaptiveOverview,
  BenchmarkTask,
  Complexity,
  DashboardSummary,
  ExecuteTaskRequest,
  ExecutionRun,
  Group,
  HealthStatus,
  HistoryOverview,
  LogEntry,
  Sourced,
} from '../types/domain';
import { normalizeExecution, normalizeHealth } from './normalize';

function toComplexityLevel(c: Complexity | string | number | null | undefined): number {
  if (typeof c === 'number' && c >= 1 && c <= 3) return Math.floor(c);
  if (c === 'high' || c === '3') return 3;
  if (c === 'medium' || c === '2') return 2;
  return 1;
}

function toConditionId(g: Group | string | null | undefined): string {
  const clean = (g ?? 'C').toString().toUpperCase().trim();
  if (clean === 'A' || clean === 'GROUP_A') return 'GROUP_A';
  if (clean === 'B' || clean === 'GROUP_B') return 'GROUP_B';
  if (clean === 'C' || clean === 'GROUP_C') return 'GROUP_C';
  return 'CUSTOM';
}

async function readOrDemo<T>(key: EndpointKey, real: () => Promise<T>, demo: () => T): Promise<Sourced<T>> {
  if (ENDPOINTS[key].exists) return { data: await real(), source: 'api' };
  if (env.useDemoData) {
    await new Promise((r) => setTimeout(r, 220)); // lets loading skeletons be reviewed
    return { data: demo(), source: 'demo' };
  }
  throw new EndpointUnavailableError(key);
}

export const aether = {
  async health(): Promise<HealthStatus[]> {
    const check = async (service: string, key: 'health' | 'healthDatabase'): Promise<HealthStatus> => {
      const t0 = performance.now();
      try {
        const raw = await request<unknown>(ENDPOINTS[key].path, { timeoutMs: 8000 });
        return normalizeHealth(service, raw, Math.round(performance.now() - t0));
      } catch (err) {
        return {
          service,
          status: 'down',
          detail: err instanceof Error ? err.message : 'Unknown error',
          latencyMs: null,
          checkedAt: new Date().toISOString(),
        };
      }
    };
    return Promise.all([check('FastAPI', 'health'), check('PostgreSQL', 'healthDatabase')]);
  },

  dashboard: () =>
    readOrDemo<DashboardSummary>('dashboardSummary', () => request(buildPath('dashboardSummary')), () => demoDashboard),

  tasks: () => readOrDemo<BenchmarkTask[]>('tasks', () => request(buildPath('tasks')), () => demoTasks),

  runs: () =>
    readOrDemo<ExecutionRun[]>(
      'runs',
      async () => {
        const rawList = await request<unknown[]>(buildPath('runs'));
        if (!Array.isArray(rawList)) return [];
        return rawList.map((item) => normalizeExecution(item, 'Task Execution') || (item as ExecutionRun));
      },
      () => demoRuns,
    ),

  run: (runId: string) =>
    readOrDemo<ExecutionRun>(
      'run',
      async () => {
        const raw = await request<unknown>(buildPath('run', { runId }));
        return normalizeExecution(raw, 'Task Execution') || (raw as ExecutionRun);
      },
      () => {
        const found = demoRuns.find((r) => r.runId === runId);
        if (!found) throw new ApiError(`Run ${runId} was not found in demo data.`, 404);
        return found;
      },
    ),

  adaptive: () =>
    readOrDemo<AdaptiveOverview>('adaptiveOverview', () => request(buildPath('adaptiveOverview')), () => demoAdaptive),

  history: () =>
    readOrDemo<HistoryOverview>('historyOverview', () => request(buildPath('historyOverview')), () => demoHistory),

  systemLogs: () =>
    readOrDemo<LogEntry[]>('systemLogs', () => request(buildPath('systemLogs')), () => demoRuns.flatMap((r) => r.logs)),

  models: () =>
    readOrDemo<Array<{ name: string; available: boolean }>>(
      'models',
      () => request(buildPath('models')),
      () => [
        { name: 'demo-model-a', available: true },
        { name: 'demo-model-b', available: false },
      ],
    ),

  /** Submit task for execution. Returns accepted response with backend-generated run_id. */
  async execute(req: ExecuteTaskRequest): Promise<{ run: ExecutionRun | null; raw: unknown }> {
    const payload: Record<string, unknown> = {
      prompt: req.description,
      condition_id: toConditionId(req.group),
      complexity_level: toComplexityLevel(req.complexity),
      evaluator_type: 'AUTOMATED',
      persist_to_db: true,
      async_mode: true,
    };
    if (req.runId) payload.run_id = req.runId;
    if (req.taskId) payload.task_key = req.taskId;
    if (req.category) payload.category = req.category.toUpperCase().trim();

    // 1. Separate Operational Planning Resource Budgets
    const tokenBudget = req.budgets?.tokenBudget ?? req.constraints?.maxTokens;
    if (tokenBudget != null) payload.token_budget = tokenBudget;

    const latencyBudgetMs = req.budgets?.latencyBudgetMs ?? req.constraints?.maxLatencyMs;
    if (latencyBudgetMs != null) payload.latency_budget_ms = latencyBudgetMs;

    // 2. M-02 Textual Deterministic Constraints
    payload.deterministic_constraints = { ...(req.deterministicConstraints || {}) };

    const raw = await request<unknown>(ENDPOINTS.executeTask.path, {
      method: 'POST',
      body: payload,
      timeoutMs: 30_000,
    });
    return { run: normalizeExecution(raw, req.description.slice(0, 80)), raw };
  },
};
