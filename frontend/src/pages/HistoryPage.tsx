import { motion } from 'framer-motion';
import { Lock, ShieldCheck } from 'lucide-react';
import { staggerContainer } from '../animations/motion';
import { Heatmap } from '../components/charts/Heatmap';
import { TrendChart } from '../components/charts/TrendChart';
import { Badge } from '../components/ui/Badge';
import { DataTable } from '../components/ui/DataTable';
import { MetricCard } from '../components/ui/MetricCard';
import { PageHeader, Panel } from '../components/ui/Section';
import { EmptyState, ErrorState, SkeletonBlock } from '../components/ui/States';
import { useHistory } from '../hooks/queries';
import type { AgentHistory, HistorySnapshot } from '../types/domain';
import { fmtInt, fmtMs, fmtPct, fmtScore, fmtTime, roleLabel } from '../utils/format';

export default function HistoryPage() {
  const q = useHistory();
  const d = q.data?.data;
  const source = q.data?.source ?? null;

  if (q.isLoading) return <div className="glass-panel rounded-panel p-6"><SkeletonBlock rows={8} /></div>;
  if (q.error) return <div className="glass-panel rounded-panel p-6"><ErrorState error={q.error} onRetry={() => q.refetch()} /></div>;
  if (!d) return <EmptyState title="No historical data" />;

  const eligible = d.agents.reduce((n, a) => n + a.eligibleSamples, 0);
  const heldOut = d.agents.reduce((n, a) => n + a.heldOutSamples, 0);
  const leaking = d.snapshots.filter((s) => s.kind === 'held_out' && s.contributesToLearning);

  return (
    <div>
      <PageHeader title="Historical performance" lede="The evidence Group C learns from. Calibration records are eligible; held-out records are kept apart and only reported." />

      {leaking.length > 0 && (
        <div role="alert" className="mb-4 rounded-card border border-status-fail/40 bg-status-fail/10 p-4 text-sm text-status-fail">
          Integrity warning: {leaking.map((s) => s.snapshotId).join(', ')} is a held-out snapshot marked as contributing to learning. Check the backend.
        </div>
      )}

      <motion.div variants={staggerContainer} initial="initial" animate="animate" className="mb-4 grid grid-cols-1 gap-3 sm:grid-cols-3">
        <MetricCard label="Eligible calibration samples" value={fmtInt(eligible)} icon={ShieldCheck} emphasis />
        <MetricCard label="Held-out samples (not learned from)" value={fmtInt(heldOut)} icon={Lock} />
        <MetricCard
          label="Repetition barrier"
          value={d.repetitionBarrier.status === 'met' ? 'Met' : d.repetitionBarrier.status === 'not_met' ? 'Not met' : 'Not reported'}
          hint={d.repetitionBarrier.detail ?? undefined}
        />
      </motion.div>

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
        <Panel title="Snapshot progression" description="Calibration snapshots feed learning. The held-out snapshot is evaluation-only." level="data" source={source} className="xl:col-span-2">
          {d.snapshots.length === 0 ? <EmptyState compact title="No snapshots yet" /> : (
            <div className="scroll-x">
              <ol className="flex min-w-[560px] items-stretch gap-3">
                {d.snapshots.map((s: HistorySnapshot, i) => (
                  <motion.li key={s.snapshotId} initial={{ opacity: 0, y: 8 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true }} transition={{ delay: i * 0.08 }}
                    className={`flex-1 rounded-card border p-4 ${s.kind === 'held_out' ? 'border-dashed border-slateblue/40 bg-black/30' : 'hairline bg-black/20'}`}>
                    <div className="flex items-center justify-between gap-2">
                      <span className="num text-[13px] text-bone">{s.snapshotId}</span>
                      {s.kind === 'held_out' ? <Badge tone="slate"><Lock size={11} aria-hidden="true" />Held-out</Badge> : <Badge tone="bone">Calibration</Badge>}
                    </div>
                    <div className="mt-3 text-2xs text-muted">{fmtTime(s.createdAt)}</div>
                    <div className="num mt-1 text-sm text-slateblue">{s.taskCount} tasks</div>
                    <div className={`mt-2 text-2xs ${s.contributesToLearning ? 'text-brass' : 'text-muted'}`}>
                      {s.contributesToLearning ? 'Contributes to historical learning' : 'Excluded from learning'}
                    </div>
                  </motion.li>
                ))}
              </ol>
            </div>
          )}
          <p className="mt-3 text-2xs text-muted">Methodology split: 40 calibration tasks, 20 held-out tasks.</p>
        </Panel>

        <Panel title="Agent records" level="data" source={source} className="xl:col-span-2">
          <DataTable<AgentHistory>
            caption="Historical agent performance"
            rows={d.agents}
            rowKey={(a) => a.role}
            columns={[
              { key: 'role', header: 'Agent', cell: (a) => <span className="text-bone">{roleLabel[a.role]}</span> },
              { key: 'elig', header: 'Eligible samples', cell: (a) => <span className="num text-brass">{a.eligibleSamples}</span> },
              { key: 'ho', header: 'Held-out', cell: (a) => <span className="num text-slateblue">{a.heldOutSamples}</span>, hideBelow: 'sm' },
              { key: 'rel', header: 'Reliability', cell: (a) => <span className="num">{fmtPct(a.successes + a.failures ? a.successes / (a.successes + a.failures) : null)}</span> },
              { key: 'q', header: 'Mean quality', cell: (a) => <span className={a.meanQuality === null ? 'text-muted' : 'num'}>{fmtScore(a.meanQuality)}</span>, hideBelow: 'md' },
              { key: 'lat', header: 'Mean latency', cell: (a) => <span className={a.meanLatencyMs === null ? 'text-muted' : 'num'}>{fmtMs(a.meanLatencyMs)}</span>, hideBelow: 'lg' },
              { key: 'tok', header: 'Mean tokens', cell: (a) => <span className={a.meanTokens === null ? 'text-muted' : 'num'}>{fmtInt(a.meanTokens)}</span>, hideBelow: 'lg' },
            ]}
          />
          <p className="mt-3 text-2xs text-muted">Reliability = successes ÷ (successes + failures) over eligible calibration samples.</p>
        </Panel>

        <Panel title="Quality trend by condition" level="data" source={source}>
          {d.trend.length === 0 ? <EmptyState compact title="No trend yet" /> : <TrendChart data={d.trend} height={240} />}
        </Panel>

        <Panel title="Quality by agent and domain" description="Eligible calibration samples only. Hatched cells have no samples." level="data" source={source}>
          {d.heatmap.length === 0 ? <EmptyState compact title="No heatmap data" /> : <Heatmap cells={d.heatmap} />}
        </Panel>
      </div>
    </div>
  );
}
