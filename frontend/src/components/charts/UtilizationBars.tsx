import { motion } from 'framer-motion';
import type { AgentRole } from '../../types/domain';
import { roleLabel } from '../../utils/format';

export function UtilizationBars({ items }: { items: Array<{ role: AgentRole; invocations: number }> }) {
  const max = Math.max(1, ...items.map((i) => i.invocations));
  return (
    <ul className="space-y-3">
      {items.map((it, i) => (
        <li key={it.role}>
          <div className="mb-1 flex justify-between text-[13px]">
            <span className="text-bone">{roleLabel[it.role]}</span>
            <span className="num text-slateblue">{it.invocations}</span>
          </div>
          <div className="h-1.5 overflow-hidden rounded-full bg-white/[0.06]">
            <motion.div
              className="h-full rounded-full bg-slateblue"
              initial={{ width: 0 }}
              whileInView={{ width: `${(it.invocations / max) * 100}%` }}
              viewport={{ once: true }}
              transition={{ duration: 0.7, delay: i * 0.06, ease: [0.22, 1, 0.36, 1] }}
            />
          </div>
        </li>
      ))}
    </ul>
  );
}
