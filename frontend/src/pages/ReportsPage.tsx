import { Download, FileText } from 'lucide-react'
import { useDrishtiStore } from '../hooks/useDrishtiStore'
import { PageHeader } from '../ui/PageHeader'

export function ReportsPage() {
  const { tasks, evidence } = useDrishtiStore()

  function downloadReport(taskId: string) {
    const task = tasks.find((item) => item.id === taskId)
    if (!task) return
    const linkedEvidence = evidence.filter((item) => item.taskId === taskId)
    const missing = task.checklist.filter((item) => !item.complete).map((item) => item.label)
    const conflicts = linkedEvidence.filter((item) => item.verification === 'Contradictory')
    const report = [
      'DRISHTI AI DEMONSTRATION REPORT',
      'Clearly marked demo data - not an official professional or safety determination',
      '',
      `Task: ${task.title}`,
      `Task ID: ${task.id}`,
      `Worker: ${task.workerName}`,
      `Location: ${task.location}`,
      `Equipment: ${task.equipmentId}`,
      `Status: ${task.status}`,
      '',
      `Evidence completeness: ${task.checklist.filter((item) => item.complete).length}/${task.checklist.length} illustrative items complete`,
      `Missing evidence: ${missing.length ? missing.join('; ') : 'None recorded in demo checklist'}`,
      `Unresolved conflicts: ${conflicts.length ? conflicts.map((item) => item.description).join('; ') : 'None recorded'}`,
      `Review history: ${task.activity.map((item) => `${new Date(item.timestamp).toISOString()} - ${item.title}: ${item.detail}`).join('\n')}`,
      `Reviewer comment: ${task.reviewerComment ?? 'No reviewer comment recorded'}`,
    ].join('\n')
    const url = URL.createObjectURL(new Blob([report], { type: 'text/plain' }))
    const anchor = document.createElement('a')
    anchor.href = url
    anchor.download = `drishti-demo-report-${task.id}.txt`
    anchor.click()
    URL.revokeObjectURL(url)
  }

  return (
    <div className="mx-auto max-w-7xl">
      <PageHeader eyebrow="DEMONSTRATION" title="Reports" description="Generate clearly labelled demo reports from the current local workspace state." />
      {tasks.length === 0 ? (
        <div className="rounded-xl border border-slate-200 bg-white py-16 text-center text-sm text-slate-500">No demo tasks are available.</div>
      ) : (
        <div className="grid gap-4 lg:grid-cols-2">
          {tasks.map((task) => {
            const linkedEvidence = evidence.filter((item) => item.taskId === task.id)
            const complete = task.checklist.filter((item) => item.complete).length
            const conflicts = linkedEvidence.filter((item) => item.verification === 'Contradictory').length
            return (
              <article key={task.id} className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
                <div className="flex items-start gap-3">
                  <div className="flex size-10 items-center justify-center rounded-lg bg-slate-100"><FileText size={19} /></div>
                  <div><p className="text-xs font-semibold text-slate-500">{task.id}</p><h2 className="mt-1 text-base font-semibold">{task.title}</h2></div>
                </div>
                <dl className="mt-5 grid grid-cols-3 gap-3 text-center">
                  <div className="rounded-md bg-slate-50 p-3"><dt className="text-xs text-slate-500">Checklist</dt><dd className="mt-1 text-sm font-semibold">{complete}/{task.checklist.length}</dd></div>
                  <div className="rounded-md bg-slate-50 p-3"><dt className="text-xs text-slate-500">Missing</dt><dd className="mt-1 text-sm font-semibold">{task.checklist.length - complete}</dd></div>
                  <div className="rounded-md bg-slate-50 p-3"><dt className="text-xs text-slate-500">Conflicts</dt><dd className="mt-1 text-sm font-semibold">{conflicts}</dd></div>
                </dl>
                <button type="button" onClick={() => downloadReport(task.id)} className="mt-5 inline-flex items-center gap-2 rounded-md border border-slate-300 px-4 py-2 text-sm font-medium">
                  <Download size={16} /> Download demo report
                </button>
              </article>
            )
          })}
        </div>
      )}
    </div>
  )
}
