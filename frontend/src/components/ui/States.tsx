import { motion } from 'framer-motion';
import { AlertOctagon, Inbox, PlugZap, RefreshCw } from 'lucide-react';
import type { ReactNode } from 'react';
import { EndpointUnavailableError } from '../../api/client';
import { ENDPOINTS } from '../../api/endpoints';
import { fadeVariants } from '../../animations/motion';
import { cn } from '../../utils/cn';
import { Button } from './Button';

export function Skeleton({ className }: { className?: string }) {
  return <div className={cn('animate-pulse rounded-control bg-white/[0.05] motion-reduce:animate-none', className)} aria-hidden="true" />;
}

export function SkeletonBlock({ rows = 3 }: { rows?: number }) {
  return (
    <div className="space-y-3" role="status" aria-label="Loading">
      {Array.from({ length: rows }, (_, i) => (
        <Skeleton key={i} className={i === 0 ? 'h-6 w-1/3' : 'h-4 w-full'} />
      ))}
    </div>
  );
}

interface StateProps {
  title: string;
  body?: ReactNode;
  action?: ReactNode;
  icon?: typeof Inbox;
  compact?: boolean;
}

export function EmptyState({ title, body, action, icon: Icon = Inbox, compact }: StateProps) {
  return (
    <motion.div variants={fadeVariants} initial="initial" animate="animate" className={cn('flex flex-col items-center text-center', compact ? 'py-6' : 'py-12')}>
      <Icon size={22} className="mb-3 text-slateblue" aria-hidden="true" />
      <p className="text-sm text-bone">{title}</p>
      {body && <div className="mt-1 max-w-md text-[13px] text-muted">{body}</div>}
      {action && <div className="mt-4">{action}</div>}
    </motion.div>
  );
}

export function ErrorState({ error, onRetry, compact }: { error: unknown; onRetry?: () => void; compact?: boolean }) {
  if (error instanceof EndpointUnavailableError) {
    const ep = ENDPOINTS[error.endpoint];
    return (
      <EmptyState
        compact={compact}
        icon={PlugZap}
        title="This view needs a backend endpoint that does not exist yet"
        body={
          <>
            Required: <code className="font-mono text-bone">{ep.method} {ep.path}</code>. See API_INTEGRATION_GUIDE.md.
          </>
        }
      />
    );
  }
  const message = error instanceof Error ? error.message : 'Something went wrong.';
  return (
    <EmptyState
      compact={compact}
      icon={AlertOctagon}
      title="Could not load this data"
      body={message}
      action={onRetry && <Button size="sm" icon={RefreshCw} onClick={onRetry}>Try again</Button>}
    />
  );
}

/** Wraps query states so every page handles loading/error/empty identically. */
export function QueryState<T>({
  isLoading,
  error,
  data,
  onRetry,
  isEmpty,
  empty,
  rows,
  children,
}: {
  isLoading: boolean;
  error: unknown;
  data: T | undefined | null;
  onRetry?: () => void;
  isEmpty?: (d: T) => boolean;
  empty?: ReactNode;
  rows?: number;
  children: (d: T) => ReactNode;
}) {
  if (isLoading) return <SkeletonBlock rows={rows} />;
  if (error) return <ErrorState error={error} onRetry={onRetry} />;
  if (data === undefined || data === null || (isEmpty && isEmpty(data)))
    return <>{empty ?? <EmptyState title="Nothing here yet" />}</>;
  return <>{children(data)}</>;
}
