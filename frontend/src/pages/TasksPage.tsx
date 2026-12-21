import { useMemo, useState, type FormEvent } from 'react'
import { ClipboardCheck, Plus, Search } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../hooks/useAuth'
import { useTasks } from '../hooks/useTasks'
import {
  taskStatusLabel,
  type ApiTaskStatus,
  type TaskProtocolOption,
} from '../lib/tasksApi'
import { Modal } from '../ui/Modal'
import { PageHeader } from '../ui/PageHeader'
import { StatusBadge } from '../ui/StatusBadge'

const statuses: Array<ApiTaskStatus | 'all'> = [
  'all',
  'pending',
  'in_progress',
  'submitted',
  'under_review',
  'completed',
]

export function TasksPage() {
  const { tasks, status, error, refreshTasks, createTask, getActiveProtocols } = useTasks()
  const { user } = useAuth()
  const navigate = useNavigate()
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState<ApiTaskStatus | 'all'>('all')
  const [open, setOpen] = useState(false)
  const [protocols, setProtocols] = useState<TaskProtocolOption[]>([])
  const [protocolsLoading, setProtocolsLoading] = useState(false)
  const [protocolsError, setProtocolsError] = useState('')
  const [submitError, setSubmitError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  const filtered = useMemo(
    () =>
      tasks.filter((task) => {
        const matchesStatus = statusFilter === 'all' || task.status === statusFilter
        const haystack = [
          task.title,
          task.id,
          task.description ?? '',
          task.protocol_id,
          task.assigned_worker_id ?? '',
        ].join(' ').toLowerCase()
        return matchesStatus && haystack.includes(search.toLowerCase())
      }),
    [tasks, search, statusFilter],
  )

  function openCreateForm() {
    setOpen(true)
    setSubmitError('')
    setProtocolsError('')
    setProtocolsLoading(true)
    void getActiveProtocols()
      .then(setProtocols)
      .catch((reason: unknown) => {
        setProtocolsError(
          reason instanceof Error ? reason.message : 'Active protocols could not be loaded.',
        )
      })
      .finally(() => setProtocolsLoading(false))
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const title = String(form.get('title') ?? '').trim()
    const description = String(form.get('description') ?? '').trim()
    const protocolId = String(form.get('protocolId') ?? '')
    if (!title || !protocolId) {
      setSubmitError('Enter a task title and select an active protocol.')
      return
    }

    setSubmitError('')
    setSubmitting(true)
    try {
      const task = await createTask({
        title,
        description: description || null,
        protocol_id: protocolId,
      })
      setOpen(false)
      navigate(`/tasks/${task.id}`)
    } catch (reason) {
      setSubmitError(
        reason instanceof Error ? reason.message : 'The task could not be created.',
      )
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="mx-auto max-w-7xl">
      <PageHeader
        eyebrow="BACKEND TASKS"
        title="Field Tasks"
        description="Tasks returned by the authenticated task service."
        actions={
          <button
            type="button"
            onClick={openCreateForm}
            disabled={status !== 'ready'}
            className="inline-flex items-center gap-2 rounded-md bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-60"
          >
            <Plus size={17} aria-hidden="true" /> Create field task
          </button>
        }
      />

      <div className="mb-4 flex flex-col gap-3 rounded-xl border border-slate-200 bg-white p-4 sm:flex-row">
        <label className="flex flex-1 items-center gap-2 rounded-md border border-slate-200 px-3 py-2">
          <Search size={16} className="text-slate-400" aria-hidden="true" />
          <span className="sr-only">Search tasks</span>
          <input
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder="Search title, ID or protocol"
            className="w-full text-sm outline-none"
          />
        </label>
        <label>
          <span className="sr-only">Filter by status</span>
          <select
            value={statusFilter}
            onChange={(event) => setStatusFilter(event.target.value as ApiTaskStatus | 'all')}
            className="h-full rounded-md border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700"
          >
            {statuses.map((item) => (
              <option key={item} value={item}>
                {item === 'all' ? 'All statuses' : taskStatusLabel(item)}
              </option>
            ))}
          </select>
        </label>
      </div>

      {status === 'loading' ? (
        <div role="status" className="rounded-xl border border-slate-200 bg-white py-16 text-center text-sm text-slate-500">
          Loading tasks…
        </div>
      ) : status === 'error' ? (
        <div className="rounded-xl border border-slate-200 bg-white px-6 py-16 text-center">
          <p role="alert" className="text-sm text-red-700">{error}</p>
          <button
            type="button"
            onClick={() => void refreshTasks().catch(() => undefined)}
            className="mt-4 rounded-md border border-slate-300 px-4 py-2 text-sm font-medium"
          >
            Retry
          </button>
        </div>
      ) : filtered.length === 0 ? (
        <div className="rounded-xl border border-slate-200 bg-white px-6 py-16 text-center">
          <ClipboardCheck className="mx-auto text-slate-400" size={24} aria-hidden="true" />
          <p className="mt-3 font-medium text-slate-900">
            {tasks.length === 0 ? 'No backend tasks found' : 'No tasks match this view'}
          </p>
          {tasks.length > 0 && (
            <p className="mt-1 text-sm text-slate-500">Change the search or status filter.</p>
          )}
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
                <StatusBadge tone={task.status === 'completed' ? 'success' : task.status === 'submitted' || task.status === 'under_review' ? 'warning' : 'neutral'}>
                  {taskStatusLabel(task.status)}
                </StatusBadge>
              </div>
              <p className="mt-3 text-sm text-slate-600">
                {task.description || 'No description provided.'}
              </p>
              <dl className="mt-4 grid gap-2 text-xs text-slate-500 sm:grid-cols-2">
                <div><dt className="font-medium">Protocol</dt><dd className="mt-1 break-all">{task.protocol_id}</dd></div>
                <div><dt className="font-medium">Assigned worker ID</dt><dd className="mt-1 break-all">{task.assigned_worker_id ?? 'Unassigned'}</dd></div>
              </dl>
              <button
                type="button"
                onClick={() => navigate(`/tasks/${task.id}`)}
                className="mt-5 text-sm font-medium text-blue-700 hover:text-blue-800"
              >
                View task details
              </button>
            </article>
          ))}
        </div>
      )}

      {open && (
        <Modal title="Create field task" onClose={() => setOpen(false)}>
          <form onSubmit={handleSubmit} className="p-6">
            {(submitError || protocolsError) && (
              <p role="alert" className="mb-4 rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">
                {submitError || protocolsError}
              </p>
            )}
            <div className="space-y-4">
              <label className="block text-sm font-medium text-slate-700">
                Task title *
                <input
                  name="title"
                  required
                  maxLength={255}
                  className="mt-1.5 w-full rounded-md border border-slate-300 px-3 py-2 font-normal outline-none focus:border-blue-500"
                />
              </label>
              <label className="block text-sm font-medium text-slate-700">
                Description
                <textarea
                  name="description"
                  rows={4}
                  className="mt-1.5 w-full resize-y rounded-md border border-slate-300 px-3 py-2 font-normal outline-none focus:border-blue-500"
                />
              </label>
              <label className="block text-sm font-medium text-slate-700">
                Active protocol *
                <select
                  name="protocolId"
                  required
                  disabled={protocolsLoading || protocols.length === 0}
                  defaultValue=""
                  className="mt-1.5 w-full rounded-md border border-slate-300 px-3 py-2 font-normal"
                >
                  <option value="" disabled>
                    {protocolsLoading ? 'Loading protocols…' : 'Select a protocol'}
                  </option>
                  {protocols.map((protocol) => (
                    <option key={protocol.id} value={protocol.id}>
                      {protocol.name} · {protocol.version}
                    </option>
                  ))}
                </select>
              </label>
              {!protocolsLoading && !protocolsError && protocols.length === 0 && (
                <p className="text-sm text-amber-700">
                  No active protocols are available. Contact an administrator before creating a task.
                </p>
              )}
              <p className="text-xs text-slate-500">
                {user?.role === 'Field Worker'
                  ? 'The backend assigns worker-created tasks to your account.'
                  : 'Tasks created by administrators are unassigned unless assigned through an authorized workflow.'}
              </p>
            </div>
            <div className="mt-6 flex justify-end gap-3">
              <button
                type="button"
                onClick={() => setOpen(false)}
                className="rounded-md border border-slate-300 px-4 py-2 text-sm font-medium"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={submitting || protocolsLoading || protocols.length === 0}
                className="rounded-md bg-slate-900 px-4 py-2 text-sm font-medium text-white disabled:cursor-wait disabled:opacity-70"
              >
                {submitting ? 'Creating task…' : 'Create task'}
              </button>
            </div>
          </form>
        </Modal>
      )}
    </div>
  )
}
