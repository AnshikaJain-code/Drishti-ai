import { useEffect, useMemo, useRef, useState, type FormEvent } from 'react'
import { ArrowLeft, BrainCircuit, Camera, Clock3, Upload } from 'lucide-react'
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
import { EvidenceGraphProvenance } from '../components/EvidenceGraphProvenance'
import {
  createExtractionApi,
  type EvidenceGraphResponse,
  type ExtractionResponse,
  type ObservationProposal,
} from '../lib/extractionApi'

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

function formatTimestamp(seconds: number): string {
  const safeSeconds = Math.max(0, Math.floor(seconds))
  const minutes = Math.floor(safeSeconds / 60)
  const remainder = String(safeSeconds % 60).padStart(2, '0')
  return `${minutes}:${remainder}`
}

function formatExtractedValue(value: unknown): string {
  if (typeof value === 'string') return value
  if (value === null) return 'null'
  try {
    return JSON.stringify(value, null, 2)
  } catch {
    return String(value)
  }
}

function uncertaintyLabel(code: string): string {
  if (code === 'provider_unavailable') return 'Provider unavailable'
  if (code === 'image_ambiguous') return 'Image validation'
  if (code === 'audio_unclear') return 'Audio validation'
  return code.replace(/_/g, ' ')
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
  const extractionApi = useMemo(() => createExtractionApi(request), [request])
  const [selectedEvidenceIds, setSelectedEvidenceIds] = useState<Set<string>>(new Set())
  const [extracting, setExtracting] = useState(false)
  const [extractionError, setExtractionError] = useState('')
  const [extractionResult, setExtractionResult] = useState<ExtractionResponse | null>(null)
  const [evidenceGraph, setEvidenceGraph] = useState<EvidenceGraphResponse | null>(null)
  const [graphError, setGraphError] = useState('')
  const [audioSeek, setAudioSeek] = useState<{ evidenceId: string; seconds: number; requestId: number } | null>(null)
  const [seekRequestId, setSeekRequestId] = useState(0)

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
  const extractionEvidence =
    currentTaskEvidence?.status === 'ready' ? currentTaskEvidence.items : []
  const selectedEvidence = extractionEvidence.filter((item) =>
    selectedEvidenceIds.has(item.id),
  )
  const selectedImageCount = selectedEvidence.filter(
    (item) => item.evidence_type === 'image',
  ).length
  const selectedAudioCount = selectedEvidence.filter(
    (item) => item.evidence_type === 'audio',
  ).length
  const canRunExtraction =
    selectedEvidenceIds.size > 0 &&
    selectedImageCount <= 1 &&
    selectedAudioCount <= 1 &&
    !extracting &&
    (user?.role === 'Field Worker' || user?.role === 'Administrator')
  const hasProviderUnavailable =
    extractionResult?.uncertainties.some(
      (uncertainty) => uncertainty.code === 'provider_unavailable',
    ) ?? false

  function toggleEvidenceSelection(item: EvidenceResponse) {
    if (item.evidence_type !== 'image' && item.evidence_type !== 'audio') return
    setSelectedEvidenceIds((current) => {
      const next = new Set(current)
      if (next.has(item.id)) {
        next.delete(item.id)
      } else if (
        item.evidence_type === 'image'
          ? selectedImageCount >= 1
          : selectedAudioCount >= 1
      ) {
        return current
      } else {
        next.add(item.id)
      }
      return next
    })
    setExtractionError('')
    setExtractionResult(null)
    setEvidenceGraph(null)
  }

  async function runExtraction() {
    if (!task || !canRunExtraction) return
    const evidenceIds = extractionEvidence
      .filter((item) => selectedEvidenceIds.has(item.id))
      .map((item) => item.id)
    const currentResultIds = extractionResult?.evidence_ids
    if (
      !currentResultIds ||
      currentResultIds.length !== evidenceIds.length ||
      !currentResultIds.every((id) => evidenceIds.includes(id))
    ) {
      setExtractionResult(null)
      setEvidenceGraph(null)
    }
    setExtracting(true)
    setExtractionError('')
    setGraphError('')
    try {
      const response = await extractionApi.extract(task.id, evidenceIds)
      setExtractionResult(response)
      try {
        setEvidenceGraph(await extractionApi.getEvidenceGraph(task.id))
      } catch (reason) {
        setEvidenceGraph(null)
        setGraphError(
          reason instanceof Error
            ? reason.message
            : 'The evidence graph could not be loaded.',
        )
      }
    } catch (reason) {
      setExtractionError(
        reason instanceof ApiError
          ? reason.message
          : reason instanceof Error
            ? reason.message
            : 'AI extraction could not be completed.',
      )
    } finally {
      setExtracting(false)
    }
  }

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
                    <div className="flex items-center justify-between gap-3">
                      <p className="text-sm font-medium">
                        {evidenceTypeLabel(item.evidence_type)}
                      </p>
                      {(item.evidence_type === 'image' || item.evidence_type === 'audio') ? (
                        <label className="inline-flex items-center gap-2 text-xs font-medium text-slate-700">
                          <input
                            type="checkbox"
                            checked={selectedEvidenceIds.has(item.id)}
                            disabled={
                              !selectedEvidenceIds.has(item.id) &&
                              (item.evidence_type === 'image'
                                ? selectedImageCount >= 1
                                : selectedAudioCount >= 1)
                            }
                            onChange={() => toggleEvidenceSelection(item)}
                            className="h-4 w-4 rounded border-slate-300"
                          />
                          Select for extraction
                        </label>
                      ) : (
                        <span className="text-xs text-slate-500">Unsupported for AI extraction</span>
                      )}
                    </div>
                    <div className="mt-2">
                      <EvidencePreview
                        evidence={item}
                        audioSeek={
                          item.evidence_type === 'audio'
                            ? audioSeek?.evidenceId === item.id
                              ? audioSeek
                              : null
                            : null
                        }
                      />
                    </div>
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

          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="flex items-start justify-between gap-4">
              <div>
                <div className="flex items-center gap-2">
                  <BrainCircuit size={17} aria-hidden="true" />
                  <h2 className="text-sm font-semibold">AI Extraction</h2>
                </div>
                <p className="mt-2 text-sm text-slate-600">
                  Select up to one image and one audio file. Unsupported video and document evidence will not be processed.
                </p>
              </div>
              <span className="shrink-0 rounded-full bg-blue-50 px-2.5 py-1 text-xs font-semibold text-blue-700">
                AI proposed
              </span>
            </div>

            <div className="mt-4 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <p className="text-xs text-slate-500">
                {selectedEvidenceIds.size === 0
                  ? 'Select image or audio evidence to enable extraction.'
                  : `${selectedEvidenceIds.size} evidence item${selectedEvidenceIds.size === 1 ? '' : 's'} selected (${selectedImageCount} image, ${selectedAudioCount} audio).`}
              </p>
              <button
                type="button"
                onClick={() => void runExtraction()}
                disabled={!canRunExtraction}
                className="inline-flex items-center justify-center gap-2 rounded-md bg-blue-700 px-4 py-2 text-sm font-medium text-white hover:bg-blue-800 disabled:cursor-not-allowed disabled:opacity-60"
              >
                <BrainCircuit size={15} aria-hidden="true" />
                {extracting
                  ? 'Running AI Extraction…'
                  : extractionError || hasProviderUnavailable
                    ? 'Retry extraction'
                    : 'Run AI Extraction'}
              </button>
            </div>

            {extractionError && (
              <p role="alert" className="mt-4 rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
                {extractionResult && 'The latest attempt failed; the previous result is still shown. '}
                {extractionError}
              </p>
            )}

            {extracting && (
              <p role="status" className="mt-4 text-sm text-slate-600">
                Processing evidence with the configured AI providers…
              </p>
            )}

            {extractionResult && extractionResult.task_id === taskId && (
              <div className="mt-5 space-y-5">
                {hasProviderUnavailable &&
                  extractionResult.proposed_observations.length > 0 && (
                    <p role="status" className="rounded-md border border-amber-200 bg-amber-50 px-3 py-3 text-sm text-amber-900">
                      Partial extraction succeeded. Results from the available provider are shown below; retry to attempt extraction again.
                    </p>
                  )}
                {extractionResult.proposed_observations.length === 0 && (
                  <p className="rounded-md border border-slate-200 bg-slate-50 px-3 py-3 text-sm text-slate-600">
                    The provider returned no proposed observations.
                  </p>
                )}

                {extractionResult.audio_transcription && (() => {
                  const transcription = extractionResult.audio_transcription
                  const sourceEvidence = extractionEvidence.find(
                    (item) => item.id === transcription.source_evidence_id,
                  )
                  return (
                    <article className="rounded-lg border border-slate-200">
                      <div className="border-b border-slate-200 px-4 py-3">
                        <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Audio transcription</p>
                        <p className="mt-1 text-sm font-medium">
                          {sourceEvidence?.original_filename ?? 'Audio evidence'}
                        </p>
                      </div>
                      <div className="space-y-4 p-4">
                        <div>
                          <h3 className="text-xs font-semibold text-slate-600">Original transcript</h3>
                          <p className="mt-2 whitespace-pre-wrap text-sm leading-6 text-slate-700">
                            {transcription.transcript || 'No transcript text was returned.'}
                          </p>
                        </div>
                        <div>
                          <h3 className="text-xs font-semibold text-slate-600">Timestamped segments</h3>
                          {transcription.segments.length === 0 ? (
                            <p className="mt-2 text-sm text-slate-500">No transcription segments were returned.</p>
                          ) : (
                            <div className="mt-2 space-y-2">
                              {transcription.segments.map((segment, index) => (
                                <button
                                  type="button"
                                  key={`${segment.start_seconds}-${segment.end_seconds}-${index}`}
                                  onClick={() => {
                                    const nextRequestId = seekRequestId + 1
                                    setSeekRequestId(nextRequestId)
                                    setAudioSeek({
                                      evidenceId: transcription.source_evidence_id,
                                      seconds: segment.start_seconds,
                                      requestId: nextRequestId,
                                    })
                                  }}
                                  className="grid w-full grid-cols-[72px_1fr] gap-3 rounded-md border border-slate-200 px-3 py-2 text-left hover:bg-slate-50"
                                >
                                  <span className="text-xs font-semibold text-blue-700">
                                    {formatTimestamp(segment.start_seconds)}–{formatTimestamp(segment.end_seconds)}
                                  </span>
                                  <span className="text-sm text-slate-700">{segment.text}</span>
                                </button>
                              ))}
                            </div>
                          )}
                        </div>
                      </div>
                    </article>
                  )
                })()}

                {extractionResult.visual_extraction && (() => {
                  const visual = extractionResult.visual_extraction
                  const sourceEvidence = extractionEvidence.find(
                    (item) => item.id === visual.source_evidence_id,
                  )
                  return (
                    <article className="rounded-lg border border-slate-200 p-4">
                      <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Visual extraction</p>
                      <p className="mt-1 text-sm font-medium">
                        {sourceEvidence?.original_filename ?? 'Image evidence'}
                      </p>
                      {visual.observations.length === 0 ? (
                        <p className="mt-3 text-sm text-slate-500">No image-derived observations were returned.</p>
                      ) : (
                        <p className="mt-3 text-sm text-slate-600">
                          {visual.observations.length} proposed image observation{visual.observations.length === 1 ? '' : 's'}.
                        </p>
                      )}
                    </article>
                  )
                })()}

                <div>
                  <div className="mb-3 flex items-center justify-between gap-3">
                    <h3 className="text-sm font-semibold">Proposed observations</h3>
                    <span className="text-xs text-slate-500">No proposal is a reviewed finding</span>
                  </div>
                  {extractionResult.proposed_observations.length === 0 ? (
                    <p className="text-sm text-slate-500">No proposed observations to review.</p>
                  ) : (
                    <div className="space-y-3">
                      {extractionResult.proposed_observations.map((proposal: ObservationProposal, index) => (
                        <details key={`${proposal.observation_type}-${index}`} className="rounded-lg border border-slate-200">
                          <summary className="cursor-pointer list-none px-4 py-3">
                            <div className="flex items-start justify-between gap-3">
                              <div>
                                <p className="text-sm font-semibold text-slate-900">{proposal.observation_type}</p>
                                <p className="mt-1 text-xs text-slate-500">
                                  AI proposed · review status: {proposal.review_status}
                                </p>
                              </div>
                              {proposal.confidence !== null && (
                                <span className="shrink-0 rounded-full bg-amber-50 px-2 py-1 text-xs font-semibold text-amber-800">
                                  {Math.round(proposal.confidence * 100)}% confidence
                                </span>
                              )}
                            </div>
                          </summary>
                          <div className="border-t border-slate-200 px-4 py-4">
                            <dl className="grid gap-4 sm:grid-cols-2">
                              <div>
                                <dt className="text-xs font-medium text-slate-500">Extracted value</dt>
                                <dd className="mt-1 whitespace-pre-wrap break-words text-sm text-slate-800">
                                  {formatExtractedValue(proposal.extracted_value)}
                                </dd>
                              </div>
                              <div>
                                <dt className="text-xs font-medium text-slate-500">Confidence</dt>
                                <dd className="mt-1 text-sm text-slate-800">
                                  {proposal.confidence === null ? 'Not provided' : `${Math.round(proposal.confidence * 100)}%`}
                                </dd>
                              </div>
                            </dl>
                            {proposal.explanation && (
                              <p className="mt-4 text-sm leading-6 text-slate-700">
                                <span className="font-medium">Explanation:</span> {proposal.explanation}
                              </p>
                            )}
                            {proposal.uncertainty_notes.length > 0 && (
                              <div className="mt-4 rounded-md border border-amber-200 bg-amber-50 p-3">
                                <p className="text-xs font-semibold text-amber-900">Uncertainty notes</p>
                                <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-amber-900">
                                  {proposal.uncertainty_notes.map((note, noteIndex) => (
                                    <li key={noteIndex}>{note}</li>
                                  ))}
                                </ul>
                              </div>
                            )}
                            <div className="mt-4">
                              <p className="text-xs font-medium text-slate-500">Source evidence and provenance</p>
                              <div className="mt-2 space-y-2">
                                {proposal.source_references.map((reference, referenceIndex) => {
                                  const sourceEvidence = extractionEvidence.find(
                                    (item) => item.id === reference.evidence_id,
                                  )
                                  return (
                                    <div key={`${reference.evidence_id}-${referenceIndex}`} className="rounded-md bg-slate-50 px-3 py-2 text-xs text-slate-600">
                                      <p className="font-semibold">
                                        {reference.modality === 'audio' ? 'Audio' : 'Image'} · {sourceEvidence?.original_filename ?? 'Evidence file'}
                                      </p>
                                      {reference.audio_start_seconds !== null && reference.audio_end_seconds !== null && (
                                        <button
                                          type="button"
                                          onClick={() => {
                                            const nextRequestId = seekRequestId + 1
                                            setSeekRequestId(nextRequestId)
                                            setAudioSeek({
                                              evidenceId: reference.evidence_id,
                                              seconds: reference.audio_start_seconds as number,
                                              requestId: nextRequestId,
                                            })
                                          }}
                                          className="mt-1 font-medium text-blue-700"
                                        >
                                          Timestamp {formatTimestamp(reference.audio_start_seconds)}–{formatTimestamp(reference.audio_end_seconds)}
                                        </button>
                                      )}
                                      {reference.image_region && (
                                        <p className="mt-1">
                                          Region: x {reference.image_region.x.toFixed(2)}, y {reference.image_region.y.toFixed(2)}, width {reference.image_region.width.toFixed(2)}, height {reference.image_region.height.toFixed(2)}
                                        </p>
                                      )}
                                      {reference.supporting_excerpt && (
                                        <p className="mt-1 italic">“{reference.supporting_excerpt}”</p>
                                      )}
                                    </div>
                                  )
                                })}
                              </div>
                            </div>
                          </div>
                        </details>
                      ))}
                    </div>
                  )}
                </div>

                <div className="rounded-lg border border-amber-200 bg-amber-50 p-4">
                  <h3 className="text-sm font-semibold text-amber-950">Uncertainties and provider status</h3>
                  {extractionResult.uncertainties.length === 0 ? (
                    <p className="mt-2 text-sm text-amber-900">
                      No provider uncertainties were reported. This does not verify the evidence or professional findings.
                    </p>
                  ) : (
                    <ul className="mt-2 space-y-2">
                      {extractionResult.uncertainties.map((uncertainty, index) => (
                        <li key={`${uncertainty.code}-${index}`} className="text-sm text-amber-950">
                          <span className="font-semibold">{uncertaintyLabel(uncertainty.code)}:</span> {uncertainty.message}
                        </li>
                      ))}
                    </ul>
                  )}
                </div>

                <EvidenceGraphProvenance
                  evidenceGraph={evidenceGraph}
                  graphError={graphError}
                />
              </div>
            )}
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
