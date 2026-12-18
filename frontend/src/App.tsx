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
import { getDemoSession } from './lib/demoAuth'

function ApplicationRoutes() {
  const location = useLocation()
  const isAuthRoute = ['/login', '/signup', '/forgot-password'].includes(location.pathname)
  const session = getDemoSession()

  const routes = (
    <Routes>
      <Route path="/" element={<DashboardPage />} />
      <Route path="/tasks" element={<TasksPage />} />
      <Route path="/tasks/:taskId" element={<TaskDetailsPage />} />
      <Route path="/tasks/:taskId/capture" element={<EvidenceCapturePage />} />
      <Route path="/evidence" element={<EvidenceExplorerPage />} />
      <Route path="/review" element={<ReviewQueuePage />} />
      <Route path="/review/:taskId" element={<ExpertReviewPage />} />
      <Route path="/reports" element={<ReportsPage />} />
      <Route path="/settings" element={<SettingsPage />} />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/signup" element={<SignupPage />} />
      <Route path="/forgot-password" element={<ForgotPasswordPage />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )

  if (isAuthRoute) return routes
  if (!session) {
    return <Navigate to="/login" replace state={{ from: location }} />
  }

  return <AppShell>{routes}</AppShell>
}

function App() {
  return (
    <BrowserRouter>
      <DrishtiStoreProvider>
        <ApplicationRoutes />
      </DrishtiStoreProvider>
    </BrowserRouter>
  )
}

export default App
