import { useEffect, useMemo, useRef, useState, type FormEvent } from 'react'
import { ArrowLeft, Camera, Clock3, Upload } from 'lucide-react'
import { Link, useParams } from 'react-router-dom'
import { useAuth } from '../hooks/useAuth'
import { useTasks } from '../hooks/useTasks'
import { ApiError } from '../lib/apiClient'
import {
  createEvidenceApi,
  evidenceTypeLabel,
  type EvidenceResponse,
  type UploadEvidenceType,
} from '../lib/evidenceApi'
import {
  nextTaskStatus,
  taskStatusLabel,
  type TaskResponse,
} from '../lib/tasksApi'
import { StatusBadge } from '../ui/StatusBadge'
import { EvidencePreview } from '../components/EvidencePreview'

type TaskDetailState =
  | { taskId: string; status: 'ready'; task: TaskResponse }
  | { taskId: string; status: 'error'; error: string }

type TaskEvidenceState =
  | { taskId: string; status: 'ready'; items: EvidenceResponse[] }
  | { taskId: string; status: 'error'; error: string }

const MAX_UPLOAD_SIZE = 20 * 1024 * 1024

function uploadTypeForFile(file: File): UploadEvidenceType | null {
  const extension = file.name.split('.').pop()?.toLowerCase()
  if (extension && ['jpg', 'jpeg', 'png'].includes(extension)) return 'image'
  if (extension && ['mp3', 'wav', 'ogg'].includes(extension)) return 'audio'
  return null
}

function statusTone(status: TaskResponse['status']): 'neutral' | 'warning' | 'success' {
  if (status === 'completed') return 'success'
  if (status === 'submitted' || status === 'under_review') return 'warning'
  return 'neutral'
}

export function TaskDetailsPage() {
  const { taskId } = useParams()
  const { user, request, requestBlob } = useAuth()
  const { getTask, updateTask } = useTasks()
  const evidenceApi = useMemo(
  () => createEvidenceApi(request, requestBlob),
  [request, requestBlob],
)
  const [detail, setDetail] = useState<TaskDetailState | null>(null)
  const [attempt, setAttempt] = useState(0)
  const [taskEvidenceState, setTaskEvidenceState] = useState<TaskEvidenceState | null>(null)
  const evidenceRequestId = useRef(0)
  const [evidenceAttempt, setEvidenceAttempt] = useState(0)
  const [selectedFile, setSelectedFile] = useState<File | null>(null)
  const [uploading, setUploading] = useState(false)
  const [uploadError, setUploadError] = useState('')
  const [uploadSuccess, setUploadSuccess] = useState('')
  const fileInputRef = useRef<HTMLInputElement>(null)
  const [updating, setUpdating] = useState(false)
  const [updateError, setUpdateError] = useState('')

  useEffect(() => {
    if (!taskId) return
    let active = true
    void getTask(taskId, true)
      .then((task) => {
        if (active) setDetail({ taskId, status: 'ready', task })
      })
      .catch((reason: unknown) => {
        if (!active) return
        setDetail({
          taskId,
          status: 'error',
          error: reason instanceof Error ? reason.message : 'The task could not be loaded.',
        })
      })
    return () => {
      active = false
    }
  }, [getTask, taskId, attempt])

  useEffect(() => {
    if (!taskId) return
    let active = true
    const requestId = ++evidenceRequestId.current
    void evidenceApi.list(taskId)
      .then((items) => {
        if (active && requestId === evidenceRequestId.current) {
          setTaskEvidenceState({ taskId, status: 'ready', items })
        }
      })
      .catch((reason: unknown) => {
        if (!active || requestId !== evidenceRequestId.current) return
        setTaskEvidenceState({
          taskId,
          status: 'error',
          error: reason instanceof Error
            ? reason.message
            : 'Evidence could not be loaded.',
        })
      })
    return () => {
      active = false
    }
  }, [evidenceApi, taskId, evidenceAttempt])

  const currentDetail = detail?.taskId === taskId ? detail : null
  const task = currentDetail?.status === 'ready' ? currentDetail.task : null
  const currentTaskEvidence = taskEvidenceState?.taskId === taskId
    ? taskEvidenceState
    : null
  const nextStatus = task ? nextTaskStatus(task.status) : null
  const canAdvance =
    nextStatus !== null &&
    (user?.role === 'Administrator' ||
      (user?.role === 'Field Worker' &&
        (nextStatus === 'in_progress' || nextStatus === 'submitted')))

  async function handleEvidenceUpload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!task || !selectedFile) return

    const evidenceType = uploadTypeForFile(selectedFile)
    if (!evidenceType) {
      setUploadError('Choose a JPEG, PNG, MP3, WAV, or OGG file.')
      setUploadSuccess('')
      return
    }
    if (selectedFile.size > MAX_UPLOAD_SIZE) {
      setUploadError('Evidence files must not exceed 20 MB.')
      setUploadSuccess('')
      return
    }

    setUploading(true)
    setUploadError('')
    setUploadSuccess('')
    try {
      await evidenceApi.upload(task.id, selectedFile, evidenceType)
      setSelectedFile(null)
      if (fileInputRef.current) fileInputRef.current.value = ''

      const requestId = ++evidenceRequestId.current
      try {
        const items = await evidenceApi.list(task.id)
        if (requestId === evidenceRequestId.current) {
          setTaskEvidenceState({ taskId: task.id, status: 'ready', items })
        }
        setUploadSuccess('Evidence uploaded successfully.')
      } catch {
        if (requestId === evidenceRequestId.current) {
          setTaskEvidenceState({
            taskId: task.id,
            status: 'error',
            error: 'The evidence was uploaded, but the list could not be refreshed.',
          })
        }
        setUploadSuccess('Evidence uploaded successfully.')
      }
    } catch (reason) {
      setUploadError(
        reason instanceof Error
          ? reason.message
          : 'The evidence could not be uploaded.',
      )
    } finally {
      setUploading(false)
    }
  }

  async function advanceTask() {
    if (!task || !nextStatus) return
    setUpdating(true)
    setUpdateError('')
    try {
      const updatedTask = await updateTask(task.id, { status: nextStatus })
      setDetail({ taskId: task.id, status: 'ready', task: updatedTask })
    } catch (reason) {
      setUpdateError(
        reason instanceof ApiError
          ? reason.message
          : 'The task status could not be updated.',
      )
    } finally {
      setUpdating(false)
    }
  }

  if (!taskId) {
    return <div className="rounded-xl border border-slate-200 bg-white p-8">Task not found.</div>
  }

  if (!currentDetail) {
    return (
      <div role="status" className="rounded-xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-500">
        Loading task…
      </div>
    )
  }

  if (currentDetail.status === 'error') {
    return (
      <div className="rounded-xl border border-slate-200 bg-white p-10 text-center">
        <p role="alert" className="text-sm text-red-700">{currentDetail.error}</p>
        <button
          type="button"
          onClick={() => setAttempt((current) => current + 1)}
          className="mt-4 rounded-md border border-slate-300 px-4 py-2 text-sm font-medium"
        >
          Retry
        </button>
        <Link className="ml-3 text-sm font-medium text-blue-700" to="/tasks">Return to field tasks</Link>
      </div>
    )
  }

  if (!task) {
    return (
      <div role="status" className="rounded-xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-500">
        Loading task…
      </div>
    )
  }

  return (
    <div className="mx-auto max-w-7xl">
      <Link to="/tasks" className="mb-5 inline-flex items-center gap-2 text-sm font-medium text-slate-600 hover:text-slate-900">
        <ArrowLeft size={16} aria-hidden="true" /> Field tasks
      </Link>
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-start">
        <div>
          <p className="text-sm font-medium text-blue-700">BACKEND TASK · {task.id}</p>
          <h1 className="mt-1 text-2xl font-semibold text-slate-950">{task.title}</h1>
        </div>
        <StatusBadge tone={statusTone(task.status)}>{taskStatusLabel(task.status)}</StatusBadge>
      </div>

      <div className="mt-6 grid gap-6 xl:grid-cols-[minmax(0,1fr)_320px]">
        <div className="space-y-6">
          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="text-sm font-semibold">Task information</h2>
            <p className="mt-3 text-sm leading-6 text-slate-600">
              {task.description || 'No description provided.'}
            </p>
            <dl className="mt-5 grid gap-4 sm:grid-cols-2">
              <div>
                <dt className="text-xs text-slate-500">Protocol ID</dt>
                <dd className="mt-1 break-all text-sm font-medium">{task.protocol_id}</dd>
              </div>
              <div>
                <dt className="text-xs text-slate-500">Assigned worker ID</dt>
                <dd className="mt-1 break-all text-sm font-medium">{task.assigned_worker_id ?? 'Unassigned'}</dd>
              </div>
            </dl>
          </section>

          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="text-sm font-semibold">Task timeline</h2>
            <div className="mt-4 space-y-3 text-sm">
              <p className="flex items-center gap-2 text-slate-600">
                <Clock3 size={15} aria-hidden="true" />
                Created {new Date(task.created_at).toLocaleString()}
              </p>
              <p className="flex items-center gap-2 text-slate-600">
                <Clock3 size={15} aria-hidden="true" />
                Last updated {new Date(task.updated_at).toLocaleString()}
              </p>
            </div>
          </section>

          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="flex items-center gap-2">
              <Camera size={16} aria-hidden="true" />
              <h2 className="text-sm font-semibold">Evidence</h2>
            </div>
            {!currentTaskEvidence ? (
              <p role="status" className="mt-4 text-sm text-slate-500">Loading task evidence…</p>
            ) : currentTaskEvidence.status === 'error' ? (
              <div className="mt-4">
                <p role="alert" className="text-sm text-red-700">{currentTaskEvidence.error}</p>
                <button
                  type="button"
                  onClick={() => {
                    setTaskEvidenceState(null)
                    setEvidenceAttempt((current) => current + 1)
                  }}
                  className="mt-3 rounded-md border border-slate-300 px-3 py-1.5 text-sm font-medium"
                >
                  Retry loading evidence
                </button>
              </div>
            ) : currentTaskEvidence.items.length === 0 ? (
              <p className="mt-4 text-sm text-slate-500">No evidence has been uploaded for this task.</p>
            ) : (
              <div className="mt-4 grid gap-3 sm:grid-cols-2">
                {currentTaskEvidence.items.map((item) => (
                  <article key={item.id} className="rounded-lg border border-slate-200 p-3">
                    <p className="text-sm font-medium">
                      {evidenceTypeLabel(item.evidence_type)}
                    </p>
                    <EvidencePreview evidence={item} />
                    <p className="mt-2 break-all text-sm text-slate-700">
                      {item.original_filename ?? 'Filename unavailable'}
                    </p>
                    <time className="mt-1 block text-xs text-slate-500">
                      Uploaded {new Date(item.created_at).toLocaleString()}
                    </time>
                  </article>
                ))}
              </div>
            )}

            {uploadError && <p role="alert" className="mt-4 text-sm text-red-700">{uploadError}</p>}
            {uploadSuccess && <p role="status" className="mt-4 text-sm text-emerald-700">{uploadSuccess}</p>}
            <form onSubmit={handleEvidenceUpload} className="mt-5 flex flex-col gap-3 sm:flex-row sm:items-end">
              <label className="flex-1 text-sm font-medium text-slate-700">
                Upload image or audio
                <input
                  ref={fileInputRef}
                  type="file"
                  accept=".jpg,.jpeg,.png,.mp3,.wav,.ogg,image/jpeg,image/png,audio/mpeg,audio/mp3,audio/wav,audio/wave,audio/x-wav,audio/ogg"
                  onChange={(event) => {
                    setSelectedFile(event.target.files?.[0] ?? null)
                    setUploadError('')
                    setUploadSuccess('')
                  }}
                  disabled={uploading}
                  className="mt-2 block w-full text-sm file:mr-3 file:rounded-md file:border-0 file:bg-slate-100 file:px-3 file:py-2 file:text-sm file:font-medium file:text-slate-700"
                />
                <span className="mt-1 block text-xs font-normal text-slate-500">
                  JPEG, PNG, MP3, or WAV; maximum 20 MB.
                </span>
              </label>
              <button
                type="submit"
                disabled={!selectedFile || uploading}
                className="inline-flex items-center justify-center gap-2 rounded-md bg-slate-900 px-4 py-2 text-sm font-medium text-white disabled:cursor-not-allowed disabled:opacity-60"
              >
                <Upload size={15} aria-hidden="true" />
                {uploading ? 'Uploading…' : 'Upload evidence'}
              </button>
            </form>
          </section>
        </div>

        <aside className="space-y-6">
          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="text-sm font-semibold">Task status</h2>
            <p className="mt-3 text-sm text-slate-600">
              {taskStatusLabel(task.status)}
            </p>
            {canAdvance && nextStatus && (
              <>
                {updateError && <p role="alert" className="mt-3 text-sm text-red-700">{updateError}</p>}
                <button
                  type="button"
                  onClick={() => void advanceTask()}
                  disabled={updating}
                  className="mt-4 w-full rounded-md bg-slate-900 px-4 py-2 text-sm font-medium text-white disabled:cursor-wait disabled:opacity-70"
                >
                  {updating ? 'Updating…' : `Move to ${taskStatusLabel(nextStatus)}`}
                </button>
              </>
            )}
          </section>
        </aside>
      </div>
    </div>
  )
}
