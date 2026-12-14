import type { ReactNode } from 'react';

export function KeyValue({ items }: { items: Array<{ k: string; v: ReactNode }> }) {
  return (
    <dl className="grid grid-cols-1 gap-x-6 gap-y-3 text-sm xs:grid-cols-2">
      {items.map((it) => (
        <div key={it.k} className="min-w-0">
          <dt className="text-2xs text-muted">{it.k}</dt>
          <dd className="num mt-0.5 truncate text-bone">{it.v}</dd>
        </div>
      ))}
    </dl>
  );
}
