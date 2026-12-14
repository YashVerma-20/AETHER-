import { useMutation, useQuery } from '@tanstack/react-query';
import { aether } from '../services/aether';
import { useExecutionStore } from '../store/executionStore';
import type { ExecuteTaskRequest, ExecutionRun, Sourced } from '../types/domain';

export const qk = {
  health: ['health'] as const,
  dashboard: ['dashboard'] as const,
  tasks: ['tasks'] as const,
  runs: ['runs'] as const,
  run: (id: string) => ['run', id] as const,
  adaptive: ['adaptive'] as const,
  history: ['history'] as const,
  systemLogs: ['systemLogs'] as const,
  models: ['models'] as const,
};

export const useHealth = () => useQuery({ queryKey: qk.health, queryFn: aether.health, refetchInterval: 30_000 });
export const useDashboard = () => useQuery({ queryKey: qk.dashboard, queryFn: aether.dashboard });
export const useTasks = () => useQuery({ queryKey: qk.tasks, queryFn: aether.tasks });
export const useRuns = () => useQuery({ queryKey: qk.runs, queryFn: aether.runs });
export const useAdaptive = () => useQuery({ queryKey: qk.adaptive, queryFn: aether.adaptive });
export const useHistory = () => useQuery({ queryKey: qk.history, queryFn: aether.history });
export const useSystemLogs = () => useQuery({ queryKey: qk.systemLogs, queryFn: aether.systemLogs });
export const useModels = () => useQuery({ queryKey: qk.models, queryFn: aether.models });

/**
 * Resolves a run for pages that take an optional :runId.
 * Order: run executed in this session (real API result) → GET /api/runs/{id} → latest from list.
 */
export function useResolvedRun(runId: string | undefined) {
  const sessionRuns = useExecutionStore((s) => s.runs);
  const local = runId ? sessionRuns.find((r) => r.runId === runId) : sessionRuns[0];
  const isLocalTerminal = local?.status === 'completed' || local?.status === 'failed';
  const remote = useQuery({
    queryKey: runId ? qk.run(runId) : (['latestRun'] as const),
    queryFn: async (): Promise<Sourced<ExecutionRun | null>> => {
      if (runId) return aether.run(runId);
      const list = await aether.runs();
      return { data: list.data[0] ?? null, source: list.source };
    },
    enabled: !local || !isLocalTerminal,
    retry: false,
  });

  const remoteRun = remote.data?.data;
  const isRemoteTerminal = remoteRun?.status === 'completed' || remoteRun?.status === 'failed';
  const effectiveRun = isRemoteTerminal
    ? remoteRun
    : (local ?? remoteRun ?? null);

  return {
    run: effectiveRun as ExecutionRun | null,
    source: (effectiveRun === local ? 'api' : remote.data?.source) ?? null,
    isLoading: remote.isLoading && !local,
    error: (remote.error as Error | null) ?? null,
    refetch: remote.refetch,
  };
}

export function useExecuteTask() {
  const addRun = useExecutionStore((s) => s.addRun);
  const setLastRaw = useExecutionStore((s) => s.setLastRaw);
  return useMutation({
    mutationFn: (req: ExecuteTaskRequest) => aether.execute(req),
    onSuccess: ({ run, raw }) => {
      setLastRaw(raw);
      if (run) addRun(run);
    },
  });
}
