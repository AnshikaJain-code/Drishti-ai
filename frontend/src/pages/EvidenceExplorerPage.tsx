import { useEffect, useMemo, useState } from 'react'
import { Search } from 'lucide-react'
import { useAuth } from '../hooks/useAuth'
import { useTasks } from '../hooks/useTasks'
import {
  createEvidenceApi,
  evidenceTypeLabel,
  type EvidenceResponse,
  type EvidenceType,
} from '../lib/evidenceApi'
import { PageHeader } from '../ui/PageHeader'
import { EvidencePreview } from '../components/EvidencePreview'

export function EvidenceExplorerPage() {
  const { request, requestBlob } = useAuth()
  const { tasks } = useTasks()
  const evidenceApi = useMemo(
  () => createEvidenceApi(request, requestBlob),
  [request, requestBlob],
)
  const [evidence, setEvidence] = useState<EvidenceResponse[]>([])
  const [loadStatus, setLoadStatus] = useState<'loading' | 'ready' | 'error'>('loading')
  const [error, setError] = useState('')
  const [attempt, setAttempt] = useState(0)
  const [search, setSearch] = useState('')
  const [typeFilter, setTypeFilter] = useState<EvidenceType | 'all'>('all')

  useEffect(() => {
    let active = true
    void evidenceApi.list()
      .then((items) => {
        if (!active) return
        setEvidence(items)
        setLoadStatus('ready')
        setError('')
      })
      .catch((reason: unknown) => {
        if (!active) return
        setLoadStatus('error')
        setError(
          reason instanceof Error
            ? reason.message
            : 'Evidence could not be loaded.',
        )
      })
    return () => {
      active = false
    }
  }, [attempt, evidenceApi])

  const filtered = useMemo(
    () => evidence.filter((item) => {
      const task = tasks.find((entry) => entry.id === item.task_id)
      const haystack = [
        item.evidence_type,
        item.original_filename ?? '',
        task?.title ?? '',
      ].join(' ').toLowerCase()
      return haystack.includes(search.toLowerCase()) &&
        (typeFilter === 'all' || item.evidence_type === typeFilter)
    }),
    [evidence, tasks, search, typeFilter],
  )

  return (
    <div className="mx-auto max-w-7xl">
      <PageHeader
        title="Evidence Explorer"
      />
      <div className="mb-5 flex flex-col gap-3 rounded-xl border border-slate-200 bg-white p-4 sm:flex-row">
        <label className="flex flex-1 items-center gap-2 rounded-md border border-slate-200 px-3 py-2">
          <Search size={16} className="text-slate-400" />
          <span className="sr-only">Search evidence</span>
          <input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search evidence or task..." className="w-full text-sm outline-none" />
        </label>
        <select
          value={typeFilter}
          onChange={(event) => setTypeFilter(event.target.value as EvidenceType | 'all')}
          className="rounded-md border border-slate-200 px-3 py-2 text-sm"
        >
          <option value="all">All evidence types</option>
          <option value="image">Image</option>
          <option value="audio">Audio</option>
          <option value="video">Video</option>
          <option value="document">Document</option>
        </select>
      </div>

      {loadStatus === 'loading' ? (
        <div role="status" className="rounded-xl border border-slate-200 bg-white py-16 text-center text-sm text-slate-500">
          Loading evidence…
        </div>
      ) : loadStatus === 'error' ? (
        <div className="rounded-xl border border-slate-200 bg-white px-6 py-16 text-center">
          <p role="alert" className="text-sm text-red-700">{error}</p>
          <button
            type="button"
            onClick={() => {
              setLoadStatus('loading')
              setAttempt((current) => current + 1)
            }}
            className="mt-4 rounded-md border border-slate-300 px-4 py-2 text-sm font-medium"
          >
            Retry
          </button>
        </div>
      ) : filtered.length === 0 ? (
        <div className="rounded-xl border border-slate-200 bg-white py-16 text-center">
          <p className="font-medium text-slate-900">
            {evidence.length === 0 ? 'No evidence uploaded yet' : 'No evidence matches your search'}
          </p>
          {evidence.length > 0 && (
            <p className="mt-1 text-sm text-slate-500">Try another search or evidence type.</p>
          )}
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {filtered.map((item) => {
            const task = tasks.find((entry) => entry.id === item.task_id)

            return (
              <article
                key={item.id}
                className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm"
              >
                <EvidencePreview evidence={item} />

                <div className="p-4">
                  <div className="flex items-center justify-between gap-3">
                    <span className="rounded-full bg-blue-50 px-2.5 py-1 text-xs font-semibold text-blue-700">
                      {evidenceTypeLabel(item.evidence_type)}
                    </span>
                  </div>

                  <p className="mt-3 break-all text-sm font-semibold text-slate-900">
                    {item.original_filename ?? 'Untitled evidence'}
                  </p>

                  <div className="mt-3">
                    <p className="text-xs font-medium text-slate-500">Linked task</p>
                    <p className="mt-1 text-sm text-slate-700">
                      {task?.title ?? 'Task information unavailable'}
                    </p>
                  </div>

                  <div className="mt-4 border-t border-slate-100 pt-3">
                    <time className="block text-xs text-slate-500">
                      Uploaded {new Date(item.created_at).toLocaleString()}
                    </time>

                    {item.captured_at && (
                      <time className="mt-1 block text-xs text-slate-500">
                        Captured {new Date(item.captured_at).toLocaleString()}
                      </time>
                    )}
                  </div>
                </div>
              </article>
            )
          })}
        </div>
      )}
    </div>
  )
}
