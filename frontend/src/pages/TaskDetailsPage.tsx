import { ArrowLeft, Camera, CheckCircle2, Circle, Clock3, MapPin, User } from 'lucide-react'
import { Link, useParams } from 'react-router-dom'
import { useDrishtiStore } from '../hooks/useDrishtiStore'
import { StatusBadge } from '../ui/StatusBadge'

export function TaskDetailsPage() {
  const { taskId } = useParams()
  const { tasks, evidence, updateTaskStatus, setChecklistCompletion } = useDrishtiStore()
  const task = tasks.find((item) => item.id === taskId)

  if (!task) {
    return (
      <div className="rounded-xl border border-slate-200 bg-white p-10 text-center">
        <h1 className="text-lg font-semibold">Task not found</h1>
        <Link className="mt-3 inline-block text-sm font-medium text-blue-700" to="/tasks">Return to field tasks</Link>
      </div>
    )
  }

  const taskEvidence = evidence.filter((item) => item.taskId === task.id)
  const missing = task.checklist.filter((item) => !item.complete)

  return (
    <div className="mx-auto max-w-7xl">
      <Link to="/tasks" className="mb-5 inline-flex items-center gap-2 text-sm font-medium text-slate-600 hover:text-slate-900">
        <ArrowLeft size={16} aria-hidden="true" /> Field tasks
      </Link>
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-start">
        <div>
          <p className="text-sm font-medium text-blue-700">{task.id} · DEMO DATA</p>
          <h1 className="mt-1 text-2xl font-semibold text-slate-950">{task.title}</h1>
        </div>
        <StatusBadge tone={task.status === 'Ready for Review' ? 'success' : task.status === 'Incomplete' ? 'warning' : 'neutral'}>{task.status}</StatusBadge>
      </div>

      <div className="mt-6 grid gap-6 xl:grid-cols-[minmax(0,1fr)_320px]">
        <div className="space-y-6">
          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="text-sm font-semibold">Task information</h2>
            <p className="mt-3 text-sm leading-6 text-slate-600">{task.description}</p>
            <dl className="mt-5 grid gap-4 sm:grid-cols-3">
              <div><dt className="text-xs text-slate-500">Equipment</dt><dd className="mt-1 text-sm font-medium">{task.equipmentId}</dd></div>
              <div><dt className="text-xs text-slate-500">Location</dt><dd className="mt-1 flex items-center gap-1 text-sm font-medium"><MapPin size={14} /> {task.location}</dd></div>
              <div><dt className="text-xs text-slate-500">Priority</dt><dd className="mt-1 text-sm font-medium">{task.priority}</dd></div>
            </dl>
          </section>

          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold">Illustrative evidence checklist</h2>
              <p className="text-xs text-slate-500">Not an official protocol</p>
            </div>
            <div className="mt-4 space-y-3">
              {task.checklist.map((item) => (
                <label key={item.id} className="flex items-center gap-3 text-sm">
                  <input
                    type="checkbox"
                    checked={item.complete}
                    onChange={(event) => setChecklistCompletion(task.id, item.id, event.target.checked)}
                    className="size-4 accent-blue-700"
                  />
                  {item.complete ? <CheckCircle2 size={18} className="text-emerald-600" /> : <Circle size={18} className="text-slate-300" />}
                  <span className={item.complete ? 'text-slate-700' : 'text-slate-500'}>{item.label}</span>
                  {!item.complete && <StatusBadge tone="warning">Missing</StatusBadge>}
                </label>
              ))}
            </div>
          </section>

          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold">Captured evidence</h2>
              <Link to={`/tasks/${task.id}/capture`} className="inline-flex items-center gap-2 rounded-md border border-slate-300 px-3 py-2 text-xs font-medium">
                <Camera size={15} /> Capture evidence
              </Link>
            </div>
            {taskEvidence.length === 0 ? (
              <p className="mt-5 rounded-md bg-slate-50 p-4 text-sm text-slate-500">No evidence has been captured for this task.</p>
            ) : (
              <div className="mt-4 grid gap-3 sm:grid-cols-2">
                {taskEvidence.map((item) => (
                  <div key={item.id} className="rounded-lg border border-slate-200 p-3">
                    <p className="text-xs font-semibold text-slate-500">{item.id}</p>
                    <p className="mt-1 text-sm font-medium">{item.type}</p>
                    <p className="mt-1 line-clamp-2 text-xs text-slate-500">{item.description}</p>
                  </div>
                ))}
              </div>
            )}
          </section>

          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="text-sm font-semibold">Activity timeline</h2>
            <div className="mt-4 space-y-4">
              {task.activity.map((activity) => (
                <div key={activity.id} className="flex gap-3">
                  <Clock3 size={16} className="mt-0.5 text-slate-400" />
                  <div>
                    <p className="text-sm font-medium">{activity.title}</p>
                    <p className="mt-0.5 text-xs text-slate-500">{activity.detail}</p>
                    <time className="mt-1 block text-xs text-slate-400">{new Date(activity.timestamp).toLocaleString()}</time>
                  </div>
                </div>
              ))}
            </div>
          </section>
        </div>

        <aside className="space-y-6">
          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="text-sm font-semibold">Assigned worker</h2>
            <div className="mt-4 flex items-center gap-3">
              <div className="flex size-10 items-center justify-center rounded-full bg-slate-100"><User size={18} /></div>
              <div><p className="text-sm font-medium">{task.workerName}</p><p className="text-xs text-slate-500">Demo worker record</p></div>
            </div>
          </section>

          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="text-sm font-semibold">Task progress</h2>
            <p className="mt-3 text-sm text-slate-500">{missing.length} illustrative checklist items missing</p>
            <label className="mt-4 block text-xs font-medium text-slate-600">Update demo status
              <select value={task.status} onChange={(event) => updateTaskStatus(task.id, event.target.value as typeof task.status)} className="mt-2 w-full rounded-md border border-slate-300 px-3 py-2 text-sm">
                <option>Draft</option><option>In Progress</option><option>Incomplete</option><option>Ready for Review</option>
              </select>
            </label>
          </section>
        </aside>
      </div>
    </div>
  )
}
