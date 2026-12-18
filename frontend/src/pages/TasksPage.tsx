import { useMemo, useState, type FormEvent } from 'react'
import { ClipboardCheck, Plus, Search } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { useDrishtiStore } from '../hooks/useDrishtiStore'
import type { Priority, TaskStatus } from '../types/domain'
import { Modal } from '../ui/Modal'
import { PageHeader } from '../ui/PageHeader'
import { StatusBadge } from '../ui/StatusBadge'

const statuses: Array<TaskStatus | 'All'> = ['All', 'Draft', 'In Progress', 'Incomplete', 'Ready for Review']

export function TasksPage() {
  const { tasks, createTask } = useDrishtiStore()
  const navigate = useNavigate()
  const [search, setSearch] = useState('')
  const [status, setStatus] = useState<TaskStatus | 'All'>('All')
  const [open, setOpen] = useState(false)
  const [error, setError] = useState('')

  const filtered = useMemo(
    () =>
      tasks.filter((task) => {
        const matchesStatus = status === 'All' || task.status === status
        const haystack = `${task.title} ${task.id} ${task.equipmentId} ${task.location} ${task.workerName}`.toLowerCase()
        return matchesStatus && haystack.includes(search.toLowerCase())
      }),
    [tasks, search, status],
  )

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const title = String(form.get('title') ?? '').trim()
    const equipmentId = String(form.get('equipmentId') ?? '').trim()
    const location = String(form.get('location') ?? '').trim()
    const workerName = String(form.get('workerName') ?? '').trim()
    const description = String(form.get('description') ?? '').trim()
    if (!title || !equipmentId || !location || !workerName || !description) {
      setError('Complete all required fields before creating the task.')
      return
    }
    const task = createTask({
      title,
      equipmentId,
      location,
      workerName,
      description,
      priority: String(form.get('priority')) as Priority,
    })
    setOpen(false)
    setError('')
    navigate(`/tasks/${task.id}`)
  }

  return (
    <div className="mx-auto max-w-7xl">
      <PageHeader
        eyebrow="DEMO DATA"
        title="Field Tasks"
        description="Manage illustrative field documentation tasks and navigate to task evidence."
        actions={
          <button type="button" onClick={() => setOpen(true)} className="inline-flex items-center gap-2 rounded-md bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800">
            <Plus size={17} aria-hidden="true" /> Create field task
          </button>
        }
      />

      <div className="mb-4 flex flex-col gap-3 rounded-xl border border-slate-200 bg-white p-4 sm:flex-row">
        <label className="flex flex-1 items-center gap-2 rounded-md border border-slate-200 px-3 py-2">
          <Search size={16} className="text-slate-400" aria-hidden="true" />
          <span className="sr-only">Search tasks</span>
          <input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search ID, title, equipment or worker" className="w-full text-sm outline-none" />
        </label>
        <label>
          <span className="sr-only">Filter by status</span>
          <select value={status} onChange={(event) => setStatus(event.target.value as TaskStatus | 'All')} className="h-full rounded-md border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700">
            {statuses.map((item) => <option key={item}>{item}</option>)}
          </select>
        </label>
      </div>

      {filtered.length === 0 ? (
        <div className="rounded-xl border border-slate-200 bg-white px-6 py-16 text-center">
          <ClipboardCheck className="mx-auto text-slate-400" size={24} aria-hidden="true" />
          <p className="mt-3 font-medium text-slate-900">No tasks match this view</p>
          <p className="mt-1 text-sm text-slate-500">Change the search or status filter.</p>
        </div>
      ) : (
        <div className="grid gap-4 lg:grid-cols-2">
          {filtered.map((task) => (
            <article key={task.id} className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <p className="text-xs font-semibold text-slate-500">{task.id}</p>
                  <h2 className="mt-1 text-base font-semibold text-slate-950">{task.title}</h2>
                </div>
                <StatusBadge tone={task.status === 'Ready for Review' ? 'success' : task.status === 'Incomplete' ? 'warning' : 'neutral'}>{task.status}</StatusBadge>
              </div>
              <dl className="mt-4 grid grid-cols-2 gap-3 text-sm">
                <div><dt className="text-xs text-slate-500">Equipment</dt><dd className="mt-1 font-medium">{task.equipmentId}</dd></div>
                <div><dt className="text-xs text-slate-500">Worker</dt><dd className="mt-1 font-medium">{task.workerName}</dd></div>
              </dl>
              <button type="button" onClick={() => navigate(`/tasks/${task.id}`)} className="mt-5 text-sm font-medium text-blue-700 hover:text-blue-800">View task details</button>
            </article>
          ))}
        </div>
      )}

      {open && (
        <Modal title="Create demo field task" onClose={() => setOpen(false)}>
          <form onSubmit={handleSubmit} className="p-6">
            {error && <p role="alert" className="mb-4 rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
            <div className="grid gap-4 sm:grid-cols-2">
              {[
                ['title', 'Task title'],
                ['equipmentId', 'Equipment ID'],
                ['location', 'Location'],
                ['workerName', 'Worker name'],
              ].map(([name, label]) => (
                <label key={name} className="text-sm font-medium text-slate-700">
                  {label} *
                  <input name={name} className="mt-1.5 w-full rounded-md border border-slate-300 px-3 py-2 font-normal outline-none focus:border-blue-500" />
                </label>
              ))}
              <label className="text-sm font-medium text-slate-700">
                Priority *
                <select name="priority" defaultValue="Medium" className="mt-1.5 w-full rounded-md border border-slate-300 px-3 py-2 font-normal">
                  <option>Low</option><option>Medium</option><option>High</option><option>Critical</option>
                </select>
              </label>
              <label className="text-sm font-medium text-slate-700 sm:col-span-2">
                Task description *
                <textarea name="description" rows={4} className="mt-1.5 w-full resize-y rounded-md border border-slate-300 px-3 py-2 font-normal outline-none focus:border-blue-500" />
              </label>
            </div>
            <div className="mt-6 flex justify-end gap-3">
              <button type="button" onClick={() => setOpen(false)} className="rounded-md border border-slate-300 px-4 py-2 text-sm font-medium">Cancel</button>
              <button type="submit" className="rounded-md bg-slate-900 px-4 py-2 text-sm font-medium text-white">Create task</button>
            </div>
          </form>
        </Modal>
      )}
    </div>
  )
}
