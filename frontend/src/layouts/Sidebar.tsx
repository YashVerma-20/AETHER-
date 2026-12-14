import { AnimatePresence, motion } from 'framer-motion';
import { PanelLeftClose, PanelLeftOpen, X } from 'lucide-react';
import { NavLink, useLocation } from 'react-router-dom';
import { ease, fadeVariants, mobileNavVariants } from '../animations/motion';
import { useUiStore } from '../store/uiStore';
import { cn } from '../utils/cn';
import { NAV, type NavItem } from './navigation';
import { Wordmark } from './Wordmark';

function NavEntry({ item, collapsed, onNavigate }: { item: NavItem; collapsed: boolean; onNavigate?: () => void }) {
  const { pathname } = useLocation();
  const active = pathname === item.match || pathname.startsWith(`${item.match}/`);
  const Icon = item.icon;
  return (
    <NavLink
      to={item.to}
      onClick={onNavigate}
      aria-current={active ? 'page' : undefined}
      className={cn(
        'group relative flex h-10 items-center gap-3 rounded-control px-3 text-sm transition-colors',
        active ? 'text-bone' : 'text-slateblue hover:bg-white/[0.04] hover:text-bone',
      )}
    >
      {active && (
        <motion.span
          layoutId="nav-active"
          className="absolute inset-0 rounded-control border border-brass/25 bg-brass/[0.09]"
          transition={{ type: 'spring', stiffness: 400, damping: 36 }}
        />
      )}
      {active && <motion.span layoutId="nav-bar" className="absolute left-0 top-2 h-6 w-[2px] rounded-full bg-brass" />}
      <Icon size={18} className={cn('relative shrink-0 transition-transform group-hover:scale-105', active && 'text-brass')} aria-hidden="true" />
      <span className={cn('relative truncate transition-opacity', collapsed && 'pointer-events-none opacity-0')}>{item.label}</span>
      {collapsed && (
        <span
          role="tooltip"
          className="glass-chrome pointer-events-none absolute left-full z-40 ml-3 whitespace-nowrap rounded-control px-2.5 py-1.5 text-xs text-bone opacity-0 transition-opacity duration-150 group-hover:opacity-100 group-focus-visible:opacity-100"
        >
          {item.label}
        </span>
      )}
    </NavLink>
  );
}

function NavList({ collapsed, onNavigate }: { collapsed: boolean; onNavigate?: () => void }) {
  return (
    <nav aria-label="Main" className={cn('flex flex-1 flex-col gap-5 px-3 py-2', !collapsed && 'overflow-y-auto')}>
      {NAV.map((section) => (
        <div key={section.title}>
          <div className={cn('mb-1.5 px-3 text-2xs text-muted transition-opacity', collapsed && 'opacity-0')}>{section.title}</div>
          <div className="space-y-0.5">
            {section.items.map((item) => (
              <NavEntry key={item.to} item={item} collapsed={collapsed} onNavigate={onNavigate} />
            ))}
          </div>
        </div>
      ))}
    </nav>
  );
}

export function Sidebar() {
  const collapsed = useUiStore((s) => s.sidebarCollapsed);
  const toggle = useUiStore((s) => s.toggleSidebar);
  const mobileOpen = useUiStore((s) => s.mobileNavOpen);
  const setMobile = useUiStore((s) => s.setMobileNav);

  return (
    <>
      <motion.aside
        initial={false}
        animate={{ width: collapsed ? 76 : 256 }}
        transition={{ duration: 0.32, ease: ease.out }}
        className="glass-chrome sticky top-3 z-30 m-3 mr-0 hidden h-[calc(100vh-24px)] shrink-0 flex-col rounded-panel py-5 lg:flex"
      >
        <div className="mb-5 px-3"><Wordmark collapsed={collapsed} /></div>
        <NavList collapsed={collapsed} />
        <div className="px-3 pt-3">
          <button
            onClick={toggle}
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            aria-expanded={!collapsed}
            className="flex h-9 w-full items-center gap-3 rounded-control px-3 text-[13px] text-slateblue hover:bg-white/[0.04] hover:text-bone"
          >
            {collapsed ? <PanelLeftOpen size={18} aria-hidden="true" /> : <PanelLeftClose size={18} aria-hidden="true" />}
            <span className={cn('transition-opacity', collapsed && 'opacity-0')}>Collapse</span>
          </button>
        </div>
      </motion.aside>

      <AnimatePresence>
        {mobileOpen && (
          <div className="fixed inset-0 z-50 lg:hidden">
            <motion.div variants={fadeVariants} initial="initial" animate="animate" exit="exit" className="absolute inset-0 bg-black/55" onClick={() => setMobile(false)} />
            <motion.aside
              variants={mobileNavVariants}
              initial="initial"
              animate="animate"
              exit="exit"
              className="glass-chrome absolute inset-y-0 left-0 flex w-[280px] flex-col rounded-r-panel pb-[max(1.25rem,env(safe-area-inset-bottom))] pt-[max(1.25rem,env(safe-area-inset-top))]"
              aria-label="Navigation"
            >
              <div className="mb-5 flex items-center justify-between px-3">
                <Wordmark collapsed={false} />
                <button onClick={() => setMobile(false)} aria-label="Close navigation" className="rounded-control p-2 text-slateblue hover:bg-white/5">
                  <X size={18} />
                </button>
              </div>
              <NavList collapsed={false} onNavigate={() => setMobile(false)} />
            </motion.aside>
          </div>
        )}
      </AnimatePresence>
    </>
  );
}
