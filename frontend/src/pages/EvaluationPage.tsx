import { motion } from 'framer-motion';
import { CheckCircle2, CircleHelp, Coins, Gauge, Timer, XCircle } from 'lucide-react';
import { Link, useParams } from 'react-router-dom';
import { staggerContainer } from '../animations/motion';
import { RunPicker } from '../components/agents/RunPicker';
import { ScoreBars } from '../components/charts/ScoreBars';
import { Badge, GroupBadge } from '../components/ui/Badge';
import { Button } from '../components/ui/Button';
import { DemoBadge } from '../components/ui/DemoBadge';
import { MetricCard } from '../components/ui/MetricCard';
import { PageHeader, Panel } from '../components/ui/Section';
import { EmptyState, ErrorState, SkeletonBlock } from '../components/ui/States';
import { useResolvedRun } from '../hooks/queries';
import { fmtInt, fmtMs, roleLabel } from '../utils/format';

export default function EvaluationPage() {
  const { runId } = useParams();
  const { run, source, isLoading, error, refetch } = useResolvedRun(runId ? decodeURIComponent(runId) : undefined);

  if (isLoading) return <div className="glass-panel rounded-panel p-6"><SkeletonBlock rows={6} /></div>;
  if (error) return <div className="glass-panel rounded-panel p-6"><ErrorState error={error} onRetry={() => refetch()} /></div>;
  if (!run) return <div className="glass-panel rounded-panel p-6"><EmptyState title="No run selected" action={<Link to="/tasks/studio"><Button variant="primary">Execute a task</Button></Link>} /></div>;

  const e = run.evaluation;
  const tokenTone = e?.tokenCompleteness === 'complete' ? 'ok' : e?.tokenCompleteness === 'partial' ? 'warn' : 'fail';

  return (
    <div>
      <PageHeader title="Evaluation center" lede="Scores follow the frozen research rubric. No weighting or aggregation is applied in the interface." actions={<RunPicker basePath="/evaluation" current={run.runId} />} />
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <GroupBadge group={run.group} />
        {source === 'demo' && <DemoBadge />}
        <span className="num text-2xs text-muted">{run.runId} · {run.taskTitle}</span>
      </div>

      {!e || e.status === 'missing' ? (
        <div className="glass-panel rounded-panel p-6">
          <EmptyState icon={CircleHelp} title="This run has no evaluation" body={e?.notes ?? 'The backend did not return evaluation results for this run.'} />
        </div>
      ) : (
        <>
          <motion.div variants={staggerContainer} initial="initial" animate="animate" className="mb-4 grid grid-cols-2 gap-3 lg:grid-cols-4">
            <MetricCard
              label="Task success"
              value={e.taskSuccess === null ? 'Not evaluated' : e.taskSuccess ? 'Succeeded' : 'Failed'}
              icon={e.taskSuccess ? CheckCircle2 : XCircle}
              emphasis={e.taskSuccess === true}
            />
            <MetricCard label="Constraints" value={e.constraintsMet === null ? 'Not checked' : e.constraintsMet ? 'All met' : 'Violated'} icon={Gauge} />
            <MetricCard label="Latency" value={fmtMs(run.totalLatencyMs)} icon={Timer} />
            <MetricCard label="Tokens" value={fmtInt(run.totalTokens)} icon={Coins} hint={e.tokenCompleteness !== 'complete' ? 'Lower bound: some agents did not report tokens.' : undefined} />
          </motion.div>

          <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
            <Panel title="Rubric scores" description={e.status === 'pending' ? 'Evaluation pending.' : 'Each dimension on a 0–1 scale.'} level="data">
              {e.status === 'pending' ? <EmptyState compact title="Evaluation has not finished" /> : <ScoreBars scores={e.scores} />}
            </Panel>

            <Panel title="Measurement completeness" description="What was and was not measured for this run." level="data">
              <div className="mb-4 flex items-center gap-2">
                <span className="text-[13px] text-slateblue">Token telemetry</span>
                <Badge tone={tokenTone}>{e.tokenCompleteness === 'complete' ? 'Complete' : e.tokenCompleteness === 'partial' ? 'Partial' : 'Missing'}</Badge>
              </div>
              <ul className="divide-y divide-white/[0.05] text-[13px]">
                {run.steps.filter((s) => s.status !== 'skipped').map((s) => (
                  <li key={s.role} className="grid grid-cols-[1fr_auto_auto_auto] items-center gap-3 py-2">
                    <span className="text-bone">{roleLabel[s.role]}</span>
                    <span className={s.latencyMs === null ? 'text-muted' : 'num text-slateblue'}>{fmtMs(s.latencyMs)}</span>
                    <span className={s.tokensIn === null ? 'text-muted' : 'num text-slateblue'}>in {fmtInt(s.tokensIn)}</span>
                    <span className={s.tokensOut === null ? 'text-muted' : 'num text-slateblue'}>out {fmtInt(s.tokensOut)}</span>
                  </li>
                ))}
              </ul>
              {e.notes && <p className="mt-4 rounded-card border hairline bg-black/20 p-3 text-2xs text-slateblue">{e.notes}</p>}
            </Panel>
          </div>
        </>
      )}
    </div>
  );
}
