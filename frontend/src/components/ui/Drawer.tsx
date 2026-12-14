import { AnimatePresence, motion } from 'framer-motion';
import { X } from 'lucide-react';
import { useEffect, type ReactNode } from 'react';
import { createPortal } from 'react-dom';
import { drawerVariants, fadeVariants, modalVariants } from '../../animations/motion';

function useEscape(open: boolean, onClose: () => void) {
  useEffect(() => {
    if (!open) return;
    const h = (e: KeyboardEvent) => e.key === 'Escape' && onClose();
    window.addEventListener('keydown', h);
    return () => window.removeEventListener('keydown', h);
  }, [open, onClose]);
}

export function Drawer({ open, onClose, title, children }: { open: boolean; onClose: () => void; title: string; children: ReactNode }) {
  useEscape(open, onClose);
  return createPortal(
    <AnimatePresence>
      {open && (
        <div className="fixed inset-0 z-50">
          <motion.div variants={fadeVariants} initial="initial" animate="animate" exit="exit" className="absolute inset-0 bg-black/50" onClick={onClose} />
          <motion.aside
            role="dialog"
            aria-modal="true"
            aria-label={title}
            variants={drawerVariants}
            initial="initial"
            animate="animate"
            exit="exit"
            className="glass-chrome absolute inset-y-0 right-0 flex w-full max-w-md flex-col rounded-l-panel"
          >
            <header className="flex items-center justify-between border-b hairline px-5 py-4">
              <h2 className="font-serif text-xl">{title}</h2>
              <button onClick={onClose} aria-label="Close" className="rounded-control p-1.5 text-slateblue hover:bg-white/5 hover:text-bone">
                <X size={18} />
              </button>
            </header>
            <div className="flex-1 overflow-y-auto p-5">{children}</div>
          </motion.aside>
        </div>
      )}
    </AnimatePresence>,
    document.body,
  );
}

export function Modal({ open, onClose, title, children }: { open: boolean; onClose: () => void; title: string; children: ReactNode }) {
  useEscape(open, onClose);
  return createPortal(
    <AnimatePresence>
      {open && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <motion.div variants={fadeVariants} initial="initial" animate="animate" exit="exit" className="absolute inset-0 bg-black/55" onClick={onClose} />
          <motion.div
            role="dialog"
            aria-modal="true"
            aria-label={title}
            variants={modalVariants}
            initial="initial"
            animate="animate"
            exit="exit"
            className="glass-chrome relative w-full max-w-lg rounded-panel p-6"
          >
            <div className="mb-4 flex items-center justify-between">
              <h2 className="font-serif text-xl">{title}</h2>
              <button onClick={onClose} aria-label="Close" className="rounded-control p-1.5 text-slateblue hover:bg-white/5 hover:text-bone">
                <X size={18} />
              </button>
            </div>
            {children}
          </motion.div>
        </div>
      )}
    </AnimatePresence>,
    document.body,
  );
}
