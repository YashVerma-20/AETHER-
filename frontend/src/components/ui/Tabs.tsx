import { motion } from 'framer-motion';
import { useId } from 'react';
import { cn } from '../../utils/cn';

export interface TabItem<K extends string> {
  key: K;
  label: string;
}

export function Tabs<K extends string>({ items, value, onChange, className }: { items: TabItem<K>[]; value: K; onChange: (k: K) => void; className?: string }) {
  const id = useId();
  return (
    <div role="tablist" className={cn('inline-flex rounded-control border hairline bg-black/20 p-1', className)}>
      {items.map((it) => {
        const active = it.key === value;
        return (
          <button
            key={it.key}
            role="tab"
            aria-selected={active}
            onClick={() => onChange(it.key)}
            className={cn('relative rounded-[7px] px-3 py-1.5 text-[13px] transition-colors', active ? 'text-ink-950' : 'text-slateblue hover:text-bone')}
          >
            {active && (
              <motion.span layoutId={`tab-${id}`} className="absolute inset-0 rounded-[7px] bg-bone" transition={{ type: 'spring', stiffness: 420, damping: 36 }} />
            )}
            <span className="relative">{it.label}</span>
          </button>
        );
      })}
    </div>
  );
}
