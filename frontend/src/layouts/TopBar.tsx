import { ChevronRight, Menu } from 'lucide-react';
import { Link, useLocation } from 'react-router-dom';
import { env } from '../config/env';
import { useHealth, useModels } from '../hooks/queries';
import { useUiStore } from '../store/uiStore';
import { DemoBadge } from '../components/ui/DemoBadge';
import { findNav } from './navigation';

function StatusDot({ state }: { state: 'up' | 'down' | 'unknown' }) {
  const cls = state === 'up' ? 'bg-status-ok' : state === 'down' ? 'bg-status-fail' : 'bg-ink-500';
  return <span className={`h-2 w-2 rounded-full ${cls}`} aria-hidden="true" />;
}

export function TopBar() {
  const { pathname } = useLocation();
  const setMobile = useUiStore((s) => s.setMobileNav);
  const nav = findNav(pathname);
  const health = useHealth();
  const models = useModels();
  const api = health.data?.find((h) => h.service === 'FastAPI');
  const apiState = health.isLoading ? 'unknown' : (api?.status ?? 'unknown');
  const runId = pathname.split('/')[2];
  const showRun = nav && runId && !pathname.startsWith('/tasks');

  const modelsLabel = models.data
    ? `${models.data.data.filter((m) => m.available).length}/${models.data.data.length} models`
    : models.error
      ? 'Models unknown'
      : 'Checking models';

  return (
    <header className="glass-chrome sticky top-3 z-20 mx-3 flex h-14 items-center gap-3 rounded-panel px-3 sm:px-4 lg:ml-3">
      <button onClick={() => setMobile(true)} aria-label="Open navigation" className="rounded-control p-2 text-slateblue hover:bg-white/5 lg:hidden">
        <Menu size={18} />
      </button>
      <nav aria-label="Breadcrumb" className="flex min-w-0 items-center gap-1.5 text-[13px]">
        <span className="hidden text-muted sm:inline">{nav?.section.title ?? 'Aether'}</span>
        <ChevronRight size={14} className="hidden text-ink-500 sm:inline" aria-hidden="true" />
        {showRun ? (
          <>
            <Link to={nav?.item.to ?? "/"} className="truncate text-slateblue hover:text-bone">{nav?.item.label}</Link>
            <ChevronRight size={14} className="text-ink-500" aria-hidden="true" />
            <span className="num truncate text-bone">{decodeURIComponent(runId)}</span>
          </>
        ) : (
          <span className="truncate text-bone">{nav?.item.label ?? 'Not found'}</span>
        )}
      </nav>
      <div className="ml-auto flex items-center gap-2 sm:gap-3">
        {env.useDemoData && <span className="hidden md:inline"><DemoBadge label="Demo mode on" /></span>}
        <span className="hidden items-center gap-2 rounded-full border hairline px-2.5 py-1 text-2xs text-slateblue sm:inline-flex" title="Model availability">
          {models.data?.source === 'demo' && <span className="text-brass">demo ·</span>}
          {modelsLabel}
        </span>
        <Link to="/system" className="inline-flex items-center gap-2 rounded-full border hairline px-2.5 py-1 text-2xs text-slateblue hover:text-bone" title={api?.detail ?? undefined}>
          <StatusDot state={apiState} />
          {apiState === 'up' ? 'Backend reachable' : apiState === 'down' ? 'Backend offline' : 'Checking backend'}
        </Link>
      </div>
    </header>
  );
}
