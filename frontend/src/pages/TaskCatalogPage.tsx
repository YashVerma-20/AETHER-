import { Search, SlidersHorizontal } from 'lucide-react';
import { useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Badge, SplitBadge } from '../components/ui/Badge';
import { Button } from '../components/ui/Button';
import { DataTable } from '../components/ui/DataTable';
import { Drawer } from '../components/ui/Drawer';
import { Input, Select } from '../components/ui/Field';
import { KeyValue } from '../components/ui/KeyValue';
import { PageHeader, Panel } from '../components/ui/Section';
import { EmptyState, QueryState } from '../components/ui/States';
import { useTasks } from '../hooks/queries';
import { useDraftStore } from '../store/draftStore';
import type { BenchmarkTask } from '../types/domain';
import { fmtInt, fmtMs } from '../utils/format';

const statusTone = { ready: 'ok', review_pending: 'warn', retired: 'neutral' } as const;
const statusLabel = { ready: 'Ready', review_pending: 'Human review pending', retired: 'Retired' } as const;

export default function TaskCatalogPage() {
  const tasks = useTasks();
  const setDraft = useDraftStore((s) => s.setTask);
  const navigate = useNavigate();
  const [q, setQ] = useState('');
  const [domain, setDomain] = useState('all');
  const [complexity, setComplexity] = useState('all');
  const [split, setSplit] = useState('all');
  const [showFilters, setShowFilters] = useState(false);
  const [open, setOpen] = useState<BenchmarkTask | null>(null);

  const rawTasks = tasks.data?.data;
  const all = useMemo(() => rawTasks ?? [], [rawTasks]);
  const domains = useMemo(() => Array.from(new Set(all.map((t) => t.domain))).sort(), [all]);
  const filtered = useMemo(
    () =>
      all.filter(
        (t) =>
          (domain === 'all' || t.domain === domain) &&
          (complexity === 'all' || t.complexity === complexity) &&
          (split === 'all' || t.split === split) &&
          (q === '' || `${t.taskId} ${t.title}`.toLowerCase().includes(q.toLowerCase())),
      ),
    [all, domain, complexity, split, q],
  );
  const counts = { calibration: all.filter((t) => t.split === 'calibration').length, held_out: all.filter((t) => t.split === 'held_out').length };

  const use = (t: BenchmarkTask) => {
    setDraft(t);
    navigate('/tasks/studio');
  };

  return (
    <div>
      <PageHeader title="Task catalog" lede="Registered benchmark tasks. The calibration split feeds historical learning; the held-out split never does." />
      <Panel
        title="Benchmark tasks"
        description={tasks.data ? `${filtered.length} of ${all.length} shown · ${counts.calibration} calibration · ${counts.held_out} held-out` : undefined}
        level="data"
        source={tasks.data?.source}
        actions={<Button size="sm" variant="ghost" icon={SlidersHorizontal} onClick={() => setShowFilters((v) => !v)} aria-expanded={showFilters} className="md:hidden">Filters</Button>}
      >
        <div className="mb-4 flex flex-col gap-3 md:flex-row md:items-center">
          <div className="relative md:w-72">
            <Search size={16} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-muted" aria-hidden="true" />
            <Input aria-label="Search tasks" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search by ID or title" className="pl-9" />
          </div>
          <div className={`${showFilters ? 'grid' : 'hidden'} grid-cols-1 gap-3 xs:grid-cols-3 md:flex`}>
                <Select aria-label="Domain" value={domain} onChange={(e) => setDomain(e.target.value)} className="md:w-40">
                  <option value="all">All domains</option>
                  {domains.map((d) => <option key={d}>{d}</option>)}
                </Select>
                <Select aria-label="Complexity" value={complexity} onChange={(e) => setComplexity(e.target.value)} className="md:w-40">
                  <option value="all">Any complexity</option>
                  <option value="low">Low</option>
                  <option value="medium">Medium</option>
                  <option value="high">High</option>
                </Select>
                <Select aria-label="Split" value={split} onChange={(e) => setSplit(e.target.value)} className="md:w-40">
                  <option value="all">All splits</option>
                  <option value="calibration">Calibration</option>
                  <option value="held_out">Held-out</option>
                </Select>
          </div>
        </div>
        <QueryState isLoading={tasks.isLoading} error={tasks.error} data={tasks.data?.data} onRetry={() => tasks.refetch()} rows={6}
          isEmpty={(d) => d.length === 0} empty={<EmptyState title="No tasks registered" body="The backend has not returned any benchmark tasks." />}>
          {() =>
            filtered.length === 0 ? (
              <EmptyState title="No tasks match these filters" action={<Button size="sm" onClick={() => { setQ(''); setDomain('all'); setComplexity('all'); setSplit('all'); }}>Clear filters</Button>} />
            ) : (
              <DataTable<BenchmarkTask>
                caption="Benchmark tasks"
                rows={filtered}
                rowKey={(t) => t.taskId}
                onRowClick={setOpen}
                columns={[
                  { key: 'id', header: 'Task ID', cell: (t) => <span className="num text-bone">{t.taskId}</span> },
                  { key: 'title', header: 'Title', cell: (t) => <span className="text-bone">{t.title}</span> },
                  { key: 'domain', header: 'Domain', cell: (t) => <span className="text-slateblue">{t.domain}</span>, hideBelow: 'md' },
                  { key: 'cx', header: 'Complexity', cell: (t) => <span className="capitalize text-slateblue">{t.complexity}</span>, hideBelow: 'lg' },
                  { key: 'split', header: 'Split', cell: (t) => <SplitBadge split={t.split} /> },
                  { key: 'status', header: 'Status', cell: (t) => <Badge tone={statusTone[t.status]}>{statusLabel[t.status]}</Badge>, hideBelow: 'sm' },
                ]}
              />
            )
          }
        </QueryState>
      </Panel>

      <Drawer open={open !== null} onClose={() => setOpen(null)} title={open?.title ?? 'Task'}>
        {open && (
          <div className="space-y-5">
            <div className="flex flex-wrap gap-2">
              <SplitBadge split={open.split} />
              <Badge tone={statusTone[open.status]}>{statusLabel[open.status]}</Badge>
              {tasks.data?.source === 'demo' && <Badge tone="brass">Demo task</Badge>}
            </div>
            <p className="text-sm leading-relaxed text-slateblue">{open.description}</p>
            <KeyValue
              items={[
                { k: 'Task ID', v: open.taskId },
                { k: 'Domain', v: open.domain },
                { k: 'Complexity', v: <span className="capitalize">{open.complexity}</span> },
                { k: 'Token budget', v: open.constraints.maxTokens === null ? 'None' : fmtInt(open.constraints.maxTokens) },
                { k: 'Latency limit', v: open.constraints.maxLatencyMs === null ? 'None' : fmtMs(open.constraints.maxLatencyMs) },
              ]}
            />
            {open.split === 'held_out' && (
              <p className="rounded-card border hairline bg-black/20 p-3 text-2xs text-slateblue">Held-out task. Its results are reported separately and are excluded from historical evidence.</p>
            )}
            <Button variant="primary" className="w-full" disabled={open.status !== 'ready'} onClick={() => use(open)}>
              {open.status === 'ready' ? 'Use in Task studio' : 'Not available for execution'}
            </Button>
          </div>
        )}
      </Drawer>
    </div>
  );
}
