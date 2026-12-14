/**
 * Frontend domain model. Field names are the frontend's own; the adapters in
 * services/ map backend payloads onto them. Verify against the real Pydantic
 * schemas before integration (see API_INTEGRATION_GUIDE.md).
 *
 * Convention: `null` means "not measured / not available". It must never be
 * rendered as zero.
 */
export type AgentRole = 'researcher' | 'analyst' | 'writer' | 'reviewer';
export const AGENT_ROLES: AgentRole[] = ['researcher', 'analyst', 'writer', 'reviewer'];

export type Group = 'A' | 'B' | 'C' | 'CUSTOM';
export type ResearchGroup = Exclude<Group, 'CUSTOM'>;

export type DataSource = 'api' | 'demo';
export interface Sourced<T> {
  data: T;
  source: DataSource;
}

export type AgentStatus = 'pending' | 'running' | 'completed' | 'failed' | 'retrying' | 'skipped';
export type Complexity = 'low' | 'medium' | 'high';
export type Completeness = 'complete' | 'partial' | 'missing';

export interface AgentStep {
  role: AgentRole;
  order: number;
  status: AgentStatus;
  attempts: number;
  latencyMs: number | null;
  tokensIn: number | null;
  tokensOut: number | null;
  startedAt: string | null;
  finishedAt: string | null;
  error: string | null;
  output: string | null;
}

export interface Handoff {
  from: AgentRole;
  to: AgentRole;
  status: 'accepted' | 'rejected' | 'pending';
  validated: boolean | null;
  payloadSummary: string | null;
}

/** Phase 8.4 Server-Sent Event for live orchestration streaming */
export interface LiveExecutionEvent {
  event_type: 'execution_start' | 'agent_start' | 'agent_complete' | 'agent_failure' | 'handoff' | 'execution_complete' | 'execution_error';
  run_id: string;
  timestamp: string;
  agent_name?: string;
  execution_order?: number;
  latency_ms?: number;
  prompt_tokens?: number;
  completion_tokens?: number;
  status?: string;
  error_message?: string;
  attempts?: number;
  handoff_from?: string;
  handoff_to?: string;
  handoff_status?: string;
  selected_topology?: string[];
  final_output?: string;
  final_answer?: string;
  deliverable?: string;
}

/** Phase 8.4 Live Execution State constructed progressively from SSE events */
export interface LiveExecutionState {
  runId: string;
  status: 'pending' | 'running' | 'completed' | 'failed';
  currentAgent: AgentRole | null;
  completedAgents: AgentRole[];
  selectedTopology: AgentRole[];
  steps: AgentStep[];
  handoffs: Handoff[];
  events: LiveExecutionEvent[];
  isLive: boolean;
  isConnected: boolean;
  error: string | null;
  startedAt: string | null;
  completedAt: string | null;
  totalTokens: number;
  totalLatencyMs: number;
  deliverable: string | null;
  finalAnswer: string | null;
}

export interface SelectionCandidate {
  role: AgentRole;
  selected: boolean;
  reason: string;
}

export interface SelectionRationale {
  group: Group;
  summary: string;
  coldStart: boolean | null;
  evidenceCount: number | null;
  snapshotId: string | null;
  candidates: SelectionCandidate[];
}

export interface RubricScores {
  correctness: number | null;
  completeness: number | null;
  coherence: number | null;
  relevance: number | null;
}

export interface Evaluation {
  status: 'evaluated' | 'pending' | 'missing';
  taskSuccess: boolean | null;
  scores: RubricScores;
  constraintsMet: boolean | null;
  tokenCompleteness: Completeness;
  notes: string | null;
}

export interface LogEntry {
  at: string;
  level: 'info' | 'warn' | 'error';
  agent: AgentRole | null;
  message: string;
}

export type RunStatus = 'queued' | 'running' | 'completed' | 'failed';

export interface ExecutionRun {
  runId: string;
  taskId: string | null;
  taskTitle: string;
  group: Group;
  status: RunStatus;
  createdAt: string;
  completedAt: string | null;
  totalLatencyMs: number | null;
  totalTokens: number | null;
  steps: AgentStep[];
  handoffs: Handoff[];
  rationale: SelectionRationale | null;
  evaluation: Evaluation | null;
  deliverable: string | null;
  finalAnswer?: string | null;
  logs: LogEntry[];
  /** Raw backend payload, kept for inspection and JSON export. */
  raw?: unknown;
}

export type TaskSplit = 'calibration' | 'held_out' | 'custom';

export interface BenchmarkTask {
  taskId: string;
  title: string;
  domain: string;
  complexity: Complexity;
  split: TaskSplit;
  status: 'ready' | 'review_pending' | 'retired';
  description: string;
  constraints: { maxTokens: number | null; maxLatencyMs: number | null };
}

export interface GroupSummary {
  group: ResearchGroup;
  runs: number;
  successRate: number | null;
  meanQuality: number | null;
  meanLatencyMs: number | null;
  meanTokens: number | null;
}

export interface TrendPoint {
  label: string;
  A: number | null;
  B: number | null;
  C: number | null;
}

export interface DashboardSummary {
  totalRuns: number;
  succeeded: number;
  failed: number;
  meanLatencyMs: number | null;
  totalTokens: number | null;
  tokenCompleteness: Completeness;
  agentUtilization: Array<{ role: AgentRole; invocations: number }>;
  groups: GroupSummary[];
  trend: TrendPoint[];
  recentRuns: ExecutionRun[];
}

export interface AgentHistory {
  role: AgentRole;
  eligibleSamples: number;
  heldOutSamples: number;
  successes: number;
  failures: number;
  meanQuality: number | null;
  meanLatencyMs: number | null;
  meanTokens: number | null;
}

export interface HistorySnapshot {
  snapshotId: string;
  kind: 'calibration' | 'held_out';
  createdAt: string;
  taskCount: number;
  /** Held-out snapshots must always be false. */
  contributesToLearning: boolean;
}

export interface HeatCell {
  role: AgentRole;
  domain: string;
  meanQuality: number | null;
  samples: number;
}

export interface HistoryOverview {
  agents: AgentHistory[];
  snapshots: HistorySnapshot[];
  heatmap: HeatCell[];
  trend: TrendPoint[];
  repetitionBarrier: { status: 'met' | 'not_met' | 'unknown'; detail: string | null };
}

export interface Posterior {
  role: AgentRole;
  alpha: number;
  beta: number;
  thompsonSample: number | null;
}

export interface ParetoPoint {
  id: string;
  group: ResearchGroup;
  quality: number;
  latencyMs: number;
  tokens: number | null;
  onFrontier: boolean;
}

export interface AdaptiveDecision {
  decisionId: string;
  runId: string;
  group: ResearchGroup;
  at: string;
  selected: AgentRole[];
  summary: string;
}

export interface AdaptiveOverview {
  coldStart: boolean | null;
  eligibleEvidence: number | null;
  latestSnapshotId: string | null;
  posteriors: Posterior[];
  pareto: ParetoPoint[];
  decisions: AdaptiveDecision[];
  groups: GroupSummary[];
}

export type ServiceState = 'up' | 'down' | 'unknown';
export interface HealthStatus {
  service: string;
  status: ServiceState;
  detail: string | null;
  latencyMs: number | null;
  checkedAt: string;
}

export interface OperationalBudgets {
  tokenBudget: number | null;
  latencyBudgetMs: number | null;
}

export interface ExecuteTaskRequest {
  runId?: string;
  description: string;
  category: string;
  complexity: Complexity;
  group: Group;
  taskId: string | null;
  /** M-02 Textual deliverable constraints */
  deterministicConstraints?: Record<string, unknown>;
  /** Operational planning resource budgets */
  budgets?: OperationalBudgets;
  /** Legacy alias for operational constraints */
  constraints: { maxTokens: number | null; maxLatencyMs: number | null };
}
