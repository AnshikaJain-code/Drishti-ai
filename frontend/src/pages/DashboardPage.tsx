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

export function DashboardPage() {
  const navigate = useNavigate()
  const { tasks, evidence } = useDrishtiStore()
  const reviewCount = tasks.filter((task) => task.status === 'Ready for Review' || task.status === 'Incomplete').length
  const exceptionCount = evidence.filter((item) => item.verification === 'Contradictory' || item.verification === 'Missing').length
  const activeCount = tasks.filter((task) => task.status === 'In Progress').length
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
        <button type="button" onClick={() => navigate('/tasks')} className="rounded-md bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800">
          Create field task
        </button>
      </div>

      <div className="mt-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard title="Active tasks" value={String(activeCount)} detail="Tasks currently in progress" icon={ClipboardCheck} />
        <StatCard title="Evidence items" value={String(evidence.length)} detail="Demo files in the evidence layer" icon={FileCheck2} />
        <StatCard title="Review queue" value={String(reviewCount)} detail="Records requiring attention" icon={ShieldCheck} />
        <StatCard title="Exceptions" value={String(exceptionCount)} detail="Missing or contradictory indicators" icon={TriangleAlert} />
      </div>

      <div className="mt-6 grid gap-6 xl:grid-cols-[minmax(0,1fr)_320px]">
        <section className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
          <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
            <div>
              <h2 className="text-sm font-semibold text-slate-900">Recent field tasks</h2>
              <p className="mt-1 text-xs text-slate-500">Current task activity and verification status</p>
            </div>
            <StatusBadge tone="neutral">{tasks.length} records</StatusBadge>
          </div>
          {recentTasks.length === 0 ? (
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
                  onClick={() => navigate(`/tasks/${task.id}`)}
                  className="flex w-full items-center justify-between px-5 py-4 text-left hover:bg-slate-50"
                >
                  <div>
                    <p className="text-xs font-semibold text-slate-500">{task.id}</p>
                    <p className="mt-1 text-sm font-medium text-slate-900">{task.title}</p>
                  </div>
                  <StatusBadge tone={task.status === 'Ready for Review' ? 'success' : task.status === 'Incomplete' ? 'warning' : 'neutral'}>{task.status}</StatusBadge>
                </button>
              ))}
            </div>
          )}
        </section>

        <aside className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="text-sm font-semibold text-slate-900">Evidence readiness</h2>
          <p className="mt-1 text-xs text-slate-500">Workspace verification summary</p>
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
