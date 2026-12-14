import { motion } from 'framer-motion';

export function Wordmark({ collapsed }: { collapsed: boolean }) {
  return (
    <div className="flex items-center gap-3 px-2">
      <svg width="30" height="30" viewBox="0 0 32 32" aria-hidden="true" className="shrink-0">
        <circle cx="16" cy="16" r="10" fill="none" stroke="#E8E4DA" strokeWidth="1.4" />
        <circle cx="16" cy="16" r="3.2" fill="#C9A86A" />
        <circle cx="23.5" cy="9.5" r="2" fill="#8FA3B8" />
        <circle cx="8.5" cy="21.5" r="1.4" fill="#8FA3B8" opacity="0.6" />
      </svg>
      <motion.div
        initial={false}
        animate={{ opacity: collapsed ? 0 : 1, x: collapsed ? -6 : 0 }}
        transition={{ duration: 0.2 }}
        className="overflow-hidden whitespace-nowrap"
        aria-hidden={collapsed}
      >
        <div className="font-serif text-[22px] leading-none tracking-[0.02em] text-bone">Aether</div>
        <div className="mt-0.5 text-2xs text-muted">Research workstation</div>
      </motion.div>
    </div>
  );
}
