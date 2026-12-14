import type { Transition, Variants } from 'framer-motion';

/** Central motion tokens. Every animation in the app derives from these. */
export const duration = { instant: 0.12, fast: 0.18, base: 0.26, slow: 0.42, chart: 0.9 } as const;
export const ease = {
  out: [0.22, 1, 0.36, 1] as const,
  inOut: [0.65, 0, 0.35, 1] as const,
  standard: [0.4, 0, 0.2, 1] as const,
};
export const spring: Transition = { type: 'spring', stiffness: 380, damping: 34, mass: 0.8 };

export const pageVariants: Variants = {
  initial: { opacity: 0, y: 8 },
  animate: { opacity: 1, y: 0, transition: { duration: duration.base, ease: ease.out } },
  exit: { opacity: 0, y: -4, transition: { duration: duration.fast, ease: ease.standard } },
};

export const staggerContainer: Variants = {
  initial: {},
  animate: { transition: { staggerChildren: 0.05, delayChildren: 0.04 } },
};

export const riseItem: Variants = {
  initial: { opacity: 0, y: 10 },
  animate: { opacity: 1, y: 0, transition: { duration: duration.base, ease: ease.out } },
};

export const drawerVariants: Variants = {
  initial: { x: '100%' },
  animate: { x: 0, transition: { duration: duration.slow, ease: ease.out } },
  exit: { x: '100%', transition: { duration: duration.base, ease: ease.inOut } },
};

export const mobileNavVariants: Variants = {
  initial: { x: '-100%' },
  animate: { x: 0, transition: { duration: duration.slow, ease: ease.out } },
  exit: { x: '-100%', transition: { duration: duration.base, ease: ease.inOut } },
};

export const modalVariants: Variants = {
  initial: { opacity: 0, scale: 0.97, y: 8 },
  animate: { opacity: 1, scale: 1, y: 0, transition: { duration: duration.base, ease: ease.out } },
  exit: { opacity: 0, scale: 0.98, transition: { duration: duration.fast } },
};

export const fadeVariants: Variants = {
  initial: { opacity: 0 },
  animate: { opacity: 1, transition: { duration: duration.fast } },
  exit: { opacity: 0, transition: { duration: duration.fast } },
};

/** Scroll reveal: used once per section, not on every element. */
export const revealProps = {
  initial: 'initial',
  whileInView: 'animate',
  viewport: { once: true, margin: '-60px' },
} as const;
