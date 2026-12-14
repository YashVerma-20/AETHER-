import type { AgentStep } from '../../types/domain';
import { fmtInt, fmtMs, fmtTime, roleLabel } from '../../utils/format';
import { AgentStatusBadge } from '../ui/Badge';
import { KeyValue } from '../ui/KeyValue';
import { agentDuty } from './agentMeta';

export function AgentDetail({ step }: { step: AgentStep }) {
  return (
    <div className="space-y-5">
      <div>
        <div className="flex items-center gap-2">
          <h3 className="text-lg text-bone">{roleLabel[step.role]}</h3>
          <AgentStatusBadge status={step.status} />
        </div>
        <p className="mt-1 text-[13px] text-muted">{agentDuty[step.role]}</p>
      </div>
      <KeyValue
        items={[
          { k: 'Position', v: step.order },
          { k: 'Attempts', v: step.attempts },
          { k: 'Latency', v: fmtMs(step.latencyMs) },
          { k: 'Input tokens', v: fmtInt(step.tokensIn) },
          { k: 'Output tokens', v: fmtInt(step.tokensOut) },
          { k: 'Started', v: fmtTime(step.startedAt) },
          { k: 'Finished', v: fmtTime(step.finishedAt) },
        ]}
      />
      {step.error && (
        <div className="rounded-card border border-status-fail/30 bg-status-fail/5 p-3 text-[13px] text-status-fail">{step.error}</div>
      )}
      <div>
        <h4 className="mb-2 text-[13px] text-slateblue">Intermediate output</h4>
        {step.output ? (
          <pre className="surface-data max-h-72 overflow-auto whitespace-pre-wrap rounded-card p-3 font-mono text-xs text-bone/90">{step.output}</pre>
        ) : (
          <p className="text-[13px] text-muted">No output was recorded for this agent.</p>
        )}
      </div>
    </div>
  );
}
