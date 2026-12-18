import {
  ClipboardCheck,
  FileCheck2,
  ShieldCheck,
  TriangleAlert,
} from 'lucide-react'
import { StatCard } from '../ui/StatCard'
import { StatusBadge } from '../ui/StatusBadge'

export function DashboardPage() {
  return (
    <div className="mx-auto max-w-7xl">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <p className="text-sm font-medium text-blue-700">Operations overview</p>
          <h1 className="mt-1 text-2xl font-semibold tracking-tight text-slate-950">
            Field operations
          </h1>
        </div>
        <button type="button" className="rounded-md bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800">
          Create field task
        </button>
      </div>

      <div className="mt-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard title="Active tasks" value="0" detail="Tasks currently in progress" icon={ClipboardCheck} />
        <StatCard title="Evidence items" value="0" detail="Files awaiting organization" icon={FileCheck2} />
        <StatCard title="Review queue" value="0" detail="Records ready for review" icon={ShieldCheck} />
        <StatCard title="Exceptions" value="0" detail="Missing or contradictory evidence" icon={TriangleAlert} />
      </div>

      <div className="mt-6 grid gap-6 xl:grid-cols-[minmax(0,1fr)_320px]">
        <section className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
          <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
            <div>
              <h2 className="text-sm font-semibold text-slate-900">Recent field tasks</h2>
              <p className="mt-1 text-xs text-slate-500">Current task activity and verification status</p>
            </div>
            <StatusBadge tone="neutral">0 records</StatusBadge>
          </div>
          <div className="flex min-h-64 items-center justify-center px-6 py-12 text-center">
            <div>
              <div className="mx-auto flex size-11 items-center justify-center rounded-full bg-slate-100 text-slate-500">
                <ClipboardCheck size={20} strokeWidth={1.8} aria-hidden="true" />
              </div>
              <p className="mt-4 text-sm font-medium text-slate-900">No field tasks yet</p>
              <p className="mt-1 max-w-sm text-xs leading-5 text-slate-500">
                Field task records will appear here when the workflow is configured.
              </p>
            </div>
          </div>
        </section>

        <aside className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="text-sm font-semibold text-slate-900">Evidence readiness</h2>
          <p className="mt-1 text-xs text-slate-500">Workspace verification summary</p>
          <div className="mt-5 space-y-4">
            <div className="flex items-center justify-between text-sm">
              <span className="text-slate-600">Complete</span>
              <StatusBadge tone="success">0</StatusBadge>
            </div>
            <div className="flex items-center justify-between text-sm">
              <span className="text-slate-600">Needs review</span>
              <StatusBadge tone="warning">0</StatusBadge>
            </div>
            <div className="flex items-center justify-between text-sm">
              <span className="text-slate-600">Incomplete</span>
              <StatusBadge tone="neutral">0</StatusBadge>
            </div>
          </div>
        </aside>
      </div>
    </div>
  )
}
