import { motion } from 'framer-motion';
import type { ReactNode } from 'react';
import { revealProps, riseItem } from '../../animations/motion';
import { cn } from '../../utils/cn';
import { Surface } from './Surface';
import { DemoBadge } from './DemoBadge';
import type { DataSource } from '../../types/domain';

interface PanelProps {
  title: string;
  description?: string;
  actions?: ReactNode;
  level?: 'panel' | 'data';
  source?: DataSource | null;
  className?: string;
  bodyClassName?: string;
  children: ReactNode;
  id?: string;
}

/** Titled panel with a single scroll reveal. Data panels default to the near-opaque surface. */
export function Panel({ title, description, actions, level = 'panel', source, className, bodyClassName, children, id }: PanelProps) {
  return (
    <motion.section variants={riseItem} {...revealProps} id={id} className={cn('min-w-0', className)}>
      <Surface level={level} className="h-full p-5 sm:p-6">
        <header className="mb-4 flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-[15px] text-bone">{title}</h2>
              {source === 'demo' && <DemoBadge />}
            </div>
            {description && <p className="mt-0.5 text-[13px] text-muted">{description}</p>}
          </div>
          {actions && <div className="flex shrink-0 items-center gap-2">{actions}</div>}
        </header>
        <div className={bodyClassName}>{children}</div>
      </Surface>
    </motion.section>
  );
}

export function PageHeader({ title, lede, actions }: { title: string; lede?: string; actions?: ReactNode }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div className="max-w-2xl">
        <h1 className="font-serif text-3xl leading-tight text-bone sm:text-display">{title}</h1>
        {lede && <p className="mt-2 text-[15px] leading-relaxed text-slateblue">{lede}</p>}
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </div>
  );
}
