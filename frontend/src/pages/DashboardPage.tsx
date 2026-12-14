import { motion } from 'framer-motion';
import { Activity, CheckCircle2, Coins, Timer, XCircle } from 'lucide-react';
import { Link, useNavigate } from 'react-router-dom';
import { staggerContainer } from '../animations/motion';
import { GroupComparisonChart } from '../components/charts/GroupComparisonChart';
import { TrendChart } from '../components/charts/TrendChart';
import { UtilizationBars } from '../components/charts/UtilizationBars';
import { GroupBadge, RunStatusBadge, ServiceBadge } from '../components/ui/Badge';
import { Button } from '../components/ui/Button';
import { DataTable } from '../components/ui/DataTable';
import { DemoBadge } from '../components/ui/DemoBadge';
import { MetricCard } from '../components/ui/MetricCard';
import { PageHeader, Panel } from '../components/ui/Section';
import { EmptyState, ErrorState, QueryState, SkeletonBlock } from '../components/ui/States';
import { useDashboard, useHealth } from '../hooks/queries';
import type { ExecutionRun } from '../types/domain';
import { fmtInt, fmtMs, fmtRelative } from '../utils/format';

export default function DashboardPage() {
  const dash = useDashboard();
  const health = useHealth();
  const navigate = useNavigate();
  const d = dash.data?.data;
  const source = dash.data?.source ?? null;

  return (
    <div>
      <PageHeader
        title="Research overview"
        lede="Evaluate, remember, adapt, collaborate — and evaluate again. A summary of every run AETHER has recorded."
        actions={<Link to="/tasks/studio"><Button variant="primary">New task</Button></Link>}
      />

      <motion.div variants={staggerContainer} initial="initial" animate="animate" className="mb-4 grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-5">
        {dash.isLoading ? (
          Array.from({ length: 5 }, (_, i) => <div key={i} className="glass-panel rounded-card p-4"><SkeletonBlock rows={2} /></div>)
        ) : dash.error ? (
          <div className="glass-panel col-span-full rounded-card p-4"><ErrorState error={dash.error} onRetry={() => dash.refetch()} compact /></div>
        ) : d ? (
          <>
            <MetricCard label="Total executions" value={fmtInt(d.totalRuns)} icon={Activity} hint={source === 'demo' ? <DemoBadge /> : undefined} />
            <MetricCard label="Succeeded" value={fmtInt(d.succeeded)} icon={CheckCircle2} />
            <MetricCard label="Failed" value={fmtInt(d.failed)} icon={XCircle} />
            <MetricCard label="Mean latency" value={fmtMs(d.meanLatencyMs)} icon={Timer} />
            <MetricCard
              label="Tokens consumed"
              value={fmtInt(d.totalTokens)}
              icon={Coins}
              hint={d.tokenCompleteness !== 'complete' ? `Token telemetry ${d.tokenCompleteness}; total is a lower bound.` : undefined}
              emphasis
            />
          </>
        ) : null}
      </motion.div>

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-3">
        <Panel title="Group comparison" description="A fixed, B heuristic, C history-informed." level="data" source={source} className="xl:col-span-2">
          <QueryState isLoading={dash.isLoading} error={dash.error} data={d} onRetry={() => dash.refetch()} isEmpty={(x) => x.groups.length === 0}
            empty={<EmptyState title="No group results yet" body="Run tasks under conditions A, B and C to compare them." />}>
            {(x) => <GroupComparisonChart groups={x.groups} />}
          </QueryState>
        </Panel>

        <Panel title="System health" description="Live checks against the backend." level="panel">
          {health.isLoading ? <SkeletonBlock rows={3} /> : (
            <ul className="space-y-3">
              {health.data?.map((h) => (
                <li key={h.service} className="flex items-center justify-between gap-3">
                  <span className="text-sm text-bone">{h.service}</span>
                  <ServiceBadge state={h.status} />
                </li>
              ))}
              <li className="pt-2"><Link to="/system" className="text-[13px] text-brass hover:underline">Open diagnostics</Link></li>
            </ul>
          )}
        </Panel>

        <Panel title="Historical quality trend" description="Mean rubric quality per batch. Gaps mean no measurement." level="data" source={source} className="xl:col-span-2">
          <QueryState isLoading={dash.isLoading} error={dash.error} data={d} isEmpty={(x) => x.trend.length === 0}
            empty={<EmptyState title="No trend data yet" />}>
            {(x) => <TrendChart data={x.trend} />}
          </QueryState>
        </Panel>

        <Panel title="Agent utilisation" description="Invocations across all runs." source={source}>
          <QueryState isLoading={dash.isLoading} error={dash.error} data={d} isEmpty={(x) => x.agentUtilization.length === 0}>
            {(x) => <UtilizationBars items={x.agentUtilization} />}
          </QueryState>
        </Panel>

        <Panel title="Recent executions" level="data" source={source} className="xl:col-span-3">
          <QueryState isLoading={dash.isLoading} error={dash.error} data={d} isEmpty={(x) => x.recentRuns.length === 0}
            empty={<EmptyState title="No executions yet" body="Submit a task in Task studio to create the first run." />}>
            {(x) => (
              <DataTable<ExecutionRun>
                caption="Recent executions"
                rows={x.recentRuns}
                rowKey={(r) => r.runId}
                onRowClick={(r) => navigate(`/reports/${encodeURIComponent(r.runId)}`)}
                columns={[
                  { key: 'id', header: 'Run', cell: (r) => <span className="num text-bone">{r.runId}</span> },
                  { key: 'task', header: 'Task', cell: (r) => <span className="text-slateblue">{r.taskTitle}</span>, hideBelow: 'md' },
                  { key: 'group', header: 'Condition', cell: (r) => <GroupBadge group={r.group} /> },
                  { key: 'status', header: 'Status', cell: (r) => <RunStatusBadge status={r.status} /> },
                  { key: 'team', header: 'Team size', cell: (r) => <span className="num">{r.steps.filter((s) => s.status !== 'skipped').length}</span>, hideBelow: 'sm' },
                  { key: 'lat', header: 'Latency', cell: (r) => <span className="num text-slateblue">{fmtMs(r.totalLatencyMs)}</span>, hideBelow: 'lg' },
                  { key: 'succ', header: 'Task success', cell: (r) => <span className={r.evaluation?.taskSuccess == null ? 'text-muted' : 'text-bone'}>{r.evaluation?.taskSuccess == null ? 'Not evaluated' : r.evaluation.taskSuccess ? 'Succeeded' : 'Failed'}</span>, hideBelow: 'lg' },
                  { key: 'when', header: 'Started', cell: (r) => <span className="text-muted">{fmtRelative(r.createdAt)}</span>, hideBelow: 'md' },
                ]}
              />
            )}
          </QueryState>
        </Panel>
      </div>
    </div>
  );
}
