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
      const metadata = Object.entries(item.evidence_metadata)
        .map(([key, value]) => `${key} ${JSON.stringify(value) ?? String(value)}`)
        .join(' ')
      const haystack = [
        item.id,
        item.evidence_type,
        item.original_filename ?? '',
        item.task_id,
        item.mime_type ?? '',
        task?.title ?? '',
        metadata,
      ].join(' ').toLowerCase()
      return haystack.includes(search.toLowerCase()) &&
        (typeFilter === 'all' || item.evidence_type === typeFilter)
    }),
    [evidence, tasks, search, typeFilter],
  )

  return (
    <div className="mx-auto max-w-7xl">
      <PageHeader
        eyebrow="BACKEND EVIDENCE"
        title="Evidence Explorer"
        description="Browse evidence available to your authenticated account."
      />
      <div className="mb-5 flex flex-col gap-3 rounded-xl border border-slate-200 bg-white p-4 sm:flex-row">
        <label className="flex flex-1 items-center gap-2 rounded-md border border-slate-200 px-3 py-2">
          <Search size={16} className="text-slate-400" />
          <span className="sr-only">Search evidence</span>
          <input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search evidence, filename, task or metadata" className="w-full text-sm outline-none" />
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
            {evidence.length === 0 ? 'No backend evidence found' : 'No evidence matches this view'}
          </p>
          {evidence.length > 0 && (
            <p className="mt-1 text-sm text-slate-500">Try another search or evidence type.</p>
          )}
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {filtered.map((item) => {
            const task = tasks.find((entry) => entry.id === item.task_id)
            const metadata = Object.entries(item.evidence_metadata)

            return (
              <article
                key={item.id}
                className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm"
              >
                <EvidencePreview evidence={item} />

                <div className="p-4">
                  <p className="text-xs font-semibold text-slate-500">{item.id}</p>

                  <p className="mt-1 text-sm font-semibold">
                    {evidenceTypeLabel(item.evidence_type)}
                  </p>

                  <p className="mt-2 break-all text-sm text-slate-700">
                    {item.original_filename ?? 'Filename unavailable'}
                  </p>

                  <p className="mt-3 text-xs text-slate-500">
                    Linked task: {task ? `${task.title} (${item.task_id})` : item.task_id}
                  </p>

                  {item.mime_type && (
                    <p className="mt-1 text-xs text-slate-500">
                      MIME type: {item.mime_type}
                    </p>
                  )}

                  <time className="mt-3 block text-xs text-slate-400">
                    Uploaded {new Date(item.created_at).toLocaleString()}
                  </time>

                  {item.captured_at && (
                    <time className="mt-1 block text-xs text-slate-400">
                      Captured {new Date(item.captured_at).toLocaleString()}
                    </time>
                  )}

                  {metadata.length > 0 && (
                    <dl className="mt-3 border-t border-slate-100 pt-3">
                      <dt className="mb-1 text-xs font-medium text-slate-600">
                        Metadata
                      </dt>

                      {metadata.map(([key, value]) => (
                        <div
                          key={key}
                          className="mt-1 grid grid-cols-[auto_1fr] gap-x-2 text-xs"
                        >
                          <dt className="font-medium text-slate-500">{key}</dt>
                          <dd className="break-all text-slate-600">
                            {typeof value === 'string'
                              ? value
                              : JSON.stringify(value) ?? String(value)}
                          </dd>
                        </div>
                      ))}
                    </dl>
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
