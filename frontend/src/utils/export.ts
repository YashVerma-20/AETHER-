import type { ExecutionRun } from '../types/domain';
import { fmtMs, fmtInt, fmtScore, groupLabel, roleLabel } from './format';

export function download(filename: string, content: string, mime: string): void {
  const blob = new Blob([content], { type: mime });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export function runToMarkdown(run: ExecutionRun, isDemo: boolean): string {
  const lines: string[] = [];
  if (isDemo) lines.push('> DEMO DATA — not an AETHER result.', '');
  lines.push(`# Execution report ${run.runId}`, '');
  lines.push(`- Task: ${run.taskTitle}${run.taskId ? ` (${run.taskId})` : ''}`);
  lines.push(`- Condition: ${groupLabel[run.group]}`);
  lines.push(`- Status: ${run.status}`);
  lines.push(`- Total latency: ${fmtMs(run.totalLatencyMs)}`);
  lines.push(`- Total tokens: ${fmtInt(run.totalTokens)}`, '');
  lines.push('## Agent sequence', '');
  run.steps.forEach((s) =>
    lines.push(`${s.order}. ${roleLabel[s.role]} — ${s.status}, attempts ${s.attempts}, latency ${fmtMs(s.latencyMs)}${s.error ? `, error: ${s.error}` : ''}`),
  );
  if (run.rationale) lines.push('', '## Selection rationale', '', run.rationale.summary);
  if (run.evaluation) {
    const e = run.evaluation;
    lines.push('', '## Evaluation', '', `Status: ${e.status}`);
    lines.push(`- Correctness: ${fmtScore(e.scores.correctness)}`, `- Completeness: ${fmtScore(e.scores.completeness)}`);
    lines.push(`- Coherence: ${fmtScore(e.scores.coherence)}`, `- Relevance: ${fmtScore(e.scores.relevance)}`);
    lines.push(`- Token measurement: ${e.tokenCompleteness}`);
  }
  if (run.deliverable) lines.push('', '## Final deliverable', '', run.deliverable);
  return lines.join('\n');
}

export function runToJson(run: ExecutionRun, isDemo: boolean): string {
  return JSON.stringify({ demoData: isDemo, ...run }, null, 2);
}
