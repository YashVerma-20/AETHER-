import type { ReactNode } from 'react';
import { CheckCircle2, CircleDashed, CircleSlash, Loader2, RotateCw, XCircle, AlertTriangle, HelpCircle } from 'lucide-react';
import { cn } from '../../utils/cn';
import type { AgentStatus, Group, RunStatus, ServiceState, TaskSplit } from '../../types/domain';
import { groupStyle } from '../../utils/format';

type Tone = 'neutral' | 'bone' | 'slate' | 'brass' | 'ok' | 'warn' | 'fail';
const tones: Record<Tone, string> = {
  neutral: 'border-white/10 text-muted',
  bone: 'border-bone/30 text-bone',
  slate: 'border-slateblue/40 text-slateblue',
  brass: 'border-brass/50 text-brass bg-brass/10',
  ok: 'border-status-ok/40 text-status-ok',
  warn: 'border-status-warn/40 text-status-warn',
  fail: 'border-status-fail/40 text-status-fail',
};

export function Badge({ tone = 'neutral', children, className }: { tone?: Tone; children: ReactNode; className?: string }) {
  return (
    <span className={cn('inline-flex items-center gap-1 whitespace-nowrap rounded-full border px-2 py-0.5 text-2xs', tones[tone], className)}>
      {children}
    </span>
  );
}

export function GroupBadge({ group }: { group: Group }) {
  if (group === 'CUSTOM') return <Badge tone="neutral">Custom</Badge>;
  const s = groupStyle[group];
  return (
    <Badge tone={group === 'C' ? 'brass' : group === 'B' ? 'bone' : 'slate'}>
      <svg width="14" height="4" aria-hidden="true">
        <line x1="0" y1="2" x2="14" y2="2" stroke={s.color} strokeWidth="2" strokeDasharray={s.dash} />
      </svg>
      Group {group}
    </Badge>
  );
}

export function SplitBadge({ split }: { split: TaskSplit }) {
  if (split === 'held_out') return <Badge tone="slate">Held-out</Badge>;
  if (split === 'calibration') return <Badge tone="bone">Calibration</Badge>;
  return <Badge>Custom</Badge>;
}

const stepMeta: Record<AgentStatus, { tone: Tone; label: string; Icon: typeof CheckCircle2 }> = {
  pending: { tone: 'neutral', label: 'Pending', Icon: CircleDashed },
  running: { tone: 'brass', label: 'Running', Icon: Loader2 },
  completed: { tone: 'ok', label: 'Completed', Icon: CheckCircle2 },
  failed: { tone: 'fail', label: 'Failed', Icon: XCircle },
  retrying: { tone: 'warn', label: 'Retrying', Icon: RotateCw },
  skipped: { tone: 'neutral', label: 'Not selected', Icon: CircleSlash },
};

export function AgentStatusBadge({ status }: { status: AgentStatus }) {
  const m = stepMeta[status];
  return (
    <Badge tone={m.tone}>
      <m.Icon size={12} aria-hidden="true" className={status === 'running' ? 'animate-spin' : undefined} />
      {m.label}
    </Badge>
  );
}

export function RunStatusBadge({ status }: { status: RunStatus }) {
  const map: Record<RunStatus, { tone: Tone; label: string; Icon: typeof CheckCircle2 }> = {
    queued: { tone: 'neutral', label: 'Queued', Icon: CircleDashed },
    running: { tone: 'brass', label: 'Running', Icon: Loader2 },
    completed: { tone: 'ok', label: 'Completed', Icon: CheckCircle2 },
    failed: { tone: 'fail', label: 'Failed', Icon: XCircle },
  };
  const m = map[status];
  return (
    <Badge tone={m.tone}>
      <m.Icon size={12} aria-hidden="true" />
      {m.label}
    </Badge>
  );
}

export function ServiceBadge({ state }: { state: ServiceState }) {
  if (state === 'up') return <Badge tone="ok"><CheckCircle2 size={12} aria-hidden="true" />Reachable</Badge>;
  if (state === 'down') return <Badge tone="fail"><AlertTriangle size={12} aria-hidden="true" />Unreachable</Badge>;
  return <Badge><HelpCircle size={12} aria-hidden="true" />Unknown</Badge>;
}
