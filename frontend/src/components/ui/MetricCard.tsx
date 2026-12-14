import { motion } from 'framer-motion';
import type { LucideIcon } from 'lucide-react';
import type { ReactNode } from 'react';
import { riseItem } from '../../animations/motion';
import { cn } from '../../utils/cn';
import { NOT_MEASURED } from '../../utils/format';

interface Props {
  label: string;
  value: string;
  hint?: ReactNode;
  icon?: LucideIcon;
  emphasis?: boolean;
}

export function MetricCard({ label, value, hint, icon: Icon, emphasis }: Props) {
  const missing = value === NOT_MEASURED;
  return (
    <motion.div variants={riseItem} className={cn('glass-panel rounded-card p-4', emphasis && 'border-brass/30')}>
      <div className="flex items-center justify-between text-[13px] text-slateblue">
        <span>{label}</span>
        {Icon && <Icon size={15} aria-hidden="true" className={emphasis ? 'text-brass' : 'text-slateblue'} />}
      </div>
      <div className={cn('num mt-2', missing ? 'text-base text-muted' : 'font-serif text-[28px] leading-none text-bone')}>{value}</div>
      {hint && <div className="mt-2 text-2xs text-muted">{hint}</div>}
    </motion.div>
  );
}
