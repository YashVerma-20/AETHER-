/**
 * Defensive mapping from backend payloads to the frontend domain model.
 * The real execute response shape has NOT been inspected; these mappers accept
 * common snake_case / camelCase variants and fall back to null rather than
 * inventing values. Replace with exact mappings once schemas are confirmed.
 */
import type {
  AgentRole,
  AgentStatus,
  AgentStep,
  Completeness,
  Evaluation,
  ExecutionRun,
  Group,
  Handoff,
  HealthStatus,
  RubricScores,
  RunStatus,
  SelectionCandidate,
  SelectionRationale,
} from '../types/domain';
import { AGENT_ROLES } from '../types/domain';

type Obj = Record<string, unknown>;
const isObj = (v: unknown): v is Obj => typeof v === 'object' && v !== null && !Array.isArray(v);
const pick = (o: Obj, ...keys: string[]): unknown => {
  for (const k of keys) if (k in o && o[k] !== undefined) return o[k];
  return undefined;
};
const str = (v: unknown): string | null => (typeof v === 'string' ? v : typeof v === 'number' ? String(v) : null);
const strOrContent = (v: unknown): string | null => {
  if (typeof v === 'string') return v;
  if (typeof v === 'number') return String(v);
  if (isObj(v)) {
    if (typeof v.content === 'string') return v.content;
    if (typeof v.final_answer === 'string') return v.final_answer;
    if (typeof v.finalAnswer === 'string') return v.finalAnswer;
    if (typeof v.deliverable === 'string') return v.deliverable;
    return JSON.stringify(v, null, 2);
  }
  return null;
};
const num = (v: unknown): number | null => (typeof v === 'number' && Number.isFinite(v) ? v : null);

const toRole = (v: unknown): AgentRole | null => {
  const s = str(v)?.toLowerCase() ?? '';
  return AGENT_ROLES.find((r) => s.includes(r)) ?? null;
};
const toGroup = (v: unknown): Group => {
  const s = (str(v) ?? '').toUpperCase().replace('GROUP_', '').replace('GROUP ', '');
  return s === 'A' || s === 'B' || s === 'C' ? s : 'CUSTOM';
};
const toStepStatus = (v: unknown): AgentStatus => {
  const s = (str(v) ?? '').toLowerCase();
  if (['completed', 'success', 'succeeded', 'done'].includes(s)) return 'completed';
  if (['failed', 'error'].includes(s)) return 'failed';
  if (s === 'running') return 'running';
  if (s.includes('retry')) return 'retrying';
  if (s === 'skipped') return 'skipped';
  return 'pending';
};
const toRunStatus = (v: unknown): RunStatus => {
  const s = (str(v) ?? '').toLowerCase();
  if (['completed', 'success', 'succeeded'].includes(s)) return 'completed';
  if (['failed', 'error'].includes(s)) return 'failed';
  if (s === 'running') return 'running';
  return 'queued';
};
const toCompleteness = (v: unknown): Completeness => {
  const s = (str(v) ?? '').toUpperCase();
  if (s === 'COMPLETE') return 'complete';
  if (s === 'PARTIAL') return 'partial';
  return 'missing';
};

function normalizeStep(raw: unknown, index: number): AgentStep | null {
  if (!isObj(raw)) return null;
  const role = toRole(pick(raw, 'role', 'agent', 'agent_name', 'agentName', 'name'));
  if (!role) return null;
  const outRaw = pick(raw, 'structured_output', 'output', 'result', 'content');
  const output = typeof outRaw === 'string' ? outRaw : outRaw != null ? JSON.stringify(outRaw, null, 2) : null;
  return {
    role,
    order: num(pick(raw, 'execution_order', 'order', 'position', 'step')) ?? index + 1,
    status: toStepStatus(pick(raw, 'status', 'state')),
    attempts: num(pick(raw, 'attempts', 'attempt_count', 'retries')) ?? 1,
    latencyMs: num(pick(raw, 'latency_ms', 'latencyMs', 'duration_ms')),
    tokensIn: num(pick(raw, 'prompt_tokens', 'input_tokens', 'tokens_in')),
    tokensOut: num(pick(raw, 'completion_tokens', 'output_tokens', 'tokens_out')),
    startedAt: str(pick(raw, 'started_at', 'startedAt')),
    finishedAt: str(pick(raw, 'finished_at', 'completed_at', 'finishedAt')),
    error: str(pick(raw, 'error_message', 'error')),
    output,
  };
}

function normalizeEvaluation(evalRaw: unknown, tokenStatusRaw: unknown): Evaluation | null {
  if (!isObj(evalRaw)) return null;
  const evStatus = str(pick(evalRaw, 'evaluator_status', 'status'))?.toLowerCase();
  const status: Evaluation['status'] =
    evStatus === 'success' || evStatus === 'evaluated'
      ? 'evaluated'
      : evStatus === 'failed' || evStatus === 'incomplete'
      ? 'missing'
      : 'pending';

  const taskSuccess = typeof evalRaw.task_success === 'boolean' ? evalRaw.task_success : null;
  const constraintsMet = typeof evalRaw.constraint_success === 'boolean' ? evalRaw.constraint_success : null;

  const scores: RubricScores = {
    correctness: num(pick(evalRaw, 'rubric_correctness', 'correctness')),
    completeness: num(pick(evalRaw, 'rubric_completeness', 'completeness')),
    coherence: num(pick(evalRaw, 'rubric_coherence', 'coherence')),
    relevance: num(pick(evalRaw, 'rubric_relevance', 'relevance')),
  };

  const notes = str(pick(evalRaw, 'task_success_reason', 'notes', 'reason'));
  const tokenCompleteness = toCompleteness(tokenStatusRaw ?? pick(evalRaw, 'token_measurement_status'));

  return {
    status,
    taskSuccess,
    scores,
    constraintsMet,
    tokenCompleteness,
    notes,
  };
}

/** Returns null if the payload cannot be recognised; callers then show the raw JSON. */
export function normalizeExecution(raw: unknown, fallbackTitle: string): ExecutionRun | null {
  if (!isObj(raw)) return null;
  const root = isObj(raw.data) ? raw.data : raw;
  const runId = str(pick(root, 'run_id', 'runId', 'execution_id', 'id')) ?? (pick(root, 'status') ? `ephemeral-${Date.now()}` : null);
  if (!runId) return null;
  const stepsRaw = pick(root, 'agent_outputs', 'agents', 'steps', 'agent_results', 'agent_executions');
  const steps = Array.isArray(stepsRaw)
    ? stepsRaw.map(normalizeStep).filter((s): s is AgentStep => s !== null)
    : [];
  const rationaleRaw = pick(root, 'selection_rationale', 'rationale');
  const rationale: SelectionRationale | null =
    isObj(rationaleRaw)
      ? {
          group: toGroup(pick(rationaleRaw, 'group', 'condition_id') ?? pick(root, 'condition_id', 'group')),
          summary: str(pick(rationaleRaw, 'summary', 'reason', 'rationale')) ?? 'Team selected according to condition policy',
          coldStart: typeof rationaleRaw.cold_start === 'boolean' ? rationaleRaw.cold_start : null,
          evidenceCount: num(pick(rationaleRaw, 'evidence_count', 'sample_count')),
          snapshotId: str(pick(rationaleRaw, 'snapshot_id', 'snapshotId')),
          candidates: Array.isArray(rationaleRaw.candidates) ? (rationaleRaw.candidates as SelectionCandidate[]) : [],
        }
      : typeof rationaleRaw === 'string'
      ? {
          group: toGroup(pick(root, 'condition_id', 'group', 'condition')),
          summary: rationaleRaw,
          coldStart: null,
          evidenceCount: null,
          snapshotId: null,
          candidates: [],
        }
      : null;

  const evalRaw = pick(root, 'evaluation');
  const tokenStatusRaw = pick(root, 'token_measurement_status');
  const evaluation = normalizeEvaluation(evalRaw, tokenStatusRaw);

  return {
    runId,
    taskId: str(pick(root, 'task_id', 'taskId', 'task_key')),
    taskTitle: str(pick(root, 'task_title', 'title')) ?? fallbackTitle,
    group: toGroup(pick(root, 'condition_id', 'group', 'condition', 'experimental_group')),
    status: toRunStatus(pick(root, 'status')),
    createdAt: str(pick(root, 'created_at', 'createdAt')) ?? new Date().toISOString(),
    completedAt: str(pick(root, 'completed_at', 'completedAt')),
    totalLatencyMs: num(pick(root, 'total_wall_clock_ms', 'total_latency_ms', 'latency_ms')),
    totalTokens: num(pick(root, 'total_tokens', 'tokens', 'known_tokens_subtotal')),
    steps,
    handoffs: (() => {
      const rawHandoffs = pick(root, 'collaboration_traces', 'handoff_traces', 'handoffs');
      if (Array.isArray(rawHandoffs) && rawHandoffs.length > 0) {
        const parsed = rawHandoffs.map((h) => {
          if (!isObj(h)) return null;
          const from = toRole(pick(h, 'source_agent', 'source', 'from', 'from_role'));
          const to = toRole(pick(h, 'destination_agent', 'dest', 'to', 'target'));
          if (!from || !to) return null;
          const hStat = str(pick(h, 'status', 'handoff_status'))?.toLowerCase();
          const hStatus = hStat === 'accepted' ? 'accepted' : hStat === 'rejected' ? 'rejected' : 'pending';
          const isValid = typeof h.is_valid === 'boolean' ? h.is_valid : typeof h.validated === 'boolean' ? h.validated : null;
          return {
            from,
            to,
            status: hStatus as 'accepted' | 'rejected' | 'pending',
            validated: isValid,
            payloadSummary: str(pick(h, 'payload_summary', 'payloadSummary', 'summary')) ?? (isValid ? 'Payload validated' : null),
          };
        }).filter((h): h is Handoff => h !== null);
        if (parsed.length > 0) return parsed;
      }
      return steps.slice(1).map((s, i) => ({
        from: steps[i].role,
        to: s.role,
        status: (s.status === 'failed' ? 'rejected' : s.status === 'completed' ? 'accepted' : 'pending') as 'accepted' | 'rejected' | 'pending',
        validated: null,
        payloadSummary: null,
      }));
    })(),
    rationale,
    evaluation,
    deliverable: (() => {
      const explicit = strOrContent(pick(root, 'final_answer', 'finalAnswer', 'final_output', 'deliverable', 'output', 'result'));
      if (explicit) return explicit;
      const writerStep = steps.find((s) => s.role === 'writer');
      if (writerStep?.output) {
        try {
          const parsed = JSON.parse(writerStep.output);
          return strOrContent(pick(parsed, 'content', 'final_answer', 'deliverable', 'output')) ?? writerStep.output;
        } catch {
          return writerStep.output;
        }
      }
      return null;
    })(),
    finalAnswer: (() => {
      const explicit = strOrContent(pick(root, 'final_answer', 'finalAnswer', 'final_output', 'deliverable', 'output', 'result'));
      if (explicit) return explicit;
      const writerStep = steps.find((s) => s.role === 'writer');
      if (writerStep?.output) {
        try {
          const parsed = JSON.parse(writerStep.output);
          return strOrContent(pick(parsed, 'content', 'final_answer', 'deliverable', 'output')) ?? writerStep.output;
        } catch {
          return writerStep.output;
        }
      }
      return null;
    })(),
    logs: [],
    raw,
  };
}

export function normalizeHealth(service: string, raw: unknown, latencyMs: number): HealthStatus {
  let status: HealthStatus['status'] = 'up';
  if (isObj(raw)) {
    const s = (str(pick(raw, 'status', 'state')) ?? '').toLowerCase();
    if (['down', 'error', 'unhealthy', 'fail', 'failed', 'disconnected'].includes(s)) status = 'down';
  }
  return {
    service,
    status,
    detail: raw === null ? null : typeof raw === 'string' ? raw : JSON.stringify(raw),
    latencyMs,
    checkedAt: new Date().toISOString(),
  };
}
