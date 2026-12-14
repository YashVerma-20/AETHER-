import { create } from 'zustand';
import type { BenchmarkTask } from '../types/domain';

/** Carries a catalog task into Task Studio. */
interface DraftState {
  task: BenchmarkTask | null;
  setTask: (t: BenchmarkTask | null) => void;
}

export const useDraftStore = create<DraftState>((set) => ({
  task: null,
  setTask: (task) => set({ task }),
}));
