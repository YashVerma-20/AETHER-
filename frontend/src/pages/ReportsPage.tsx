import { Download, FileJson, FileText } from 'lucide-react';
import { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ExecutionTimeline } from '../components/agents/ExecutionTimeline';
import { RunPicker } from '../components/agents/RunPicker';
import { ScoreBars } from '../components/charts/ScoreBars';
import { MarkdownView } from '../components/report/MarkdownView';
import { GroupBadge, RunStatusBadge } from '../components/ui/Badge';
import { Button } from '../components/ui/Button';
import { DemoBadge } from '../components/ui/DemoBadge';
import { KeyValue } from '../components/ui/KeyValue';
import { PageHeader, Panel } from '../components/ui/Section';
import { EmptyState, ErrorState, SkeletonBlock } from '../components/ui/States';
import { Tabs } from '../components/ui/Tabs';
import { useResolvedRun } from '../hooks/queries';
import { download, runToJson, runToMarkdown } from '../utils/export';
import { fmtInt, fmtMs, fmtTime, roleLabel } from '../utils/format';

type View = 'deliverable' | 'trace' | 'raw';

export default function ReportsPage() {
  const { runId } = useParams();
  const { run, source, isLoading, error, refetch } = useResolvedRun(runId ? decodeURIComponent(runId) : undefined);
  const [view, setView] = useState<View>('deliverable');

  if (isLoading) return <div className="glass-panel rounded-panel p-6"><SkeletonBlock rows={8} /></div>;
  if (error) return <div className="glass-panel rounded-panel p-6"><ErrorState error={error} onRetry={() => refetch()} /></div>;
  if (!run) return <div className="glass-panel rounded-panel p-6"><EmptyState title="No report available" action={<Link to="/tasks/studio"><Button variant="primary">Execute a task</Button></Link>} /></div>;

  const isDemo = source === 'demo';
  const tokenSum = run.steps.reduce<{ known: number; missing: number }>(
    (acc, s) => {
      if (s.status === 'skipped') return acc;
      [s.tokensIn, s.tokensOut].forEach((t) => (t === null ? acc.missing++ : (acc.known += t)));
      return acc;
    },
    { known: 0, missing: 0 },
  );
  const failures = run.steps.filter((s) => s.attempts > 1 || s.status === 'failed');

  return (
    <div>
      <PageHeader
        title="Execution report"
        lede={run.taskTitle}
        actions={
          <>
            <RunPicker basePath="/reports" current={run.runId} />
            <Button size="sm" icon={FileText} onClick={() => download(`${run.runId}.md`, runToMarkdown(run, isDemo), 'text/markdown')}>Markdown</Button>
            <Button size="sm" icon={FileJson} onClick={() => download(`${run.runId}.json`, runToJson(run, isDemo), 'application/json')}>JSON</Button>
          </>
        }
      />
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <RunStatusBadge status={run.status} />
        <GroupBadge group={run.group} />
        {isDemo && <DemoBadge />}
      </div>

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
        <Panel title="Report" level="data" actions={<Tabs<View> items={[{ key: 'deliverable', label: 'Deliverable' }, { key: 'trace', label: 'Decision trace' }, { key: 'raw', label: 'Raw' }]} value={view} onChange={setView} />}>
          {view === 'deliverable' &&
            (run.deliverable ? <MarkdownView source={run.deliverable} /> : <EmptyState compact title="No final deliverable" body={run.status === 'failed' ? 'The run failed before the Writer produced output.' : 'The backend did not return a deliverable.'} />)}
          {view === 'trace' && (
            <div className="space-y-5">
              <div>
                <h3 className="mb-1 text-[13px] text-slateblue">Selection rationale</h3>
                <p className="text-sm text-bone">{run.rationale?.summary ?? 'No rationale recorded.'}</p>
              </div>
              {run.rationale && run.rationale.candidates.length > 0 && (
                <ul className="space-y-2">
                  {run.rationale.candidates.map((c) => (
                    <li key={c.role} className="flex flex-wrap gap-2 rounded-card border hairline bg-black/20 p-3 text-[13px]">
                      <span className={c.selected ? 'text-brass' : 'text-muted'}>{c.selected ? 'Selected' : 'Not selected'}</span>
                      <span className="text-bone">{roleLabel[c.role]}</span>
                      <span className="w-full text-slateblue sm:w-auto">{c.reason}</span>
                    </li>
                  ))}
                </ul>
              )}
              <KeyValue items={[
                { k: 'Cold start', v: run.rationale?.coldStart === null || !run.rationale ? 'Not reported' : run.rationale.coldStart ? 'Yes' : 'No' },
                { k: 'Evidence records', v: fmtInt(run.rationale?.evidenceCount ?? null) },
                { k: 'Snapshot', v: run.rationale?.snapshotId ?? 'None' },
              ]} />
            </div>
          )}
          {view === 'raw' && (
            <pre className="max-h-[520px] overflow-auto whitespace-pre-wrap font-mono text-2xs text-bone/80">{runToJson(run, isDemo)}</pre>
          )}
        </Panel>

        <div className="space-y-4">
          <Panel title="Summary" level="data">
            <KeyValue items={[
              { k: 'Run', v: run.runId },
              { k: 'Task', v: run.taskId ?? 'Custom' },
              { k: 'Started', v: fmtTime(run.createdAt) },
              { k: 'Finished', v: fmtTime(run.completedAt) },
              { k: 'Total latency', v: fmtMs(run.totalLatencyMs) },
              { k: 'Total tokens', v: fmtInt(run.totalTokens) },
            ]} />
          </Panel>
          <Panel title="Token accounting" level="data">
            <p className="text-sm text-bone"><span className="num">{fmtInt(tokenSum.known)}</span> tokens reported across agents</p>
            <p className="mt-1 text-2xs text-muted">{tokenSum.missing === 0 ? 'Every agent reported input and output tokens.' : `${tokenSum.missing} token measurements were not reported, so this is a lower bound.`}</p>
          </Panel>
          <Panel title="Agent timeline" level="data"><ExecutionTimeline steps={run.steps} /></Panel>
          <Panel title="Evaluation" level="data">
            {run.evaluation && run.evaluation.status === 'evaluated' ? <ScoreBars scores={run.evaluation.scores} /> : <EmptyState compact title="Not evaluated" />}
          </Panel>
          <Panel title="Retries and failures" level="data">
            {failures.length === 0 ? <p className="text-[13px] text-muted">No retries or failures recorded.</p> : (
              <ul className="space-y-2 text-[13px]">
                {failures.map((s) => (
                  <li key={s.role} className="rounded-card border hairline bg-black/20 p-3">
                    <span className="text-bone">{roleLabel[s.role]}</span> <span className="text-slateblue">· {s.attempts} attempts · {s.status}</span>
                    {s.error && <p className="mt-1 text-2xs text-status-fail">{s.error}</p>}
                  </li>
                ))}
              </ul>
            )}
          </Panel>
          <Button variant="ghost" icon={Download} size="sm" onClick={() => download(`${run.runId}.md`, runToMarkdown(run, isDemo), 'text/markdown')}>Download report</Button>
        </div>
      </div>
    </div>
  );
}
