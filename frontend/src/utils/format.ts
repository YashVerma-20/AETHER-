import type { AgentRole, Group } from '../types/domain';

export const NOT_MEASURED = 'Not measured';

export const fmtMs = (ms: number | null | undefined): string => {
  if (ms === null || ms === undefined) return NOT_MEASURED;
  if (ms < 1000) return `${Math.round(ms)} ms`;
  return `${(ms / 1000).toFixed(ms < 10_000 ? 2 : 1)} s`;
};
export const fmtInt = (n: number | null | undefined): string =>
  n === null || n === undefined ? NOT_MEASURED : new Intl.NumberFormat('en').format(Math.round(n));
export const fmtPct = (r: number | null | undefined): string =>
  r === null || r === undefined ? NOT_MEASURED : `${Math.round(r * 100)}%`;
export const fmtScore = (s: number | null | undefined): string =>
  s === null || s === undefined ? NOT_MEASURED : s.toFixed(2);
export const fmtTime = (iso: string | null | undefined): string =>
  iso ? new Intl.DateTimeFormat('en', { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(iso)) : '—';
export const fmtRelative = (iso: string): string => {
  const diff = (Date.now() - new Date(iso).getTime()) / 60_000;
  if (diff < 1) return 'just now';
  if (diff < 60) return `${Math.round(diff)} min ago`;
  if (diff < 1440) return `${Math.round(diff / 60)} h ago`;
  return `${Math.round(diff / 1440)} d ago`;
};

export const roleLabel: Record<AgentRole, string> = {
  researcher: 'Researcher',
  analyst: 'Analyst',
  writer: 'Writer',
  reviewer: 'Reviewer',
};

export const groupLabel: Record<Group, string> = {
  A: 'Group A · Fixed',
  B: 'Group B · Heuristic',
  C: 'Group C · Adaptive',
  CUSTOM: 'Custom',
};

/** Group encoding = colour + line pattern. Never rely on colour alone. */
export const groupStyle: Record<'A' | 'B' | 'C', { color: string; dash: string; name: string }> = {
  A: { color: '#8FA3B8', dash: '2 5', name: 'Group A fixed' },
  B: { color: '#E8E4DA', dash: '8 5', name: 'Group B heuristic' },
  C: { color: '#C9A86A', dash: '0', name: 'Group C adaptive' },
};
