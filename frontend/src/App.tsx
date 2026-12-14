import { MotionConfig } from 'framer-motion';
import { lazy, Suspense } from 'react';
import { createBrowserRouter, Navigate, RouterProvider } from 'react-router-dom';
import { SkeletonBlock } from './components/ui/States';
import { AppShell } from './layouts/AppShell';

const DashboardPage = lazy(() => import('./pages/DashboardPage'));
const TaskStudioPage = lazy(() => import('./pages/TaskStudioPage'));
const TaskCatalogPage = lazy(() => import('./pages/TaskCatalogPage'));
const ExecutionMonitorPage = lazy(() => import('./pages/ExecutionMonitorPage'));
const TopologyPage = lazy(() => import('./pages/TopologyPage'));
const AdaptivePage = lazy(() => import('./pages/AdaptivePage'));
const HistoryPage = lazy(() => import('./pages/HistoryPage'));
const EvaluationPage = lazy(() => import('./pages/EvaluationPage'));
const ReportsPage = lazy(() => import('./pages/ReportsPage'));
const SystemPage = lazy(() => import('./pages/SystemPage'));
const NotFoundPage = lazy(() => import('./pages/NotFoundPage'));

const page = (el: JSX.Element) => (
  <Suspense fallback={<div className="glass-panel rounded-panel p-6"><SkeletonBlock rows={5} /></div>}>{el}</Suspense>
);

const router = createBrowserRouter([
  {
    path: '/',
    element: <AppShell />,
    children: [
      { index: true, element: <Navigate to="/dashboard" replace /> },
      { path: 'dashboard', element: page(<DashboardPage />) },
      { path: 'tasks', element: <Navigate to="/tasks/studio" replace /> },
      { path: 'tasks/studio', element: page(<TaskStudioPage />) },
      { path: 'tasks/catalog', element: page(<TaskCatalogPage />) },
      { path: 'execution/:runId?', element: page(<ExecutionMonitorPage />) },
      { path: 'topology/:runId?', element: page(<TopologyPage />) },
      { path: 'adaptive', element: page(<AdaptivePage />) },
      { path: 'history', element: page(<HistoryPage />) },
      { path: 'evaluation/:runId?', element: page(<EvaluationPage />) },
      { path: 'reports/:runId?', element: page(<ReportsPage />) },
      { path: 'system', element: page(<SystemPage />) },
      { path: '*', element: page(<NotFoundPage />) },
    ],
  },
]);

export default function App() {
  return (
    <MotionConfig reducedMotion="user">
      <RouterProvider router={router} />
    </MotionConfig>
  );
}
