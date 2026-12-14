import { AnimatePresence, motion } from 'framer-motion';
import { AlertTriangle, Info, Play, X } from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ApiError } from '../api/client';
import { GroupBadge, SplitBadge } from '../components/ui/Badge';
import { Button } from '../components/ui/Button';
import { Field, Input, Select, Textarea } from '../components/ui/Field';
import { Modal } from '../components/ui/Drawer';
import { PageHeader, Panel } from '../components/ui/Section';
import { useExecuteTask } from '../hooks/queries';
import { useDraftStore } from '../store/draftStore';
import type { Complexity, ExecuteTaskRequest, Group } from '../types/domain';
import { cn } from '../utils/cn';

const GROUPS: Array<{ g: Group; title: string; body: string }> = [
  { g: 'A', title: 'Fixed collaboration', body: 'Researcher, Analyst, Writer and Reviewer always run in order.' },
  { g: 'B', title: 'Deterministic heuristic', body: 'Team chosen from task requirements and constraints. Does not use history.' },
  { g: 'C', title: 'History-informed adaptive', body: 'Team chosen using eligible calibration evidence and task constraints.' },
  { g: 'CUSTOM', title: 'Custom', body: 'Exploratory run outside the controlled experiment.' },
];
const CATEGORIES = ['Policy', 'Business', 'Science', 'Technology', 'Other'];

interface FormState {
  description: string;
  category: string;
  complexity: Complexity;
  group: Group;
  maxTokens: string;
  maxLatencySec: string;
}

const initial: FormState = { description: '', category: 'Technology', complexity: 'medium', group: 'CUSTOM', maxTokens: '', maxLatencySec: '' };

function validate(f: FormState): Partial<Record<keyof FormState, string>> {
  const e: Partial<Record<keyof FormState, string>> = {};
  if (f.description.trim().length < 20) e.description = 'Describe the task in at least 20 characters.';
  if (f.maxTokens && (!/^\d+$/.test(f.maxTokens) || Number(f.maxTokens) < 100)) e.maxTokens = 'Enter a whole number of at least 100, or leave empty.';
  if (f.maxLatencySec && (!/^\d+$/.test(f.maxLatencySec) || Number(f.maxLatencySec) < 5)) e.maxLatencySec = 'Enter whole seconds (minimum 5), or leave empty.';
  return e;
}

export default function TaskStudioPage() {
  const draft = useDraftStore((s) => s.task);
  const clearDraft = useDraftStore((s) => s.setTask);
  const [form, setForm] = useState<FormState>(initial);
  const [touched, setTouched] = useState(false);
  const [confirm, setConfirm] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const execute = useExecuteTask();
  const navigate = useNavigate();

  const isDemoTask = draft?.taskId.startsWith('DEMO-') ?? false;
  const isRegisteredBenchmark = Boolean(draft && !draft.taskId.startsWith('DEMO-'));

  useEffect(() => {
    if (!draft) return;
    const isReg = !draft.taskId.startsWith('DEMO-');
    setForm((f) => ({
      ...f,
      description: draft.description,
      category: CATEGORIES.includes(draft.domain) ? draft.domain : 'Other',
      complexity: draft.complexity,
      maxTokens: draft.constraints.maxTokens ? String(draft.constraints.maxTokens) : '',
      maxLatencySec: draft.constraints.maxLatencyMs ? String(Math.round(draft.constraints.maxLatencyMs / 1000)) : '',
      group: isReg ? (f.group === 'CUSTOM' ? 'C' : f.group) : 'CUSTOM',
    }));
  }, [draft]);

  const errors = useMemo(() => validate(form), [form]);
  const valid = Object.keys(errors).length === 0;
  const set = <K extends keyof FormState>(k: K, v: FormState[K]) => setForm((f) => ({ ...f, [k]: v }));

  const tokenBudget = form.maxTokens ? Number(form.maxTokens) : null;
  const latencyBudgetMs = form.maxLatencySec ? Number(form.maxLatencySec) * 1000 : null;

  const request: ExecuteTaskRequest = {
    description: form.description.trim(),
    category: form.category,
    complexity: form.complexity,
    group: form.group,
    taskId: isRegisteredBenchmark ? (draft?.taskId ?? null) : null,
    deterministicConstraints: {},
    budgets: {
      tokenBudget,
      latencyBudgetMs,
    },
    constraints: {
      maxTokens: tokenBudget,
      maxLatencyMs: latencyBudgetMs,
    },
  };

  const submit = async () => {
    setConfirm(false);
    setSubmitError(null);
    try {
      const res = await execute.mutateAsync(request);
      const targetRunId = res.run?.runId || (res.raw as { run_id?: string })?.run_id;
      if (targetRunId) {
        navigate(`/execution/${encodeURIComponent(targetRunId)}`);
      } else {
        setSubmitError('The backend accepted the task but did not return an authoritative run ID.');
      }
    } catch (err) {
      const msg = err instanceof ApiError ? err.message : (err instanceof Error ? err.message : 'Execution request rejected.');
      setSubmitError(msg);
    }
  };

  const handleClearDraft = () => {
    clearDraft(null);
    set('group', 'CUSTOM');
  };

  return (
    <div>
      <PageHeader title="Task studio" lede="Describe a task, choose the experimental condition and its constraints, then execute it against the AETHER backend." />

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-[minmax(0,1fr)_380px]">
        <div className="space-y-4">
          <AnimatePresence>
            {draft && (
              <motion.div initial={{ opacity: 0, height: 0 }} animate={{ opacity: 1, height: 'auto' }} exit={{ opacity: 0, height: 0 }} className="overflow-hidden">
                <div className="glass-panel flex flex-wrap items-center gap-3 rounded-card p-4">
                  <span className="text-[13px] text-slateblue">From catalog</span>
                  <span className="num text-sm text-bone">{draft.taskId}</span>
                  <SplitBadge split={draft.split} />
                  {draft.split === 'held_out' && <span className="text-2xs text-muted">Held-out results never enter historical learning.</span>}
                  <button onClick={handleClearDraft} className="ml-auto rounded-control p-1 text-slateblue hover:text-bone" aria-label="Detach catalog task"><X size={16} /></button>
                </div>
              </motion.div>
            )}
          </AnimatePresence>

          <Panel title="Task" description="What should the agent team produce?">
            <div className="space-y-4">
              <Field label="Task description" htmlFor="desc" error={touched ? errors.description : null} hint={`${form.description.trim().length} characters`}>
                <Textarea id="desc" value={form.description} onChange={(e) => set('description', e.target.value)} onBlur={() => setTouched(true)} placeholder="For example: Compare two approaches to …" />
              </Field>
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <Field label="Category" htmlFor="cat">
                  <Select id="cat" value={form.category} onChange={(e) => set('category', e.target.value)}>
                    {CATEGORIES.map((c) => <option key={c}>{c}</option>)}
                  </Select>
                </Field>
                <Field label="Complexity" htmlFor="cx">
                  <Select id="cx" value={form.complexity} onChange={(e) => set('complexity', e.target.value as Complexity)}>
                    <option value="low">Low</option>
                    <option value="medium">Medium</option>
                    <option value="high">High</option>
                  </Select>
                </Field>
              </div>
            </div>
          </Panel>

          <Panel
            title="Experimental condition"
            description={
              draft
                ? "Controlled benchmark task loaded from catalog."
                : "Ad-hoc tasks execute under Custom exploratory mode. Controlled conditions (A, B, C) require a registered task from the Benchmark Catalog."
            }
          >
            <div role="radiogroup" aria-label="Experimental condition" className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              {GROUPS.map(({ g, title, body }) => {
                const isControlled = g !== 'CUSTOM';
                const disabled = isControlled && !isRegisteredBenchmark;
                const active = form.group === g;
                return (
                  <motion.button
                    type="button"
                    key={g}
                    role="radio"
                    aria-checked={active}
                    disabled={disabled}
                    onClick={() => {
                      if (!disabled) set('group', g);
                    }}
                    whileHover={disabled ? {} : { y: -2 }}
                    whileTap={disabled ? {} : { scale: 0.99 }}
                    className={cn(
                      'relative rounded-card border p-4 text-left transition-colors',
                      disabled && 'opacity-40 cursor-not-allowed',
                      active ? 'border-brass/50 bg-brass/[0.07]' : 'hairline bg-black/20 hover:border-[color:var(--line-strong)]'
                    )}
                  >
                    <div className="mb-2 flex items-center justify-between">
                      <GroupBadge group={g} />
                      {active && <span className="h-2 w-2 rounded-full bg-brass" aria-hidden="true" />}
                      {disabled && <span className="text-[11px] text-muted font-mono">Catalog only</span>}
                    </div>
                    <div className="text-sm text-bone">{title}</div>
                    <p className="mt-1 text-[13px] text-muted">{body}</p>
                  </motion.button>
                );
              })}
            </div>
            {!draft && (
              <p className="mt-3 text-2xs text-muted">
                To run controlled conditions <span className="text-bone">Group A</span>, <span className="text-bone">Group B</span>, or <span className="text-bone">Group C</span>, load a benchmark task from the{' '}
                <button
                  type="button"
                  onClick={() => navigate('/tasks/catalog')}
                  className="text-brass underline hover:text-brass/80"
                >
                  Benchmark Catalog
                </button>.
              </p>
            )}
          </Panel>

          <Panel title="Operational planning budgets" description="Resource budgets utilized by heuristic and adaptive selectors for topology selection and pruning. Leave empty for unconstrained execution.">
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <Field label="Token budget" htmlFor="tok" error={errors.maxTokens} hint="Optional operational token ceiling">
                <Input id="tok" inputMode="numeric" value={form.maxTokens} onChange={(e) => set('maxTokens', e.target.value)} placeholder="No limit" />
              </Field>
              <Field label="Latency budget (seconds)" htmlFor="lat" error={errors.maxLatencySec} hint="Optional operational latency ceiling">
                <Input id="lat" inputMode="numeric" value={form.maxLatencySec} onChange={(e) => set('maxLatencySec', e.target.value)} placeholder="No limit" />
              </Field>
            </div>
          </Panel>
        </div>

        <div className="space-y-4 xl:sticky xl:top-20 xl:self-start">
          <Panel title="Execution" description="Review before running.">
            <dl className="space-y-2 text-[13px]">
              <div className="flex justify-between"><dt className="text-muted">Condition</dt><dd><GroupBadge group={form.group} /></dd></div>
              <div className="flex justify-between"><dt className="text-muted">Category</dt><dd className="text-bone">{form.category}</dd></div>
              <div className="flex justify-between"><dt className="text-muted">Complexity</dt><dd className="capitalize text-bone">{form.complexity}</dd></div>
              <div className="flex justify-between"><dt className="text-muted">Token budget</dt><dd className="num text-bone">{form.maxTokens || 'None'}</dd></div>
              <div className="flex justify-between"><dt className="text-muted">Latency limit</dt><dd className="num text-bone">{form.maxLatencySec ? `${form.maxLatencySec} s` : 'None'}</dd></div>
            </dl>
            <div className="mt-4 flex gap-2 rounded-card border hairline bg-black/20 p-3 text-2xs text-slateblue">
              <Info size={14} className="mt-0.5 shrink-0" aria-hidden="true" />
              Submitting initiates local multi-agent inference via Ollama and automatically streams live node transitions and telemetry in the Execution Monitor.
            </div>
            {isDemoTask && (
              <div className="mt-3 flex gap-2 rounded-card border border-status-warn/30 p-3 text-2xs text-status-warn">
                <AlertTriangle size={14} className="mt-0.5 shrink-0" aria-hidden="true" />
                This catalog entry is demo data. Its ID will be sent, but it is not a registered benchmark task.
              </div>
            )}
            <Button variant="primary" icon={Play} className="mt-4 w-full" disabled={!valid} loading={execute.isPending} onClick={() => { setTouched(true); if (valid) setConfirm(true); }}>
              {execute.isPending ? 'Validating…' : 'Execute task'}
            </Button>
            {!valid && touched && <p className="mt-2 text-2xs text-status-fail">Fix the highlighted fields first.</p>}

            {submitError && (
              <motion.div initial={{ opacity: 0, y: 4 }} animate={{ opacity: 1, y: 0 }} className="mt-4 rounded-card border border-status-fail/30 bg-status-fail/5 p-4 text-[13px] text-status-fail" role="alert">
                <div className="font-semibold mb-1">Execution request rejected</div>
                <div>{submitError}</div>
                {submitError.includes('400') && (
                  <p className="mt-2 text-2xs text-muted">
                    Controlled conditions (Groups A, B, C) require a registered task from the Benchmark Catalog. Use Custom mode for ad-hoc prompts.
                  </p>
                )}
                {submitError.includes('422') && (
                  <p className="mt-2 text-2xs text-muted">
                    The backend rejected the request schema. Verify that all required fields are populated correctly.
                  </p>
                )}
              </motion.div>
            )}
          </Panel>

          <AnimatePresence>
            {execute.isPending && (
              <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} className="glass-panel overflow-hidden rounded-card p-4">
                <p className="text-sm text-bone">Validating & initiating run</p>
                <p className="mt-1 text-2xs text-muted">Checking request validation rules and registering run on the backend…</p>
                <div className="mt-3 h-1 overflow-hidden rounded-full bg-white/[0.06]">
                  <motion.div className="h-full w-1/3 rounded-full bg-brass/70" animate={{ x: ['-100%', '300%'] }} transition={{ duration: 1.6, repeat: Infinity, ease: 'easeInOut' }} />
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </div>

      <Modal open={confirm} onClose={() => setConfirm(false)} title="Execute this task?">
        <p className="text-sm text-slateblue">The task runs under <span className="text-bone">Group {form.group === 'CUSTOM' ? 'custom' : form.group}</span>. This consumes model time and records a run in the backend.</p>
        <div className="mt-5 flex justify-end gap-2">
          <Button variant="ghost" onClick={() => setConfirm(false)}>Cancel</Button>
          <Button variant="primary" icon={Play} onClick={submit}>Execute task</Button>
        </div>
      </Modal>
    </div>
  );
}
