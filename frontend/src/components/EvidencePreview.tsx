import { useEffect, useMemo, useRef, useState } from 'react'
import { FileAudio, FileImage, FileText } from 'lucide-react'
import { useAuth } from '../hooks/useAuth'
import {
  createEvidenceApi,
  type EvidenceResponse,
} from '../lib/evidenceApi'

type PreviewKind = 'image' | 'audio'

type PreviewState =
  | {
      evidenceId: string
      attempt: number
      status: 'ready'
      url: string
    }
  | {
      evidenceId: string
      attempt: number
      status: 'error'
      error: string
    }

const IMAGE_MIME_TYPES = new Set(['image/jpeg', 'image/png'])
const AUDIO_MIME_TYPES = new Set([
  'audio/mpeg',
  'audio/mp3',
  'audio/wav',
  'audio/wave',
  'audio/x-wav',
  'audio/ogg',
])

function previewKindForEvidence(
  evidence: EvidenceResponse,
): PreviewKind | null {
  const mimeType = evidence.mime_type?.toLowerCase()
  if (evidence.evidence_type === 'image' && mimeType && IMAGE_MIME_TYPES.has(mimeType)) {
    return 'image'
  }
  if (evidence.evidence_type === 'audio' && mimeType && AUDIO_MIME_TYPES.has(mimeType)) {
    return 'audio'
  }
  return null
}

function PreviewIcon({ evidenceType }: { evidenceType: EvidenceResponse['evidence_type'] }) {
  if (evidenceType === 'audio') {
    return <FileAudio size={32} className="text-slate-400" aria-hidden="true" />
  }
  if (evidenceType === 'document') {
    return <FileText size={32} className="text-slate-400" aria-hidden="true" />
  }
  return <FileImage size={32} className="text-slate-400" aria-hidden="true" />
}

export function EvidencePreview({
  evidence,
  audioSeek,
}: {
  evidence: EvidenceResponse
  audioSeek?: { evidenceId: string; seconds: number; requestId: number } | null
}) {
  const { request, requestBlob } = useAuth()
  const evidenceApi = useMemo(
    () => createEvidenceApi(request, requestBlob),
    [request, requestBlob],
  )
  const [previewState, setPreviewState] = useState<PreviewState | null>(null)
  const [attempt, setAttempt] = useState(0)
  const previewUrlRef = useRef<string | null>(null)
  const previewKind = previewKindForEvidence(evidence)
  const audioRef = useRef<HTMLAudioElement>(null)

  useEffect(() => {
    if (!previewKind) return

    let active = true
    let objectUrl: string | null = null
    void evidenceApi.getContent(evidence.id)
      .then((blob) => {
        const url = URL.createObjectURL(blob)
        if (!active) {
          URL.revokeObjectURL(url)
          return
        }
        objectUrl = url
        previewUrlRef.current = url
        setPreviewState({
          evidenceId: evidence.id,
          attempt,
          status: 'ready',
          url,
        })
      })
      .catch((reason: unknown) => {
        if (!active) return
        setPreviewState({
          evidenceId: evidence.id,
          attempt,
          status: 'error',
          error: reason instanceof Error
            ? reason.message
            : 'Evidence preview is unavailable.',
        })
      })

    return () => {
      active = false
      if (objectUrl) {
        URL.revokeObjectURL(objectUrl)
        if (previewUrlRef.current === objectUrl) previewUrlRef.current = null
      }
    }
  }, [attempt, evidence.id, evidenceApi, previewKind])

  useEffect(() => {
    if (
      !audioSeek ||
      audioSeek.evidenceId !== evidence.id ||
      previewKind !== 'audio'
    ) return
    const audio = audioRef.current
    if (!audio) return
    audio.currentTime = audioSeek.seconds
    void audio.play().catch(() => undefined)
  }, [audioSeek, evidence.id, previewKind])

  function markPreviewUnavailable() {
    const objectUrl = previewUrlRef.current
    if (objectUrl) {
      URL.revokeObjectURL(objectUrl)
      previewUrlRef.current = null
    }
    setPreviewState({
      evidenceId: evidence.id,
      attempt,
      status: 'error',
      error: 'The evidence content could not be displayed.',
    })
  }

  const currentPreview =
    previewState?.evidenceId === evidence.id && previewState.attempt === attempt
      ? previewState
      : null

  return (
    <div className="flex h-56 w-full items-center justify-center overflow-hidden bg-slate-100 p-3">
      {!previewKind ? (
        <PreviewIcon evidenceType={evidence.evidence_type} />
      ) : !currentPreview ? (
        <p role="status" className="text-sm text-slate-500">Loading preview…</p>
      ) : currentPreview.status === 'error' ? (
        <div className="text-center">
          <PreviewIcon evidenceType={evidence.evidence_type} />
          <p role="alert" className="mt-2 text-xs text-red-700">{currentPreview.error}</p>
          <button
            type="button"
            onClick={() => setAttempt((current) => current + 1)}
            className="mt-2 text-xs font-medium text-blue-700 hover:text-blue-800"
          >
            Retry preview
          </button>
        </div>
      ) : previewKind === 'image' ? (
        <img
          src={currentPreview.url}
          alt={evidence.original_filename ?? 'Evidence image'}
          onError={markPreviewUnavailable}
          className="h-full w-full object-contain"
        />
      ) : (
        <audio
          ref={audioRef}
          controls
          preload="metadata"
          src={currentPreview.url}
          onError={markPreviewUnavailable}
          className="w-full"
        />
      )}
    </div>
  )
}
