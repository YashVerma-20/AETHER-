import { motion } from 'framer-motion';
import {
  AlertCircle,
  Check,
  Coins,
  Copy,
  Info,
  Radio,
  RotateCw,
  Sparkles,
  Timer,
  Users,
} from 'lucide-react';
import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { staggerContainer } from '../animations/motion';
import { AgentDetail } from '../components/agents/AgentDetail';
import { ExecutionTimeline } from '../components/agents/ExecutionTimeline';
import { RunPicker } from '../components/agents/RunPicker';
import { TopologyGraph } from '../components/agents/TopologyGraph';
import { MarkdownView } from '../components/report/MarkdownView';
import { Badge, GroupBadge, RunStatusBadge } from '../components/ui/Badge';
import { Button } from '../components/ui/Button';
import { DemoBadge } from '../components/ui/DemoBadge';
import { Drawer } from '../components/ui/Drawer';
import { MetricCard } from '../components/ui/MetricCard';
import { PageHeader, Panel } from '../components/ui/Section';
import { EmptyState, ErrorState, SkeletonBlock } from '../components/ui/States';
import { useResolvedRun } from '../hooks/queries';
import { useLiveExecution } from '../hooks/useLiveExecution';
import type { AgentRole } from '../types/domain';
import { fmtInt, fmtMs, fmtTime } from '../utils/format';

export default function ExecutionMonitorPage() {
  const { runId } = useParams();
  const targetId = runId ? decodeURIComponent(runId) : undefined;
  const { run, source, isLoading, error, refetch } = useResolvedRun(targetId);
  const [selected, setSelected] = useState<AgentRole | null>(null);
  const [copied, setCopied] = useState(false);

  // Phase 8.4: Live Execution SSE Stream
  const { liveState, isLive, currentAgent, events } = useLiveExecution(targetId || run?.runId);
  const hasLiveState = Boolean(
    liveState && (liveState.events.length > 0 || liveState.isConnected || (liveState.steps.length > 0 && liveState.steps.some((s) => s.status !== 'pending')))
  );

  if (isLoading && !hasLiveState) return <div className="glass-panel rounded-panel p-6"><SkeletonBlock rows={6} /></div>;
  if (error && !hasLiveState)
    return (
      <div className="glass-panel rounded-panel p-6">
        <ErrorState error={error} onRetry={() => refetch()} />
        <div className="mt-4 flex justify-center">
          <Link to="/tasks/studio">
            <Button variant="ghost">Return to Task Studio</Button>
          </Link>
        </div>
      </div>
    );
  if (!run && !hasLiveState)
    return (
      <div className="glass-panel rounded-panel p-6">
        <EmptyState title="No execution to monitor" body="Execute a task to see its agent sequence here." action={<Link to="/tasks/studio"><Button variant="primary">Open Task studio</Button></Link>} />
      </div>
    );

  // Active steps and handoffs: prioritize live stream state if active
  const isTerminalRun = run?.status === 'completed' || run?.status === 'failed';
  const isLiveTerminal = liveState?.status === 'completed' || liveState?.status === 'failed';

  const effectiveSteps = (liveState && liveState.steps.length > 0)
    ? liveState.steps
    : (run?.steps && run.steps.length > 0 ? run.steps : []);

  const effectiveHandoffs = (liveState && liveState.handoffs.length > 0)
    ? liveState.handoffs
    : (run?.handoffs && run.handoffs.length > 0 ? run.handoffs : []);

  const rawStatus = isTerminalRun
    ? run!.status
    : isLiveTerminal
    ? liveState!.status
    : isLive && liveState && liveState.status !== 'pending'
    ? liveState.status
    : (run?.status ?? ((liveState?.status as string) === 'pending' ? 'queued' : (liveState?.status ?? 'queued')));
  const effectiveStatus = rawStatus === 'pending' ? 'queued' : rawStatus;

  const effectiveLatency = isTerminalRun && run?.totalLatencyMs != null
    ? run.totalLatencyMs
    : (liveState?.totalLatencyMs ?? run?.totalLatencyMs ?? null);

  const effectiveTokens = isTerminalRun && run?.totalTokens != null
    ? run.totalTokens
    : (liveState?.totalTokens ?? run?.totalTokens ?? null);

  const effectiveAnswer = liveState?.finalAnswer ?? liveState?.deliverable ?? run?.finalAnswer ?? run?.deliverable ?? null;
  const effectiveError = liveState?.error ?? run?.logs?.find((l) => l.level === 'error')?.message ?? null;

  // When live execution finishes, synchronize with backend database record
  useEffect(() => {
    if (isLiveTerminal && targetId) {
      refetch();
    }
  }, [isLiveTerminal, targetId, refetch]);

  const handleCopy = () => {
    if (!effectiveAnswer) return;
    navigator.clipboard.writeText(effectiveAnswer);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const step = effectiveSteps.find((s) => s.role === selected) ?? null;
  const retries = effectiveSteps.reduce((n, s) => n + Math.max(0, s.attempts - 1), 0);
  const team = effectiveSteps.filter((s) => s.status !== 'skipped').length;
  const currentRunning = currentAgent || effectiveSteps.find((s) => s.status === 'running' || s.status === 'retrying')?.role;

  return (
    <div>
      <PageHeader
        title="Execution monitor"
        lede={run?.taskTitle ?? (isLive && !isTerminalRun ? 'Live agent execution in progress' : 'Task Execution')}
        actions={<RunPicker basePath="/execution" current={run?.runId ?? targetId} />}
      />
      <div className="mb-4 flex flex-wrap items-center gap-2">
        {isLive && !isTerminalRun ? (
          <Badge tone="warn" className="animate-pulse">
            <Radio size={12} className="mr-1 inline-block" aria-hidden="true" />
            LIVE STREAMING
          </Badge>
        ) : (
          <RunStatusBadge status={effectiveStatus} />
        )}
        {run?.group && <GroupBadge group={run.group} />}
        {source === 'demo' && <DemoBadge />}
        <span className="num text-2xs text-muted">
          {(run?.runId ?? targetId)} · started {fmtTime(run?.createdAt ?? liveState?.startedAt ?? new Date().toISOString())}
        </span>
      </div>

      {/* Primary Final Answer Section */}
      <div className="mb-6">
        {effectiveStatus === 'completed' ? (
          effectiveAnswer ? (
            <div className="glass-panel rounded-panel p-6 border hairline border-brass/30 shadow-lg">
              <div className="mb-4 flex flex-wrap items-center justify-between gap-3 border-b hairline border-line pb-3">
                <div className="flex items-center gap-2.5">
                  <div className="flex h-8 w-8 items-center justify-center rounded-md bg-brass/20 text-brass">
                    <Sparkles size={18} />
                  </div>
                  <div>
                    <h2 className="text-lg font-semibold text-bone tracking-wide flex items-center gap-2">
                      Final Answer
                      <Badge tone="ok" className="text-2xs font-normal">
                        Reviewed &amp; Verified
                      </Badge>
                    </h2>
                    <p className="text-xs text-slateblue">
                      Consolidated multi-agent deliverable produced by Writer and verified by Reviewer
                    </p>
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <Button
                    size="sm"
                    variant={copied ? 'primary' : 'secondary'}
                    icon={copied ? Check : Copy}
                    onClick={handleCopy}
                    className="text-xs"
                  >
                    {copied ? 'Copied to clipboard' : 'Copy answer'}
                  </Button>
                </div>
              </div>
              <div className="prose prose-invert max-w-none text-sm text-bone/90 leading-relaxed max-h-[650px] overflow-y-auto pr-2">
                <MarkdownView source={effectiveAnswer} />
              </div>
            </div>
          ) : (
            <div className="glass-panel rounded-panel p-5 border hairline border-status-warn/40 bg-status-warn/10">
              <div className="flex items-start gap-3">
                <AlertCircle size={20} className="shrink-0 text-status-warn mt-0.5" />
                <div>
                  <h3 className="text-sm font-medium text-bone">Final Answer Unavailable</h3>
                  <p className="mt-1 text-xs text-slateblue">
                    The execution finished with status COMPLETED, but no deliverable text was captured in the final workflow state. Review the agent outputs and execution logs below.
                  </p>
                </div>
              </div>
            </div>
          )
        ) : effectiveStatus === 'failed' ? (
          <div className="glass-panel rounded-panel p-5 border hairline border-status-fail/40 bg-status-fail/10">
            <div className="flex items-start gap-3">
              <AlertCircle size={20} className="shrink-0 text-status-fail mt-0.5" />
              <div>
                <h3 className="text-sm font-medium text-status-fail">Execution Failed</h3>
                <p className="mt-1 text-xs text-bone/80">
                  {effectiveError || 'The multi-agent workflow encountered an error before producing a final answer. Check agent traces and logs below.'}
                </p>
              </div>
            </div>
          </div>
        ) : (
          <div className="glass-panel rounded-panel p-5 border hairline border-brass/30 bg-brass/5">
            <div className="flex items-center justify-between gap-3">
              <div className="flex items-center gap-3">
                <Radio size={18} className="text-brass animate-pulse shrink-0" />
                <div>
                  <h3 className="text-sm font-medium text-bone flex items-center gap-2">
                    Generating Final Answer...
                    <span className="text-2xs text-brass font-normal uppercase tracking-wider">In Progress</span>
                  </h3>
                  <p className="text-xs text-slateblue">
                    {currentRunning
                      ? `Active Agent: ${currentRunning.toUpperCase()} is currently generating output. The reviewed final answer will appear here upon completion.`
                      : 'Agents are collaborating in sequence. The verified final answer will be displayed here upon Reviewer approval.'}
                  </p>
                </div>
              </div>
              <span className="text-xs font-mono text-muted">
                {effectiveSteps.filter((s) => s.status === 'completed').length} / {effectiveSteps.length || 4} steps complete
              </span>
            </div>
          </div>
        )}
      </div>

      {isLive && !isTerminalRun ? (
        <div className="mb-4 flex gap-2 rounded-card border hairline border-brass/40 bg-brass/10 p-3 text-[13px] text-bone">
          <Radio size={16} className="mt-0.5 shrink-0 text-brass animate-pulse" aria-hidden="true" />
          <span>
            <strong>Live Orchestration Active:</strong> Receiving real-time agent execution events over Server-Sent Events (SSE).
            {currentRunning ? ` Current active node: ${currentRunning.toUpperCase()}.` : ' Awaiting next agent step.'}
          </span>
        </div>
      ) : (
        <div className="mb-4 flex gap-2 rounded-card border hairline bg-black/20 p-3 text-[13px] text-slateblue">
          <Info size={16} className="mt-0.5 shrink-0" aria-hidden="true" />
          <span>
            This view displays the recorded orchestration state and verified telemetry of the run.
          </span>
        </div>
      )}

      <motion.div variants={staggerContainer} initial="initial" animate="animate" className="mb-4 grid grid-cols-2 gap-3 lg:grid-cols-4">
        <MetricCard label="Team size" value={String(team)} icon={Users} />
        <MetricCard label="Total latency" value={fmtMs(effectiveLatency)} icon={Timer} />
        <MetricCard label="Total tokens" value={fmtInt(effectiveTokens)} icon={Coins} />
        <MetricCard label="Retries" value={String(retries)} icon={RotateCw} emphasis={retries > 0} />
      </motion.div>

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]">
        <Panel title="Agent sequence" description="Select an agent for attempts, telemetry and output." level="data">
          <TopologyGraph
            steps={effectiveSteps}
            handoffs={effectiveHandoffs}
            onSelect={setSelected}
            selected={selected}
            activeAgent={currentRunning}
          />
        </Panel>
        <Panel title="Timeline" description="Per-agent latency, scaled to the slowest step." level="data">
          <ExecutionTimeline steps={effectiveSteps} />
        </Panel>
        <Panel title="Execution log" level="data" className="xl:col-span-2">
          {events.length > 0 ? (
            <ol className="max-h-80 space-y-1 overflow-y-auto font-mono text-xs">
              {events.map((ev, i) => (
                <li key={i} className="grid grid-cols-[auto_auto_1fr] gap-3 rounded px-2 py-1 hover:bg-white/[0.03]">
                  <span className="text-muted">{ev.timestamp ? new Date(ev.timestamp).toLocaleTimeString() : '—'}</span>
                  <span className={ev.event_type.includes('error') || ev.event_type.includes('failure') ? 'text-status-fail' : ev.event_type.includes('start') ? 'text-brass' : 'text-slateblue'}>
                    {ev.event_type.toUpperCase()}
                  </span>
                  <span className="text-bone/90">
                    {ev.agent_name ? `[${ev.agent_name}] ` : ''}
                    {ev.event_type === 'handoff' ? `Handoff ${ev.handoff_from} → ${ev.handoff_to} (${ev.handoff_status})` : ''}
                    {ev.event_type === 'agent_complete' ? `Completed in ${ev.latency_ms ?? 0}ms (${(ev.prompt_tokens ?? 0) + (ev.completion_tokens ?? 0)} tokens)` : ''}
                    {ev.event_type === 'agent_start' ? `Execution started (order ${ev.execution_order ?? 1})` : ''}
                    {ev.event_type === 'agent_failure' ? `Failed: ${ev.error_message}` : ''}
                    {ev.event_type === 'execution_start' ? `Pipeline started with topology: ${ev.selected_topology?.join(' → ') ?? 'sequential'}` : ''}
                    {ev.event_type === 'execution_complete' ? 'Workflow executed successfully.' : ''}
                    {ev.event_type === 'execution_error' ? `Execution terminated with error: ${ev.error_message}` : ''}
                  </span>
                </li>
              ))}
            </ol>
          ) : run?.logs && run.logs.length > 0 ? (
            <ol className="max-h-80 space-y-1 overflow-y-auto font-mono text-xs">
              {run.logs.map((l, i) => (
                <li key={i} className="grid grid-cols-[auto_auto_1fr] gap-3 rounded px-2 py-1 hover:bg-white/[0.03]">
                  <span className="text-muted">{new Date(l.at).toLocaleTimeString()}</span>
                  <span className={l.level === 'error' ? 'text-status-fail' : l.level === 'warn' ? 'text-status-warn' : 'text-slateblue'}>{l.level.toUpperCase()}</span>
                  <span className="text-bone/90">{l.agent ? `[${l.agent}] ` : ''}{l.message}</span>
                </li>
              ))}
            </ol>
          ) : (
            <EmptyState compact title="No log entries were returned" body="Log events will stream here live as agents execute." />
          )}
        </Panel>
      </div>

      <div className="mt-4 flex flex-wrap gap-2">
        <Link to={`/topology/${encodeURIComponent(run?.runId ?? targetId ?? '')}`}><Button size="sm">Collaboration topology</Button></Link>
        <Link to={`/evaluation/${encodeURIComponent(run?.runId ?? targetId ?? '')}`}><Button size="sm">Evaluation</Button></Link>
        <Link to={`/reports/${encodeURIComponent(run?.runId ?? targetId ?? '')}`}><Button size="sm">Report</Button></Link>
      </div>

      <Drawer open={step !== null} onClose={() => setSelected(null)} title="Agent detail">
        {step && <AgentDetail step={step} />}
      </Drawer>
    </div>
  );
}
