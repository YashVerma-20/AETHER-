import { motion, type HTMLMotionProps } from 'framer-motion';
import { forwardRef } from 'react';
import { cn } from '../../utils/cn';

type Level = 'chrome' | 'panel' | 'data';
const levelClass: Record<Level, string> = { chrome: 'glass-chrome', panel: 'glass-panel', data: 'surface-data' };

export interface SurfaceProps extends HTMLMotionProps<'div'> {
  /** chrome = strongest glass, panel = frosted, data = near-opaque (use for charts/tables/logs) */
  level?: Level;
  interactive?: boolean;
}

export const Surface = forwardRef<HTMLDivElement, SurfaceProps>(function Surface(
  { level = 'panel', interactive = false, className, ...rest },
  ref,
) {
  return (
    <motion.div
      ref={ref}
      className={cn(levelClass[level], 'rounded-panel', interactive && 'transition-colors hover:border-[color:var(--line-strong)]', className)}
      whileHover={interactive ? { y: -2 } : undefined}
      transition={{ duration: 0.18 }}
      {...rest}
    />
  );
});
