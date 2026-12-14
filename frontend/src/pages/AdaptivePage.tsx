import { motion } from 'framer-motion';
import { Database, Snowflake, Layers } from 'lucide-react';
import { useState } from 'react';
import { Link } from 'react-router-dom';
import { staggerContainer } from '../animations/motion';
import { agentIcon } from '../components/agents/agentMeta';
import { GroupComparisonChart } from '../components/charts/GroupComparisonChart';
import { ParetoChart } from '../components/charts/ParetoChart';
import { PosteriorChart } from '../components/charts/PosteriorChart';
import { GroupBadge } from '../components/ui/Badge';
import { MetricCard } from '../components/ui/MetricCard';
import { PageHeader, Panel } from '../components/ui/Section';
import { Tabs } from '../components/ui/Tabs';
import { EmptyState, ErrorState, QueryState, SkeletonBlock } from '../components/ui/States';
import { useAdaptive } from '../hooks/queries';
import { AGENT_ROLES, type AgentRole } from '../types/domain';
import { fmtInt, fmtRelative, roleLabel } from '../utils/format';
import { betaMean } from '../utils/stats';

const conditions = [
  { g: 'A' as const, title: 'Fixed', body: 'Always all four agents in a fixed order. Serves as the baseline.', uses: 'No selection' },
  { g: 'B' as const, title: 'Deterministic heuristic', body: 'Selects from task requirements and constraints using fixed rules.', uses: 'History-independent' },
  { g: 'C' as const, title: 'History-informed adaptive', body: 'Samples from per-agent posteriors built on eligible calibration evidence, then applies constraints.', uses: 'Eligible calibration history only' },
];

export default function AdaptivePage() {
  const q = useAdaptive();
  const d = q.data?.data;
  const source = q.data?.source ?? null;
  const [role, setRole] = useState<AgentRole>('researcher');

  return (
    <div>
      <PageHeader title="Adaptive intelligence" lede="How each condition chooses its team, and the evidence behind Group C’s choices." />

      <motion.div variants={staggerContainer} initial="initial" animate="animate" className="mb-4 grid grid-cols-1 gap-3 md:grid-cols-3">
        {conditions.map((c) => (
          <motion.div key={c.g} variants={{ initial: { opacity: 0, y: 10 }, animate: { opacity: 1, y: 0 } }}
            className={`glass-panel rounded-card p-5 ${c.g === 'C' ? 'border-brass/30' : ''}`}>
            <GroupBadge group={c.g} />
            <h3 className="mt-3 font-serif text-xl text-bone">{c.title}</h3>
            <p className="mt-1 text-[13px] leading-relaxed text-slateblue">{c.body}</p>
            <p className={`mt-3 text-2xs ${c.g === 'C' ? 'text-brass' : 'text-muted'}`}>{c.uses}</p>
          </motion.div>
        ))}
      </motion.div>

      {q.isLoading ? (
        <div className="glass-panel rounded-panel p-6"><SkeletonBlock rows={6} /></div>
      ) : q.error ? (
        <div className="glass-panel rounded-panel p-6"><ErrorState error={q.error} onRetry={() => q.refetch()} /></div>
      ) : !d ? (
        <EmptyState title="No adaptive data" />
      ) : (
        <div className="grid grid-cols-1 gap-4 xl:grid-cols-3">
          <motion.div variants={staggerContainer} initial="initial" animate="animate" className="grid grid-cols-1 gap-3 sm:grid-cols-3 xl:col-span-3">
            <MetricCard label="Cold start" value={d.coldStart === null ? 'Not reported' : d.coldStart ? 'Yes' : 'No'} icon={Snowflake} hint={d.coldStart ? 'Too little eligible evidence; Group C falls back to its cold-start policy.' : undefined} />
            <MetricCard label="Eligible evidence" value={fmtInt(d.eligibleEvidence)} icon={Database} hint="Calibration records only." emphasis />
            <MetricCard label="Latest snapshot" value={d.latestSnapshotId ?? 'None'} icon={Layers} />
          </motion.div>

          <Panel title="Posterior success probability" description="Beta posterior per agent with the Thompson sample drawn for the latest decision." level="data" source={source} className="xl:col-span-2"
            actions={<Tabs items={AGENT_ROLES.map((r) => ({ key: r, label: roleLabel[r] }))} value={role} onChange={setRole} className="hidden md:inline-flex" />}>
            <div className="mb-3 md:hidden">
              <Tabs items={AGENT_ROLES.map((r) => ({ key: r, label: roleLabel[r].slice(0, 4) }))} value={role} onChange={setRole} />
            </div>
            {(() => {
              const p = d.posteriors.find((x) => x.role === role);
              if (!p) return <EmptyState compact title={`No posterior for ${roleLabel[role]}`} body="This agent has no eligible evidence yet." />;
              return (
                <>
                  <PosteriorChart posterior={p} />
                  <div className="mt-3 flex flex-wrap gap-x-6 gap-y-1 text-2xs text-slateblue">
                    <span>α = <span className="num text-bone">{p.alpha}</span></span>
                    <span>β = <span className="num text-bone">{p.beta}</span></span>
                    <span>Mean = <span className="num text-bone">{betaMean(p.alpha, p.beta).toFixed(3)}</span></span>
                    <span>Thompson sample = <span className="num text-brass">{p.thompsonSample === null ? 'Not reported' : p.thompsonSample.toFixed(3)}</span></span>
                  </div>
                </>
              );
            })()}
          </Panel>

          <Panel title="Thompson draws" description="Latest sample per agent." level="data" source={source}>
            <ul className="space-y-3">
              {d.posteriors.map((p) => {
                const Icon = agentIcon[p.role];
                return (
                  <li key={p.role} className="flex items-center gap-3">
                    <Icon size={16} className="text-slateblue" aria-hidden="true" />
                    <span className="w-20 text-[13px] text-bone">{roleLabel[p.role]}</span>
                    <div className="relative h-1.5 flex-1 rounded-full bg-white/[0.06]">
                      <div className="absolute inset-y-0 left-0 rounded-full bg-slateblue/40" style={{ width: `${betaMean(p.alpha, p.beta) * 100}%` }} />
                      {p.thompsonSample !== null && <span className="absolute -top-1 h-3.5 w-[3px] rounded bg-brass" style={{ left: `calc(${p.thompsonSample * 100}% - 1.5px)` }} />}
                    </div>
                    <span className="num w-12 text-right text-2xs text-bone">{p.thompsonSample === null ? '—' : p.thompsonSample.toFixed(2)}</span>
                  </li>
                );
              })}
            </ul>
            <p className="mt-4 text-2xs text-muted">Bar = posterior mean. Brass tick = sample drawn.</p>
          </Panel>

          <Panel title="Quality–latency trade-off" description="Each point is a run. The frontier marks non-dominated runs." level="data" source={source} className="xl:col-span-2">
            {d.pareto.length === 0 ? <EmptyState compact title="No runs to plot yet" /> : <ParetoChart points={d.pareto} />}
          </Panel>

          <Panel title="Condition outcomes" level="data" source={source}>
            <QueryState isLoading={false} error={null} data={d.groups} isEmpty={(g) => g.length === 0}>
              {(g) => <GroupComparisonChart groups={g} height={200} />}
            </QueryState>
          </Panel>

          <Panel title="Selection timeline" description="Most recent team decisions." level="data" source={source} className="xl:col-span-3">
            {d.decisions.length === 0 ? (
              <EmptyState compact title="No selection decisions recorded" />
            ) : (
              <ol className="relative space-y-4 border-l hairline pl-5">
                {d.decisions.map((dec, i) => (
                  <motion.li key={dec.decisionId} initial={{ opacity: 0, x: -6 }} whileInView={{ opacity: 1, x: 0 }} viewport={{ once: true }} transition={{ delay: i * 0.06 }} className="relative">
                    <span className={`absolute -left-[26px] top-1.5 h-2.5 w-2.5 rounded-full ${dec.group === 'C' ? 'bg-brass' : 'bg-slateblue'}`} aria-hidden="true" />
                    <div className="flex flex-wrap items-center gap-2">
                      <GroupBadge group={dec.group} />
                      <Link to={`/reports/${encodeURIComponent(dec.runId)}`} className="num text-[13px] text-bone hover:text-brass">{dec.runId}</Link>
                      <span className="text-2xs text-muted">{fmtRelative(dec.at)}</span>
                    </div>
                    <div className="mt-1.5 flex flex-wrap items-center gap-1.5 text-[13px] text-slateblue">
                      {dec.selected.map((r, j) => (
                        <span key={r} className="inline-flex items-center gap-1.5">{j > 0 && <span className="text-ink-500">→</span>}<span className="text-bone">{roleLabel[r]}</span></span>
                      ))}
                    </div>
                    <p className="mt-1 text-2xs text-muted">{dec.summary}</p>
                  </motion.li>
                ))}
              </ol>
            )}
          </Panel>
        </div>
      )}
    </div>
  );
}
