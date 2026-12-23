import {
  ClipboardCheck,
  FileCheck2,
  ShieldCheck,
  TriangleAlert,
} from 'lucide-react'
import { StatCard } from '../ui/StatCard'
import { StatusBadge } from '../ui/StatusBadge'
import { useNavigate } from 'react-router-dom'
import { useDrishtiStore } from '../hooks/useDrishtiStore'
import { useTasks } from '../hooks/useTasks'
import { useAuth } from '../hooks/useAuth'

export function DashboardPage() {
  const navigate = useNavigate()
  const { evidence } = useDrishtiStore()
  const { tasks, status, error, refreshTasks } = useTasks()
  const { user } = useAuth()
  const canOpenTasks =
    user?.role === 'Field Worker' || user?.role === 'Administrator'
  const reviewCount = tasks.filter((task) =>
    task.status === 'submitted' || task.status === 'under_review',
  ).length
  const exceptionCount = evidence.filter((item) => item.verification === 'Contradictory' || item.verification === 'Missing').length
  const activeCount = tasks.filter((task) => task.status === 'in_progress').length
  const recentTasks = tasks.slice(0, 4)
  const completeEvidence = evidence.filter((item) => item.verification === 'Verified').length
  const pendingEvidence = evidence.filter((item) => item.verification === 'Pending').length
  const incompleteEvidence = evidence.filter((item) => item.verification === 'Missing').length
  return (
    <div className="mx-auto max-w-7xl">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <p className="text-sm font-medium text-blue-700">Operations overview</p>
          <h1 className="mt-1 text-2xl font-semibold tracking-tight text-slate-950">
            Field operations
          </h1>
        </div>
        {canOpenTasks && (
          <button type="button" onClick={() => navigate('/tasks')} className="rounded-md bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800">
            View all tasks
          </button>
        )}
      </div>

      <div className="mt-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard title="Active tasks" value={status === 'ready' ? String(activeCount) : '—'} detail="Tasks currently in progress" icon={ClipboardCheck} />
        <StatCard title="Evidence items" value={String(evidence.length)} detail="Sample evidence records" icon={FileCheck2} />
        <StatCard title="Review queue" value={status === 'ready' ? String(reviewCount) : '—'} detail="Tasks submitted or under review" icon={ShieldCheck} />
        <StatCard title="Exceptions" value={String(exceptionCount)} detail="Missing or contradictory indicators" icon={TriangleAlert} />
      </div>

      <div className="mt-6 grid gap-6 xl:grid-cols-[minmax(0,1fr)_320px]">
        <section className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
          <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
            <div>
              <h2 className="text-sm font-semibold text-slate-900">Recent field tasks</h2>
              <p className="mt-1 text-xs text-slate-500">Current task activity and verification status</p>
            </div>
            <StatusBadge tone="neutral">
              {status === 'ready' ? `${tasks.length} ${tasks.length === 1 ? 'task' : 'tasks'}` : 'Loading'}
            </StatusBadge>
          </div>
          {status === 'loading' ? (
            <p role="status" className="px-5 py-12 text-center text-sm text-slate-500">
              Loading tasks…
            </p>
          ) : status === 'error' ? (
            <div className="px-5 py-12 text-center">
              <p role="alert" className="text-sm text-red-700">{error}</p>
              <button type="button" onClick={() => void refreshTasks().catch(() => undefined)} className="mt-3 text-sm font-medium text-blue-700">
                Retry
              </button>
            </div>
          ) : recentTasks.length === 0 ? (
            <div className="flex min-h-64 items-center justify-center px-6 py-12 text-center">
              <div>
                <ClipboardCheck className="mx-auto text-slate-400" size={24} aria-hidden="true" />
                <p className="mt-4 text-sm font-medium text-slate-900">No field tasks yet</p>
              </div>
            </div>
          ) : (
            <div className="divide-y divide-slate-100">
              {recentTasks.map((task) => (
                <button
                  key={task.id}
                  type="button"
                  disabled={!canOpenTasks}
                  onClick={() => navigate(`/tasks/${task.id}`)}
                  className="flex w-full items-center justify-between px-5 py-4 text-left enabled:hover:bg-slate-50 disabled:cursor-default"
                >
                  <div className="min-w-0">
                    <p className="text-sm font-semibold text-slate-900"> {task.title} </p>
                    <p className="mt-1 text-xs text-slate-500"> Open task details to view evidence and progress. </p>
                  </div>
                  <StatusBadge tone={task.status === 'completed' ? 'success' : task.status === 'submitted' || task.status === 'under_review' ? 'warning' : 'neutral'}>
                    {task.status.replaceAll('_', ' ')}
                  </StatusBadge>
                </button>
              ))}
            </div>
          )}
        </section>

        <aside className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="text-sm font-semibold text-slate-900">Evidence readiness</h2>
          <p className="mt-1 text-xs text-slate-500">Sample evidence verification summary</p>
          <div className="mt-5 space-y-4">
            <div className="flex items-center justify-between text-sm">
              <span className="text-slate-600">Complete</span>
              <StatusBadge tone="success">{completeEvidence}</StatusBadge>
            </div>
            <div className="flex items-center justify-between text-sm">
              <span className="text-slate-600">Needs review</span>
              <StatusBadge tone="warning">{pendingEvidence}</StatusBadge>
            </div>
            <div className="flex items-center justify-between text-sm">
              <span className="text-slate-600">Incomplete</span>
              <StatusBadge tone="neutral">{incompleteEvidence}</StatusBadge>
            </div>
          </div>
        </aside>
      </div>
    </div>
  )
}
