import { useEffect, useState, type FormEvent } from 'react'
import { ArrowLeft, TriangleAlert } from 'lucide-react'
import { Link, useParams } from 'react-router-dom'
import { useDrishtiStore } from '../hooks/useDrishtiStore'
import { StatusBadge } from '../ui/StatusBadge'

export function ExpertReviewPage() {
  const { taskId } = useParams()
  const { tasks, evidence, updateEvidenceVerification, updateReview } = useDrishtiStore()
  const [comment, setComment] = useState('')
  const [error, setError] = useState('')
  const task = tasks.find((item) => item.id === taskId)

  useEffect(() => {
    setComment(task?.reviewerComment ?? '')
  }, [taskId, task?.reviewerComment])

  if (!task) return <div className="rounded-xl border border-slate-200 bg-white p-8">Case not found.</div>
  const currentTask = task

  const taskEvidence = evidence.filter((item) => item.taskId === task.id)
  const missing = task.checklist.filter((item) => !item.complete)

  function submitReview(decision: 'Pending' | 'Requested Evidence' | 'Approved for Professional Review' | 'Escalated') {
    if (!comment.trim() && decision !== 'Pending') {
      setError('Record a reviewer comment before updating this case.')
      return
    }
    setError('')
    updateReview(currentTask.id, decision, comment)
  }

  function handleComment(event: FormEvent) {
    event.preventDefault()
  }

  return (
    <div className="mx-auto max-w-7xl">
      <Link to="/review" className="mb-5 inline-flex items-center gap-2 text-sm text-slate-600"><ArrowLeft size={16} /> Review queue</Link>
      <div className="flex flex-col justify-between gap-3 sm:flex-row">
        <div>
          <p className="text-sm font-medium text-blue-700">{task.id} · DEMO REVIEW</p>
          <h1 className="mt-1 text-2xl font-semibold">{task.title}</h1>
        </div>
        <StatusBadge tone="warning">{task.reviewDecision ?? 'Pending'}</StatusBadge>
      </div>
      <div className="mt-6 grid gap-6 xl:grid-cols-[minmax(0,1fr)_340px]">
        <div className="space-y-6">
          <section className="rounded-xl border border-slate-200 bg-white p-5">
            <h2 className="text-sm font-semibold">Submitted evidence</h2>
            {taskEvidence.length === 0 ? <p className="mt-4 text-sm text-slate-500">No evidence is linked to this demo task.</p> : (
              <div className="mt-4 space-y-3">
                {taskEvidence.map((item) => (
                  <article key={item.id} className="rounded-lg border border-slate-200 p-4">
                    {item.dataUrl?.startsWith('data:image') && <img src={item.dataUrl} alt="" className="mb-3 max-h-64 w-full rounded-md object-cover" />}
                    {(item.dataUrl?.startsWith('blob:') || item.dataUrl?.startsWith('data:audio')) && <audio controls src={item.dataUrl} className="mb-3 w-full" />}
                    <div className="flex items-start justify-between gap-3">
                      <div><p className="text-xs font-semibold text-slate-500">{item.id}</p><p className="mt-1 text-sm font-medium">{item.type}</p></div>
                      <select value={item.verification} onChange={(event) => updateEvidenceVerification(item.id, event.target.value as typeof item.verification)} className="rounded-md border border-slate-300 px-2 py-1 text-xs">
                        <option>Pending</option><option>Verified</option><option>Contradictory</option><option>Missing</option>
                      </select>
                    </div>
                    <p className="mt-3 text-sm text-slate-600">{item.description}</p>
                    <p className="mt-2 text-xs text-slate-500">Source: {item.source}</p>
                  </article>
                ))}
              </div>
            )}
          </section>
          <section className="rounded-xl border border-slate-200 bg-white p-5">
            <h2 className="text-sm font-semibold">Missing or unresolved items</h2>
            {missing.length === 0 ? <p className="mt-3 text-sm text-slate-500">No illustrative checklist items are missing.</p> : (
              <ul className="mt-3 space-y-2">
                {missing.map((item) => <li key={item.id} className="flex items-center gap-2 text-sm text-slate-700"><TriangleAlert size={15} className="text-amber-600" /> {item.label}</li>)}
              </ul>
            )}
          </section>
        </div>

        <aside className="rounded-xl border border-slate-200 bg-white p-5">
          <h2 className="text-sm font-semibold">Reviewer decision</h2>
          <p className="mt-2 text-xs leading-5 text-slate-500">This record does not represent an AI, safety, or engineering determination.</p>
          <form onSubmit={handleComment} className="mt-4">
            <label className="text-sm font-medium">
              Reviewer comments
              <textarea value={comment} onChange={(event) => setComment(event.target.value)} rows={5} className="mt-2 w-full rounded-md border border-slate-300 px-3 py-2 font-normal" />
            </label>
            {error && <p role="alert" className="mt-3 text-xs text-red-700">{error}</p>}
            {task.reviewerComment && <p className="mt-3 rounded-md bg-slate-50 p-3 text-xs text-slate-600">Saved comment: {task.reviewerComment}</p>}
            <div className="mt-5 space-y-2">
              <button type="button" onClick={() => submitReview('Requested Evidence')} className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm">Request additional evidence</button>
              <button type="button" onClick={() => submitReview('Approved for Professional Review')} className="w-full rounded-md bg-slate-900 px-3 py-2 text-sm text-white">Approve for further professional review</button>
              <button type="button" onClick={() => submitReview('Escalated')} className="w-full rounded-md border border-red-200 px-3 py-2 text-sm text-red-700">Escalate unresolved case</button>
            </div>
          </form>
        </aside>
      </div>
    </div>
  )
}
