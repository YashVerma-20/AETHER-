import { motion } from 'framer-motion';
import { RotateCw } from 'lucide-react';
import type { AgentStep } from '../../types/domain';
import { fmtMs, roleLabel } from '../../utils/format';
import { AgentStatusBadge } from '../ui/Badge';

/** Latency bars are scaled to the slowest measured step. Unmeasured steps get a hatched bar. */
export function ExecutionTimeline({ steps }: { steps: AgentStep[] }) {
  const ordered = [...steps].sort((a, b) => a.order - b.order);
  const max = Math.max(1, ...ordered.map((s) => s.latencyMs ?? 0));
  return (
    <ol className="relative space-y-4 border-l hairline pl-5">
      {ordered.map((s, i) => (
        <motion.li key={s.role} initial={{ opacity: 0, x: -6 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: i * 0.06, duration: 0.26 }} className="relative">
          <span
            className={`absolute -left-[26px] top-1.5 h-2.5 w-2.5 rounded-full border ${s.status === 'completed' ? 'border-bone bg-bone' : s.status === 'running' ? 'border-brass bg-brass' : s.status === 'failed' ? 'border-status-fail bg-status-fail' : 'border-ink-500 bg-ink-900'}`}
            aria-hidden="true"
          />
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-sm text-bone">{roleLabel[s.role]}</span>
            <AgentStatusBadge status={s.status} />
            {s.attempts > 1 && (
              <span className="inline-flex items-center gap-1 text-2xs text-status-warn">
                <RotateCw size={11} aria-hidden="true" /> {s.attempts} attempts
              </span>
            )}
            <span className="num ml-auto text-2xs text-slateblue">{s.status === 'skipped' ? '' : fmtMs(s.latencyMs)}</span>
          </div>
          {s.status !== 'skipped' && (
            <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-white/[0.05]">
              {s.latencyMs === null ? (
                <div className="h-full w-full bg-[repeating-linear-gradient(135deg,transparent_0_5px,rgba(232,228,218,0.1)_5px_7px)]" aria-hidden="true" />
              ) : (
                <motion.div
                  className={`h-full rounded-full ${s.status === 'failed' ? 'bg-status-fail/70' : 'bg-slateblue'}`}
                  initial={{ width: 0 }}
                  animate={{ width: `${(s.latencyMs / max) * 100}%` }}
                  transition={{ duration: 0.6, delay: 0.1 + i * 0.06 }}
                />
              )}
            </div>
          )}
          {s.error && <p className="mt-1.5 text-2xs text-status-fail">{s.error}</p>}
        </motion.li>
      ))}
    </ol>
  );
}
