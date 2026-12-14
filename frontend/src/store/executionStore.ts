import { create } from 'zustand';
import type { ExecutionRun, LiveExecutionState } from '../types/domain';

/** Runs executed in this browser session via the real POST /api/tasks/execute. */
interface ExecutionState {
  runs: ExecutionRun[];
  lastRaw: unknown;
  liveRuns: Record<string, LiveExecutionState>;
  addRun: (run: ExecutionRun) => void;
  updateRun: (runId: string, patch: Partial<ExecutionRun>) => void;
  setLastRaw: (raw: unknown) => void;
  setLiveRun: (runId: string, state: LiveExecutionState) => void;
  clearLiveRun: (runId: string) => void;
}

export const useExecutionStore = create<ExecutionState>((set) => ({
  runs: [],
  lastRaw: null,
  liveRuns: {},
  addRun: (run) => set((s) => ({ runs: [run, ...s.runs.filter((r) => r.runId !== run.runId)] })),
  updateRun: (runId, patch) =>
    set((s) => ({
      runs: s.runs.map((r) => (r.runId === runId ? { ...r, ...patch } : r)),
    })),
  setLastRaw: (raw) => set({ lastRaw: raw }),
  setLiveRun: (runId, liveState) =>
    set((s) => ({
      liveRuns: { ...s.liveRuns, [runId]: liveState },
    })),
  clearLiveRun: (runId) =>
    set((s) => {
      const rest = { ...s.liveRuns };
      delete rest[runId];
      return { liveRuns: rest };
    }),
}));
