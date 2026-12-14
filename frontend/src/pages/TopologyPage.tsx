import { motion } from 'framer-motion';
import { Check, Radio, ShieldAlert, X } from 'lucide-react';
import { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { AgentDetail } from '../components/agents/AgentDetail';
import { RunPicker } from '../components/agents/RunPicker';
import { TopologyGraph } from '../components/agents/TopologyGraph';
import { Badge, GroupBadge } from '../components/ui/Badge';
import { Button } from '../components/ui/Button';
import { DemoBadge } from '../components/ui/DemoBadge';
import { Drawer } from '../components/ui/Drawer';
import { PageHeader, Panel } from '../components/ui/Section';
import { EmptyState, ErrorState, SkeletonBlock } from '../components/ui/States';
import { useResolvedRun } from '../hooks/queries';
import { useLiveExecution } from '../hooks/useLiveExecution';
import type { AgentRole } from '../types/domain';
import { roleLabel } from '../utils/format';

export default function TopologyPage() {
  const { runId } = useParams();
  const targetId = runId ? decodeURIComponent(runId) : undefined;
  const { run, source, isLoading, error, refetch } = useResolvedRun(targetId);
  const [selected, setSelected] = useState<AgentRole | null>(null);

  // Phase 8.4: Live Execution hook
  const { liveState, isLive, currentAgent } = useLiveExecution(targetId || run?.runId);
  const hasLiveState = Boolean(liveState && (liveState.isLive || liveState.events.length > 0));

  if (isLoading && !hasLiveState) return <div className="glass-panel rounded-panel p-6"><SkeletonBlock rows={6} /></div>;
  if (error && !hasLiveState) return <div className="glass-panel rounded-panel p-6"><ErrorState error={error} onRetry={() => refetch()} /></div>;
  if (!run && !hasLiveState) return <div className="glass-panel rounded-panel p-6"><EmptyState title="No run selected" action={<Link to="/tasks/studio"><Button variant="primary">Execute a task</Button></Link>} /></div>;

  const effectiveSteps = isLive && liveState && liveState.steps.length > 0 ? liveState.steps : (run?.steps ?? []);
  const effectiveHandoffs = isLive && liveState && liveState.handoffs.length > 0 ? liveState.handoffs : (run?.handoffs ?? []);

  const step = effectiveSteps.find((s) => s.role === selected) ?? null;
  const writerPresent = effectiveSteps.some((s) => s.role === 'writer' && s.status !== 'skipped');

  return (
    <div>
      <PageHeader title="Collaboration topology" lede="The team that actually ran, in order, with every recorded handoff." actions={<RunPicker basePath="/topology" current={run?.runId ?? targetId} />} />
      <div className="mb-4 flex flex-wrap items-center gap-2">
        {isLive && (
          <Badge tone="warn" className="animate-pulse">
            <Radio size={12} className="mr-1 inline-block" aria-hidden="true" />
            LIVE ORCHESTRATION
          </Badge>
        )}
        {run?.group && <GroupBadge group={run.group} />}
        {source === 'demo' && <DemoBadge />}
        <span className="num text-2xs text-muted">{run?.runId ?? targetId}</span>
      </div>

      <div className="grid grid-cols-1 gap-4">
        <Panel title="Selected topology" description="Only selected agents are drawn. Select a node for details." level="data">
          <TopologyGraph
            steps={effectiveSteps}
            handoffs={effectiveHandoffs}
            onSelect={setSelected}
            selected={selected}
            activeAgent={currentAgent}
          />
          {!writerPresent && !isLive && (
            <p className="mt-3 flex items-center gap-2 text-[13px] text-status-warn"><ShieldAlert size={15} aria-hidden="true" /> Writer was not recorded in this run, but every run requires a Writer. Check the backend payload.</p>
          )}
        </Panel>

        <Panel title="Handoffs" description="Payload validation per transition. Payload contents are summarised, never shown raw." level="data">
          {effectiveHandoffs.length === 0 ? (
            <EmptyState compact title="No handoffs recorded" body={isLive ? "Handoffs will appear here as agents transition context." : "A single-agent run has no transitions."} />
          ) : (
            <ol className="space-y-3">
              {effectiveHandoffs.map((h, i) => (
                <motion.li key={`${h.from}-${h.to}`} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.08 }}
                  className="flex flex-wrap items-center gap-3 rounded-card border hairline bg-black/20 p-3">
                  <span className="num text-2xs text-muted">{i + 1}</span>
                  <span className="text-sm text-bone">{roleLabel[h.from]}</span>
                  <svg width="36" height="8" aria-hidden="true"><line x1="0" y1="4" x2="30" y2="4" stroke={h.status === 'rejected' ? '#C97070' : '#8FA3B8'} strokeWidth="1.6" strokeDasharray={h.status === 'rejected' ? '3 3' : undefined} /><path d="M30 0 L36 4 L30 8z" fill={h.status === 'rejected' ? '#C97070' : '#8FA3B8'} /></svg>
                  <span className="text-sm text-bone">{roleLabel[h.to]}</span>
                  <Badge tone={h.status === 'accepted' ? 'ok' : h.status === 'rejected' ? 'fail' : 'neutral'}>
                    {h.status === 'accepted' ? <Check size={12} aria-hidden="true" /> : h.status === 'rejected' ? <X size={12} aria-hidden="true" /> : null}
                    {h.status === 'accepted' ? 'Accepted' : h.status === 'rejected' ? 'Rejected' : 'Pending'}
                  </Badge>
                  <span className="text-2xs text-muted">{h.validated === null ? 'Validation not reported' : h.validated ? 'Payload validated' : 'Payload failed validation'}</span>
                  {h.payloadSummary && <span className="w-full text-[13px] text-slateblue sm:ml-auto sm:w-auto">{h.payloadSummary}</span>}
                </motion.li>
              ))}
            </ol>
          )}
        </Panel>

        <Panel title="Intermediate deliverables" level="data">
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
            {effectiveSteps.filter((s) => s.status !== 'skipped').map((s) => (
              <button key={s.role} onClick={() => setSelected(s.role)} className="rounded-card border hairline bg-black/20 p-4 text-left transition-colors hover:border-[color:var(--line-strong)]">
                <div className="text-sm text-bone">{roleLabel[s.role]}</div>
                <p className="mt-1 line-clamp-2 text-[13px] text-muted">{s.output ?? 'No output recorded.'}</p>
              </button>
            ))}
          </div>
        </Panel>
      </div>

      <Drawer open={step !== null} onClose={() => setSelected(null)} title="Agent detail">
        {step && <AgentDetail step={step} />}
      </Drawer>
    </div>
  );
}
