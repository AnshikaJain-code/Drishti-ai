import { useMemo, useState } from 'react'
import { FileAudio, FileImage, Search, TriangleAlert } from 'lucide-react'
import { useDrishtiStore } from '../hooks/useDrishtiStore'
import type { Evidence } from '../types/domain'
import { PageHeader } from '../ui/PageHeader'
import { StatusBadge } from '../ui/StatusBadge'

export function EvidenceExplorerPage() {
  const { evidence, tasks } = useDrishtiStore()
  const [search, setSearch] = useState('')
  const [status, setStatus] = useState<'All' | Evidence['verification']>('All')

  const filtered = useMemo(
    () => evidence.filter((item) => {
      const task = tasks.find((entry) => entry.id === item.taskId)
      const haystack = `${item.id} ${item.type} ${item.taskId} ${item.source} ${item.description} ${task?.title ?? ''}`.toLowerCase()
      return haystack.includes(search.toLowerCase()) && (status === 'All' || item.verification === status)
    }),
    [evidence, tasks, search, status],
  )

  return (
    <div className="mx-auto max-w-7xl">
      <PageHeader
        eyebrow="DEMO DATA"
        title="Evidence Explorer"
        description="Browse illustrative captured evidence and unresolved observation indicators."
      />
      <div className="mb-5 flex flex-col gap-3 rounded-xl border border-slate-200 bg-white p-4 sm:flex-row">
        <label className="flex flex-1 items-center gap-2 rounded-md border border-slate-200 px-3 py-2">
          <Search size={16} className="text-slate-400" />
          <span className="sr-only">Search evidence</span>
          <input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search evidence, task or source" className="w-full text-sm outline-none" />
        </label>
        <select value={status} onChange={(event) => setStatus(event.target.value as 'All' | Evidence['verification'])} className="rounded-md border border-slate-200 px-3 py-2 text-sm">
          <option>All</option><option>Pending</option><option>Verified</option><option>Contradictory</option><option>Missing</option>
        </select>
      </div>

      {filtered.length === 0 ? (
        <div className="rounded-xl border border-slate-200 bg-white py-16 text-center">
          <p className="font-medium text-slate-900">No evidence matches this view</p>
          <p className="mt-1 text-sm text-slate-500">Try another search or verification status.</p>
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {filtered.map((item) => {
            const task = tasks.find((entry) => entry.id === item.taskId)
            return (
              <article key={item.id} className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
                <div className="flex h-36 items-center justify-center bg-slate-100">
                  {item.dataUrl?.startsWith('data:image') ? (
                    <img src={item.dataUrl} alt={item.description} className="h-full w-full object-cover" />
                  ) : item.dataUrl?.startsWith('blob:') || item.dataUrl?.startsWith('data:audio') ? (
                    <audio controls src={item.dataUrl} className="w-11/12" />
                  ) : item.type === 'Audio' ? (
                    <FileAudio size={32} className="text-slate-400" />
                  ) : (
                    <FileImage size={32} className="text-slate-400" />
                  )}
                </div>
                <div className="p-4">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <p className="text-xs font-semibold text-slate-500">{item.id}</p>
                      <p className="mt-1 text-sm font-semibold">{item.type}</p>
                    </div>
                    <StatusBadge tone={item.verification === 'Verified' ? 'success' : item.verification === 'Contradictory' || item.verification === 'Missing' ? 'warning' : 'neutral'}>
                      {item.verification}
                    </StatusBadge>
                  </div>
                  <p className="mt-3 text-xs text-slate-500">Linked task: {task?.title ?? item.taskId}</p>
                  <p className="mt-1 text-xs text-slate-500">Source: {item.source}</p>
                  <p className="mt-3 line-clamp-3 text-sm text-slate-700">{item.description}</p>
                  <time className="mt-3 block text-xs text-slate-400">{new Date(item.capturedAt).toLocaleString()}</time>
                  {item.verification === 'Contradictory' && (
                    <p className="mt-3 flex gap-2 rounded-md bg-amber-50 p-2 text-xs text-amber-800">
                      <TriangleAlert size={14} className="shrink-0" /> {item.conflictNote ?? 'Contradictory indicator requires review.'}
                    </p>
                  )}
                </div>
              </article>
            )
          })}
        </div>
      )}
    </div>
  )
}
