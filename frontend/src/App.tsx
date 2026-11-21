import React, { lazy, Suspense } from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import MainLayout from './components/layout/MainLayout';
import { ToastProvider } from './components/ui/Toast';
import { Skeleton } from './components/ui/Skeleton';

const Workspace = lazy(() => import('./pages/Workspace'));
const ProjectList = lazy(() => import('./pages/ProjectList'));
const Dashboard = lazy(() => import('./pages/Dashboard'));

const PageLoader = () => (
  <div className="h-full flex flex-col p-6 space-y-4">
    <Skeleton height={50} />
    <Skeleton lines={4} />
  </div>
);

function App() {
  return (
    <ToastProvider>
      <BrowserRouter>
        <Suspense fallback={<PageLoader />}>
          <Routes>
            <Route path="/" element={<MainLayout />}>
              <Route index element={<Navigate to="/dashboard" replace />} />
              <Route path="dashboard" element={<Dashboard />} />
              <Route path="projects" element={<ProjectList />} />
            </Route>
            <Route path="/projects/:projectId/workspace" element={<Workspace />} />
          </Routes>
        </Suspense>
      </BrowserRouter>
    </ToastProvider>
  );
}

export default App;
