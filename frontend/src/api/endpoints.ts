/**
 * Endpoint registry. `exists: true` means the endpoint is confirmed in the
 * AETHER backend today. Everything else is a REQUIRED contract the frontend
 * needs; it is not assumed to exist. See API_INTEGRATION_GUIDE.md.
 */
export interface EndpointDef {
  key: string;
  method: 'GET' | 'POST';
  path: string;
  exists: boolean;
  usedBy: string;
}

export const ENDPOINTS = {
  health: { key: 'health', method: 'GET', path: '/health', exists: true, usedBy: 'System diagnostics, top bar' },
  healthDatabase: { key: 'healthDatabase', method: 'GET', path: '/health/database', exists: true, usedBy: 'System diagnostics' },
  executeTask: { key: 'executeTask', method: 'POST', path: '/api/tasks/execute', exists: true, usedBy: 'Task studio' },

  dashboardSummary: { key: 'dashboardSummary', method: 'GET', path: '/api/dashboard/summary', exists: true, usedBy: 'Dashboard' },
  tasks: { key: 'tasks', method: 'GET', path: '/api/tasks', exists: true, usedBy: 'Task catalog, task studio' },
  runs: { key: 'runs', method: 'GET', path: '/api/runs', exists: true, usedBy: 'Monitor, reports, evaluation' },
  run: { key: 'run', method: 'GET', path: '/api/runs/{runId}', exists: true, usedBy: 'Monitor, topology, evaluation, reports' },
  adaptiveOverview: { key: 'adaptiveOverview', method: 'GET', path: '/api/adaptive/overview', exists: true, usedBy: 'Adaptive intelligence' },
  historyOverview: { key: 'historyOverview', method: 'GET', path: '/api/history/overview', exists: true, usedBy: 'Historical performance' },
  systemLogs: { key: 'systemLogs', method: 'GET', path: '/api/system/logs', exists: true, usedBy: 'System diagnostics' },
  models: { key: 'models', method: 'GET', path: '/api/system/models', exists: true, usedBy: 'System diagnostics, top bar' },
  executionEvents: { key: 'executionEvents', method: 'GET', path: '/api/executions/{runId}/events', exists: true, usedBy: 'Execution Monitor Live Streaming' },
  executionStatus: { key: 'executionStatus', method: 'GET', path: '/api/executions/{runId}/status', exists: true, usedBy: 'Execution Monitor Status Snapshot' },
} as const satisfies Record<string, EndpointDef>;

export type EndpointKey = keyof typeof ENDPOINTS;
