import { useMemo, useState } from 'react'
import { Search, TriangleAlert } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { useDrishtiStore } from '../hooks/useDrishtiStore'
import { PageHeader } from '../ui/PageHeader'
import { StatusBadge } from '../ui/StatusBadge'

export function ReviewQueuePage() {
  const { tasks, evidence } = useDrishtiStore()
  const navigate = useNavigate()
  const [search, setSearch] = useState('')
  const [category, setCategory] = useState('All')

  const queue = useMemo(() => tasks.filter((task) =>
    task.status === 'Ready for Review' ||
    task.status === 'Incomplete' ||
    task.reviewDecision === 'Escalated',
  ), [tasks])

  const filtered = queue.filter((task) => {
    const haystack = `${task.id} ${task.title} ${task.location} ${task.workerName}`.toLowerCase()
    const contradictory = evidence.some((item) => item.taskId === task.id && item.verification === 'Contradictory')
    const incomplete = task.checklist.some((item) => !item.complete)
    const matchesCategory =
      category === 'All' ||
      (category === 'Incomplete evidence' && incomplete) ||
      (category === 'Contradictory observations' && contradictory) ||
      (category === 'Pending review' && task.status === 'Ready for Review') ||
      (category === 'Escalated tasks' && task.reviewDecision === 'Escalated')
    return haystack.includes(search.toLowerCase()) && matchesCategory
  })

  return (
    <div className="mx-auto max-w-7xl">
      <PageHeader eyebrow="DEMO DATA" title="Expert Review Queue" description="Review operational documentation. This interface does not infer professional safety or engineering decisions." />
      <div className="mb-5 flex flex-col gap-3 rounded-xl border border-slate-200 bg-white p-4 sm:flex-row">
        <label className="flex flex-1 items-center gap-2 rounded-md border border-slate-200 px-3 py-2">
          <Search size={16} className="text-slate-400" />
          <input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search review queue" className="w-full text-sm outline-none" />
        </label>
        <select value={category} onChange={(event) => setCategory(event.target.value)} className="rounded-md border border-slate-200 px-3 py-2 text-sm">
          <option>All</option><option>Incomplete evidence</option><option>Contradictory observations</option><option>Pending review</option><option>Escalated tasks</option>
        </select>
      </div>

      {filtered.length === 0 ? (
        <div className="rounded-xl border border-slate-200 bg-white py-16 text-center">
          <p className="font-medium">No cases match this view</p>
          <p className="mt-1 text-sm text-slate-500">The queue is empty or no category matches.</p>
        </div>
      ) : (
        <div className="space-y-4">
          {filtered.map((task) => {
            const contradictory = evidence.some((item) => item.taskId === task.id && item.verification === 'Contradictory')
            const incomplete = task.checklist.filter((item) => !item.complete).length
            return (
              <article key={task.id} className="flex flex-col justify-between gap-4 rounded-xl border border-slate-200 bg-white p-5 shadow-sm sm:flex-row sm:items-center">
                <div>
                  <p className="text-xs font-semibold text-slate-500">{task.id}</p>
                  <h2 className="mt-1 text-base font-semibold">{task.title}</h2>
                  <div className="mt-2 flex flex-wrap gap-2">
                    {incomplete > 0 && <StatusBadge tone="warning">{incomplete} missing items</StatusBadge>}
                    {contradictory && <StatusBadge tone="warning"><span className="inline-flex items-center gap-1"><TriangleAlert size={13} /> Contradictory evidence</span></StatusBadge>}
                    {task.reviewDecision === 'Escalated' && <StatusBadge tone="warning">Escalated</StatusBadge>}
                  </div>
                </div>
                <button type="button" onClick={() => navigate(`/review/${task.id}`)} className="shrink-0 rounded-md border border-slate-300 px-4 py-2 text-sm font-medium hover:bg-slate-50">Open review</button>
              </article>
            )
          })}
        </div>
      )}
    </div>
  )
}
