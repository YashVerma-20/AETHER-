import {
  Activity, BrainCircuit, ClipboardCheck, FileText, FlaskConical, GaugeCircle, History, LayoutDashboard, LibraryBig, Network, type LucideIcon,
} from 'lucide-react';

export interface NavItem {
  to: string;
  label: string;
  icon: LucideIcon;
  /** Pages that accept a :runId keep the param under this base path. */
  match: string;
}
export interface NavSection {
  title: string;
  items: NavItem[];
}

export const NAV: NavSection[] = [
  { title: 'Overview', items: [{ to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard, match: '/dashboard' }] },
  {
    title: 'Execution',
    items: [
      { to: '/tasks/studio', label: 'Task studio', icon: FlaskConical, match: '/tasks/studio' },
      { to: '/tasks/catalog', label: 'Task catalog', icon: LibraryBig, match: '/tasks/catalog' },
      { to: '/execution', label: 'Execution monitor', icon: Activity, match: '/execution' },
      { to: '/topology', label: 'Collaboration topology', icon: Network, match: '/topology' },
    ],
  },
  {
    title: 'Intelligence',
    items: [
      { to: '/adaptive', label: 'Adaptive intelligence', icon: BrainCircuit, match: '/adaptive' },
      { to: '/history', label: 'Historical performance', icon: History, match: '/history' },
    ],
  },
  {
    title: 'Evaluation',
    items: [
      { to: '/evaluation', label: 'Evaluation center', icon: ClipboardCheck, match: '/evaluation' },
      { to: '/reports', label: 'Execution reports', icon: FileText, match: '/reports' },
    ],
  },
  { title: 'System', items: [{ to: '/system', label: 'System diagnostics', icon: GaugeCircle, match: '/system' }] },
];

export const findNav = (pathname: string): { section: NavSection; item: NavItem } | null => {
  for (const section of NAV) {
    const item = section.items.find((i) => pathname === i.match || pathname.startsWith(`${i.match}/`));
    if (item) return { section, item };
  }
  return null;
};
