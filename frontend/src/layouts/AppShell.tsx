import { AnimatePresence, motion } from 'framer-motion';
import { useEffect } from 'react';
import { useLocation, useOutlet } from 'react-router-dom';
import { pageVariants } from '../animations/motion';
import { Sidebar } from './Sidebar';
import { TopBar } from './TopBar';

export function AppShell() {
  const location = useLocation();
  const outlet = useOutlet();
  const pageKey = location.pathname.split('/').slice(0, 2).join('/') + (location.pathname.startsWith('/tasks') ? location.pathname : '');

  useEffect(() => {
    window.scrollTo({ top: 0 });
  }, [pageKey]);

  return (
    <div className="ambient relative flex min-h-screen">
      <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-[60] focus:rounded-control focus:bg-bone focus:px-3 focus:py-2 focus:text-ink-950">
        Skip to content
      </a>
      <Sidebar />
      <div className="relative z-10 flex min-w-0 flex-1 flex-col">
        <TopBar />
        <main id="main" className="mx-auto w-full max-w-[1440px] flex-1 px-3 pb-16 pt-6 sm:px-6 lg:px-8">
          <AnimatePresence mode="wait" initial={false}>
            <motion.div key={pageKey} variants={pageVariants} initial="initial" animate="animate" exit="exit">
              {outlet}
            </motion.div>
          </AnimatePresence>
        </main>
      </div>
    </div>
  );
}
