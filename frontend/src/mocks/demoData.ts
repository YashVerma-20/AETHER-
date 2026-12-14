/**
 * ============================================================
 *  DEMO DATA — FOR VISUAL DEVELOPMENT ONLY
 * ============================================================
 * Nothing in this file is an AETHER result. Identifiers are
 * prefixed DEMO- so they can never be mistaken for registered
 * benchmark tasks or real runs. Screens that render this data
 * show a "Demo data" badge (see services/aether.ts).
 *
 * Deliberate gaps (nulls) exist so missing-telemetry states
 * can be designed and reviewed.
 */
import type {
  AdaptiveOverview,
  BenchmarkTask,
  DashboardSummary,
  ExecutionRun,
  HistoryOverview,
  LogEntry,
} from '../types/domain';

const iso = (minAgo: number) => new Date(Date.now() - minAgo * 60_000).toISOString();

export const demoTasks: BenchmarkTask[] = [
  { taskId: 'DEMO-T-01', title: 'Summarise a policy brief', domain: 'Policy', complexity: 'medium', split: 'calibration', status: 'ready', description: 'Demo task used to preview the catalog layout.', constraints: { maxTokens: 6000, maxLatencyMs: 90000 } },
  { taskId: 'DEMO-T-02', title: 'Compare two pricing models', domain: 'Business', complexity: 'high', split: 'calibration', status: 'ready', description: 'Demo task used to preview the catalog layout.', constraints: { maxTokens: 9000, maxLatencyMs: 120000 } },
  { taskId: 'DEMO-T-03', title: 'Explain a statistical result', domain: 'Science', complexity: 'medium', split: 'held_out', status: 'ready', description: 'Demo held-out task. Results never enter historical learning.', constraints: { maxTokens: 5000, maxLatencyMs: null } },
  { taskId: 'DEMO-T-04', title: 'Draft a technical FAQ', domain: 'Technology', complexity: 'low', split: 'calibration', status: 'review_pending', description: 'Demo task awaiting human review.', constraints: { maxTokens: 3000, maxLatencyMs: 60000 } },
  { taskId: 'DEMO-T-05', title: 'Assess a literature claim', domain: 'Science', complexity: 'high', split: 'held_out', status: 'ready', description: 'Demo held-out task.', constraints: { maxTokens: null, maxLatencyMs: 150000 } },
  { taskId: 'DEMO-T-06', title: 'Outline a product requirement', domain: 'Technology', complexity: 'medium', split: 'calibration', status: 'ready', description: 'Demo task used to preview the catalog layout.', constraints: { maxTokens: 7000, maxLatencyMs: 90000 } },
];

const logs = (fail: boolean): LogEntry[] => [
  { at: iso(14), level: 'info', agent: null, message: 'Team selected by condition C.' },
  { at: iso(13), level: 'info', agent: 'researcher', message: 'Researcher started.' },
  { at: iso(12), level: 'info', agent: 'researcher', message: 'Output validated and handed to Analyst.' },
  ...(fail
    ? [{ at: iso(11), level: 'warn' as const, agent: 'analyst' as const, message: 'Analyst output failed schema validation; retrying (attempt 2).' }]
    : []),
  { at: iso(10), level: 'info', agent: 'analyst', message: 'Analyst completed.' },
  { at: iso(9), level: 'info', agent: 'writer', message: 'Writer completed final deliverable.' },
];

export const demoRuns: ExecutionRun[] = [
  {
    runId: 'DEMO-RUN-003',
    taskId: 'DEMO-T-01',
    taskTitle: 'Summarise a policy brief',
    group: 'C',
    status: 'completed',
    createdAt: iso(15),
    completedAt: iso(9),
    totalLatencyMs: 41200,
    totalTokens: 5230,
    steps: [
      { role: 'researcher', order: 1, status: 'completed', attempts: 1, latencyMs: 14100, tokensIn: 820, tokensOut: 1410, startedAt: iso(14), finishedAt: iso(13), error: null, output: 'Demo research notes.' },
      { role: 'analyst', order: 2, status: 'completed', attempts: 2, latencyMs: 15600, tokensIn: 1410, tokensOut: 690, startedAt: iso(13), finishedAt: iso(10), error: 'Attempt 1 failed schema validation (demo).', output: 'Demo analysis.' },
      { role: 'writer', order: 3, status: 'completed', attempts: 1, latencyMs: 11500, tokensIn: 690, tokensOut: null, startedAt: iso(10), finishedAt: iso(9), error: null, output: 'Demo deliverable.' },
      { role: 'reviewer', order: 4, status: 'skipped', attempts: 0, latencyMs: null, tokensIn: null, tokensOut: null, startedAt: null, finishedAt: null, error: null, output: null },
    ],
    handoffs: [
      { from: 'researcher', to: 'analyst', status: 'accepted', validated: true, payloadSummary: 'Findings with 4 cited sources (demo).' },
      { from: 'analyst', to: 'writer', status: 'accepted', validated: true, payloadSummary: 'Structured analysis (demo).' },
    ],
    rationale: {
      group: 'C',
      summary: 'Demo rationale: historical evidence favoured a three-agent team; Reviewer was not selected.',
      coldStart: false,
      evidenceCount: 18,
      snapshotId: 'DEMO-SNAP-CAL-02',
      candidates: [
        { role: 'researcher', selected: true, reason: 'Demo: strong eligible history for this domain.' },
        { role: 'analyst', selected: true, reason: 'Demo: required by task complexity.' },
        { role: 'writer', selected: true, reason: 'Writer is required to produce the final deliverable.' },
        { role: 'reviewer', selected: false, reason: 'Demo: marginal expected gain under the latency constraint.' },
      ],
    },
    evaluation: {
      status: 'evaluated',
      taskSuccess: true,
      scores: { correctness: 0.82, completeness: 0.77, coherence: 0.88, relevance: 0.9 },
      constraintsMet: true,
      tokenCompleteness: 'partial',
      notes: 'Demo evaluation. Writer output tokens were not reported.',
    },
    deliverable:
      '# Demo deliverable\n\nThis is placeholder content used to preview the report viewer.\n\n## Key points\n- Demo point one\n- Demo point two\n\nNo part of this text is an AETHER output.',
    logs: logs(true),
  },
  {
    runId: 'DEMO-RUN-002',
    taskId: 'DEMO-T-02',
    taskTitle: 'Compare two pricing models',
    group: 'A',
    status: 'completed',
    createdAt: iso(70),
    completedAt: iso(61),
    totalLatencyMs: 58800,
    totalTokens: 8120,
    steps: [
      { role: 'researcher', order: 1, status: 'completed', attempts: 1, latencyMs: 15200, tokensIn: 900, tokensOut: 1600, startedAt: iso(70), finishedAt: iso(68), error: null, output: null },
      { role: 'analyst', order: 2, status: 'completed', attempts: 1, latencyMs: 16100, tokensIn: 1600, tokensOut: 900, startedAt: iso(68), finishedAt: iso(66), error: null, output: null },
      { role: 'writer', order: 3, status: 'completed', attempts: 1, latencyMs: 14900, tokensIn: 900, tokensOut: 1200, startedAt: iso(66), finishedAt: iso(63), error: null, output: null },
      { role: 'reviewer', order: 4, status: 'completed', attempts: 1, latencyMs: 12600, tokensIn: 1200, tokensOut: 420, startedAt: iso(63), finishedAt: iso(61), error: null, output: null },
    ],
    handoffs: [
      { from: 'researcher', to: 'analyst', status: 'accepted', validated: true, payloadSummary: null },
      { from: 'analyst', to: 'writer', status: 'accepted', validated: true, payloadSummary: null },
      { from: 'writer', to: 'reviewer', status: 'accepted', validated: true, payloadSummary: null },
    ],
    rationale: { group: 'A', summary: 'Fixed pipeline: all four agents always run in order.', coldStart: null, evidenceCount: null, snapshotId: null, candidates: [] },
    evaluation: { status: 'pending', taskSuccess: null, scores: { correctness: null, completeness: null, coherence: null, relevance: null }, constraintsMet: null, tokenCompleteness: 'complete', notes: null },
    deliverable: null,
    logs: logs(false),
  },
  {
    runId: 'DEMO-RUN-001',
    taskId: 'DEMO-T-06',
    taskTitle: 'Outline a product requirement',
    group: 'B',
    status: 'failed',
    createdAt: iso(140),
    completedAt: iso(136),
    totalLatencyMs: null,
    totalTokens: null,
    steps: [
      { role: 'analyst', order: 1, status: 'completed', attempts: 1, latencyMs: 12000, tokensIn: null, tokensOut: null, startedAt: iso(140), finishedAt: iso(138), error: null, output: null },
      { role: 'writer', order: 2, status: 'failed', attempts: 3, latencyMs: null, tokensIn: null, tokensOut: null, startedAt: iso(138), finishedAt: iso(136), error: 'Model timed out after 3 attempts (demo).', output: null },
    ],
    handoffs: [{ from: 'analyst', to: 'writer', status: 'rejected', validated: false, payloadSummary: null }],
    rationale: {
      group: 'B',
      summary: 'Demo heuristic: low complexity, so Researcher and Reviewer were omitted.',
      coldStart: null,
      evidenceCount: null,
      snapshotId: null,
      candidates: [
        { role: 'researcher', selected: false, reason: 'Demo heuristic: no external research required.' },
        { role: 'analyst', selected: true, reason: 'Demo heuristic: structuring required.' },
        { role: 'writer', selected: true, reason: 'Writer is required to produce the final deliverable.' },
        { role: 'reviewer', selected: false, reason: 'Demo heuristic: low complexity.' },
      ],
    },
    evaluation: { status: 'missing', taskSuccess: false, scores: { correctness: null, completeness: null, coherence: null, relevance: null }, constraintsMet: null, tokenCompleteness: 'missing', notes: 'Run failed before evaluation (demo).' },
    deliverable: null,
    logs: [{ at: iso(136), level: 'error', agent: 'writer', message: 'Writer failed after 3 attempts (demo).' }],
  },
];

export const demoDashboard: DashboardSummary = {
  totalRuns: 3,
  succeeded: 2,
  failed: 1,
  meanLatencyMs: 50000,
  totalTokens: 13350,
  tokenCompleteness: 'partial',
  agentUtilization: [
    { role: 'researcher', invocations: 2 },
    { role: 'analyst', invocations: 3 },
    { role: 'writer', invocations: 3 },
    { role: 'reviewer', invocations: 1 },
  ],
  groups: [
    { group: 'A', runs: 1, successRate: 1, meanQuality: null, meanLatencyMs: 58800, meanTokens: 8120 },
    { group: 'B', runs: 1, successRate: 0, meanQuality: null, meanLatencyMs: null, meanTokens: null },
    { group: 'C', runs: 1, successRate: 1, meanQuality: 0.84, meanLatencyMs: 41200, meanTokens: 5230 },
  ],
  trend: [
    { label: 'Batch 1', A: 0.61, B: 0.64, C: 0.58 },
    { label: 'Batch 2', A: 0.62, B: 0.66, C: 0.65 },
    { label: 'Batch 3', A: 0.6, B: 0.67, C: 0.7 },
    { label: 'Batch 4', A: 0.63, B: null, C: 0.74 },
    { label: 'Batch 5', A: 0.62, B: 0.68, C: 0.77 },
  ],
  recentRuns: demoRuns,
};

export const demoAdaptive: AdaptiveOverview = {
  coldStart: false,
  eligibleEvidence: 18,
  latestSnapshotId: 'DEMO-SNAP-CAL-02',
  posteriors: [
    { role: 'researcher', alpha: 12, beta: 4, thompsonSample: 0.78 },
    { role: 'analyst', alpha: 9, beta: 5, thompsonSample: 0.61 },
    { role: 'writer', alpha: 14, beta: 3, thompsonSample: 0.84 },
    { role: 'reviewer', alpha: 4, beta: 4, thompsonSample: 0.42 },
  ],
  pareto: [
    { id: 'DEMO-P1', group: 'A', quality: 0.66, latencyMs: 58000, tokens: 8100, onFrontier: false },
    { id: 'DEMO-P2', group: 'A', quality: 0.7, latencyMs: 62000, tokens: 8400, onFrontier: false },
    { id: 'DEMO-P3', group: 'B', quality: 0.64, latencyMs: 31000, tokens: 4200, onFrontier: true },
    { id: 'DEMO-P4', group: 'B', quality: 0.69, latencyMs: 44000, tokens: null, onFrontier: false },
    { id: 'DEMO-P5', group: 'C', quality: 0.77, latencyMs: 41000, tokens: 5200, onFrontier: true },
    { id: 'DEMO-P6', group: 'C', quality: 0.83, latencyMs: 52000, tokens: 6900, onFrontier: true },
  ],
  decisions: [
    { decisionId: 'DEMO-D-3', runId: 'DEMO-RUN-003', group: 'C', at: iso(15), selected: ['researcher', 'analyst', 'writer'], summary: 'Reviewer omitted under latency constraint (demo).' },
    { decisionId: 'DEMO-D-2', runId: 'DEMO-RUN-002', group: 'A', at: iso(70), selected: ['researcher', 'analyst', 'writer', 'reviewer'], summary: 'Fixed pipeline (demo).' },
    { decisionId: 'DEMO-D-1', runId: 'DEMO-RUN-001', group: 'B', at: iso(140), selected: ['analyst', 'writer'], summary: 'Heuristic: low complexity (demo).' },
  ],
  groups: demoDashboard.groups,
};

export const demoHistory: HistoryOverview = {
  agents: [
    { role: 'researcher', eligibleSamples: 16, heldOutSamples: 6, successes: 12, failures: 4, meanQuality: 0.76, meanLatencyMs: 14600, meanTokens: 2200 },
    { role: 'analyst', eligibleSamples: 18, heldOutSamples: 6, successes: 13, failures: 5, meanQuality: 0.71, meanLatencyMs: 15800, meanTokens: null },
    { role: 'writer', eligibleSamples: 18, heldOutSamples: 6, successes: 16, failures: 2, meanQuality: 0.82, meanLatencyMs: 13200, meanTokens: 1900 },
    { role: 'reviewer', eligibleSamples: 7, heldOutSamples: 2, successes: 4, failures: 3, meanQuality: null, meanLatencyMs: 12600, meanTokens: 1600 },
  ],
  snapshots: [
    { snapshotId: 'DEMO-SNAP-CAL-01', kind: 'calibration', createdAt: iso(4000), taskCount: 20, contributesToLearning: true },
    { snapshotId: 'DEMO-SNAP-CAL-02', kind: 'calibration', createdAt: iso(2000), taskCount: 40, contributesToLearning: true },
    { snapshotId: 'DEMO-SNAP-HO-01', kind: 'held_out', createdAt: iso(500), taskCount: 20, contributesToLearning: false },
  ],
  heatmap: (['researcher', 'analyst', 'writer', 'reviewer'] as const).flatMap((role, i) =>
    ['Policy', 'Business', 'Science', 'Technology'].map((domain, j) => ({
      role,
      domain,
      meanQuality: role === 'reviewer' && j === 2 ? null : Math.round((0.6 + ((i * 3 + j * 5) % 9) / 30) * 100) / 100,
      samples: role === 'reviewer' && j === 2 ? 0 : 2 + ((i + j) % 4),
    })),
  ),
  trend: demoDashboard.trend,
  repetitionBarrier: { status: 'unknown', detail: 'Demo: barrier status is computed by the backend.' },
};
