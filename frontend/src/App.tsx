import type { ReactNode } from 'react'
import { AppShell } from './layout/AppShell'
import { DashboardPage } from './pages/DashboardPage'
import { DrishtiStoreProvider } from './hooks/useDrishtiStore'
import { BrowserRouter, Navigate, Route, Routes, useLocation } from 'react-router-dom'
import { TasksPage } from './pages/TasksPage'
import { TaskDetailsPage } from './pages/TaskDetailsPage'
import { EvidenceCapturePage } from './pages/EvidenceCapturePage'
import { EvidenceExplorerPage } from './pages/EvidenceExplorerPage'
import { ReviewQueuePage } from './pages/ReviewQueuePage'
import { ExpertReviewPage } from './pages/ExpertReviewPage'
import { ReportsPage } from './pages/ReportsPage'
import { SettingsPage } from './pages/SettingsPage'
import { LoginPage } from './pages/auth/LoginPage'
import { SignupPage } from './pages/auth/SignupPage'
import { ForgotPasswordPage } from './pages/auth/ForgotPasswordPage'
import { useAuth } from './hooks/useAuth'
import { roleAccess } from './lib/roles'
import { AuthProvider } from './providers/AuthProvider'
import { TasksProvider } from './providers/TasksProvider'
import type { UserRole } from './types/domain'

function RoleGuard({
  allowedRoles,
  children,
}: {
  allowedRoles: readonly UserRole[]
  children: ReactNode
}) {
  const { user } = useAuth()
  if (!user || !allowedRoles.includes(user.role)) {
    return <Navigate to="/" replace />
  }
  return children
}

function ApplicationRoutes() {
  const location = useLocation()
  const isAuthRoute = ['/login', '/signup', '/forgot-password'].includes(location.pathname)
  const { status, error, retrySession, logout } = useAuth()

  const routes = (
    <Routes>
      <Route path="/" element={<RoleGuard allowedRoles={roleAccess.all}><DashboardPage /></RoleGuard>} />
      <Route path="/tasks" element={<RoleGuard allowedRoles={roleAccess.workspace}><TasksPage /></RoleGuard>} />
      <Route path="/tasks/:taskId" element={<RoleGuard allowedRoles={roleAccess.workspace}><TaskDetailsPage /></RoleGuard>} />
      <Route path="/tasks/:taskId/capture" element={<RoleGuard allowedRoles={roleAccess.workspace}><EvidenceCapturePage /></RoleGuard>} />
      <Route path="/evidence" element={<RoleGuard allowedRoles={roleAccess.all}><EvidenceExplorerPage /></RoleGuard>} />
      <Route path="/review" element={<RoleGuard allowedRoles={roleAccess.review}><ReviewQueuePage /></RoleGuard>} />
      <Route path="/review/:taskId" element={<RoleGuard allowedRoles={roleAccess.review}><ExpertReviewPage /></RoleGuard>} />
      <Route path="/reports" element={<RoleGuard allowedRoles={roleAccess.review}><ReportsPage /></RoleGuard>} />
      <Route path="/settings" element={<RoleGuard allowedRoles={roleAccess.administrator}><SettingsPage /></RoleGuard>} />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/signup" element={<SignupPage />} />
      <Route path="/forgot-password" element={<ForgotPasswordPage />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )

  if (status === 'loading') {
    return (
      <main className="flex min-h-dvh items-center justify-center bg-slate-100 text-sm text-slate-600" aria-live="polite">
        Checking your session...
      </main>
    )
  }

  if (isAuthRoute) {
    if (status === 'authenticated') {
      return <Navigate to="/" replace />
    }
    return routes
  }

  if (status === 'anonymous') {
    return <Navigate to="/login" replace state={{ from: location }} />
  }

  if (status === 'error') {
    return (
      <main className="flex min-h-dvh items-center justify-center bg-slate-100 p-6">
        <section className="w-full max-w-md rounded-lg border border-slate-200 bg-white p-6">
          <h1 className="text-lg font-semibold text-slate-950">Session unavailable</h1>
          <p role="alert" className="mt-2 text-sm text-red-700">
            {error ?? 'Your session could not be verified.'}
          </p>
          <div className="mt-5 flex gap-3">
            <button type="button" onClick={retrySession} className="rounded-md bg-slate-950 px-4 py-2 text-sm font-medium text-white">
              Try again
            </button>
            <button type="button" onClick={() => logout()} className="rounded-md border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700">
              Sign out
            </button>
          </div>
        </section>
      </main>
    )
  }

  return (
    <TasksProvider>
      <AppShell>{routes}</AppShell>
    </TasksProvider>
  )
}

function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <DrishtiStoreProvider>
          <ApplicationRoutes />
        </DrishtiStoreProvider>
      </AuthProvider>
    </BrowserRouter>
  )
}

export default App
