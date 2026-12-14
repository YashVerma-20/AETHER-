import { RefreshCw } from 'lucide-react';
import { env } from '../config/env';
import { ENDPOINTS } from '../api/endpoints';
import { Badge, ServiceBadge } from '../components/ui/Badge';
import { Button } from '../components/ui/Button';
import { DataTable } from '../components/ui/DataTable';
import { KeyValue } from '../components/ui/KeyValue';
import { PageHeader, Panel } from '../components/ui/Section';
import { EmptyState, ErrorState, SkeletonBlock } from '../components/ui/States';
import { useHealth, useModels, useSystemLogs } from '../hooks/queries';
import type { HealthStatus } from '../types/domain';
import { fmtMs, fmtTime } from '../utils/format';

export default function SystemPage() {
  const health = useHealth();
  const models = useModels();
  const logs = useSystemLogs();

  return (
    <div>
      <PageHeader
        title="System diagnostics"
        lede="Only checks that actually ran are shown. Nothing here is assumed healthy."
        actions={<Button size="sm" icon={RefreshCw} loading={health.isFetching} onClick={() => health.refetch()}>Re-run checks</Button>}
      />
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
        <Panel title="Service checks" description="Polled every 30 seconds." level="data" className="xl:col-span-2">
          {health.isLoading ? <SkeletonBlock rows={3} /> : (
            <DataTable<HealthStatus>
              caption="Service checks"
              rows={health.data ?? []}
              rowKey={(h) => h.service}
              columns={[
                { key: 's', header: 'Service', cell: (h) => <span className="text-bone">{h.service}</span> },
                { key: 'st', header: 'Status', cell: (h) => <ServiceBadge state={h.status} /> },
                { key: 'l', header: 'Response time', cell: (h) => <span className={h.latencyMs === null ? 'text-muted' : 'num text-slateblue'}>{fmtMs(h.latencyMs)}</span>, hideBelow: 'sm' },
                { key: 'd', header: 'Detail', cell: (h) => <span className="line-clamp-1 font-mono text-2xs text-muted">{h.detail ?? '—'}</span>, hideBelow: 'md' },
                { key: 't', header: 'Checked', cell: (h) => <span className="text-2xs text-muted">{fmtTime(h.checkedAt)}</span>, hideBelow: 'lg' },
              ]}
            />
          )}
          <p className="mt-3 text-2xs text-muted">Ollama and model availability have no backend endpoint yet; they are shown below only when one exists.</p>
        </Panel>

        <Panel title="Models" level="data" source={models.data?.source}>
          {models.isLoading ? <SkeletonBlock /> : models.error ? <ErrorState error={models.error} compact /> : (
            <ul className="space-y-2">
              {models.data?.data.map((m) => (
                <li key={m.name} className="flex items-center justify-between text-sm">
                  <span className="font-mono text-[13px] text-bone">{m.name}</span>
                  <Badge tone={m.available ? 'ok' : 'fail'}>{m.available ? 'Available' : 'Unavailable'}</Badge>
                </li>
              ))}
            </ul>
          )}
        </Panel>

        <Panel title="Configuration" description="Frontend runtime settings. No secrets are read or shown." level="data">
          <KeyValue items={[
            { k: 'API base URL', v: env.apiBaseUrl },
            { k: 'Demo data fallback', v: env.useDemoData ? 'On' : 'Off' },
            { k: 'Build mode', v: import.meta.env.MODE },
          ]} />
        </Panel>

        <Panel title="Endpoint coverage" description="What the frontend needs versus what the backend confirms." level="data" className="xl:col-span-2">
          <ul className="grid grid-cols-1 gap-2 md:grid-cols-2">
            {Object.values(ENDPOINTS).map((e) => (
              <li key={e.key} className="flex items-center justify-between gap-3 rounded-control border hairline bg-black/20 px-3 py-2">
                <span className="min-w-0 truncate font-mono text-2xs text-bone">{e.method} {e.path}</span>
                <Badge tone={e.exists ? 'ok' : 'warn'}>{e.exists ? 'Confirmed' : 'Required'}</Badge>
              </li>
            ))}
          </ul>
        </Panel>

        <Panel title="Error and warning log" level="data" source={logs.data?.source} className="xl:col-span-2">
          {logs.isLoading ? <SkeletonBlock /> : logs.error ? <ErrorState error={logs.error} compact /> : (() => {
            const rows = (logs.data?.data ?? []).filter((l) => l.level !== 'info');
            if (rows.length === 0) return <EmptyState compact title="No warnings or errors" />;
            return (
              <ol className="max-h-72 space-y-1 overflow-y-auto font-mono text-xs">
                {rows.map((l, i) => (
                  <li key={i} className="grid grid-cols-[auto_auto_1fr] gap-3 px-2 py-1">
                    <span className="text-muted">{fmtTime(l.at)}</span>
                    <span className={l.level === 'error' ? 'text-status-fail' : 'text-status-warn'}>{l.level.toUpperCase()}</span>
                    <span className="text-bone/90">{l.message}</span>
                  </li>
                ))}
              </ol>
            );
          })()}
        </Panel>
      </div>
    </div>
  );
}
