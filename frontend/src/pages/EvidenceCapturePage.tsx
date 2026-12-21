import { useEffect, useRef, useState, type ChangeEvent } from 'react'
import { Mic, Square, Trash2, Upload } from 'lucide-react'
import { useNavigate, useParams } from 'react-router-dom'
import { useDrishtiStore } from '../hooks/useDrishtiStore'
import type { EvidenceType } from '../types/domain'
import { PageHeader } from '../ui/PageHeader'

function encodeWav(audioBuffer: AudioBuffer): Blob {
  const channelCount = audioBuffer.numberOfChannels
  const sampleRate = audioBuffer.sampleRate
  const frameCount = audioBuffer.length
  const bytesPerSample = 2
  const buffer = new ArrayBuffer(44 + frameCount * channelCount * bytesPerSample)
  const view = new DataView(buffer)

  function writeText(offset: number, text: string) {
    for (let index = 0; index < text.length; index += 1) {
      view.setUint8(offset + index, text.charCodeAt(index))
    }
  }

  writeText(0, 'RIFF')
  view.setUint32(4, 36 + frameCount * channelCount * bytesPerSample, true)
  writeText(8, 'WAVE')
  writeText(12, 'fmt ')
  view.setUint32(16, 16, true)
  view.setUint16(20, 1, true)
  view.setUint16(22, channelCount, true)
  view.setUint32(24, sampleRate, true)
  view.setUint32(28, sampleRate * channelCount * bytesPerSample, true)
  view.setUint16(32, channelCount * bytesPerSample, true)
  view.setUint16(34, bytesPerSample * 8, true)
  writeText(36, 'data')
  view.setUint32(40, frameCount * channelCount * bytesPerSample, true)

  let offset = 44
  for (let frame = 0; frame < frameCount; frame += 1) {
    for (let channel = 0; channel < channelCount; channel += 1) {
      const sample = Math.max(-1, Math.min(1, audioBuffer.getChannelData(channel)[frame]))
      view.setInt16(offset, sample < 0 ? sample * 0x8000 : sample * 0x7fff, true)
      offset += bytesPerSample
    }
  }

  return new Blob([buffer], { type: 'audio/wav' })
}

async function convertRecordedAudio(blob: Blob): Promise<Blob> {
  try {
    const arrayBuffer = await blob.arrayBuffer()
    const context = new AudioContext()
    const audioBuffer = await context.decodeAudioData(arrayBuffer.slice(0))
    await context.close()
    return encodeWav(audioBuffer)
  } catch {
    return blob
  }
}

export function EvidenceCapturePage() {
  const { taskId } = useParams()
  const navigate = useNavigate()
  const { tasks, addEvidence } = useDrishtiStore()
  const task = tasks.find((item) => item.id === taskId)
  const [photos, setPhotos] = useState<Array<{ name: string; dataUrl: string }>>([])
  const [type, setType] = useState<EvidenceType>('Photograph')
  const [description, setDescription] = useState('')
  const [error, setError] = useState('')
  const [recording, setRecording] = useState(false)
  const [audioUrl, setAudioUrl] = useState('')
  const [audioBlob, setAudioBlob] = useState<Blob | null>(null)
  const [linkedChecklistIds, setLinkedChecklistIds] = useState<string[]>([])
  const recorderRef = useRef<MediaRecorder | null>(null)
  const chunksRef = useRef<Blob[]>([])

  useEffect(() => () => {
    if (audioUrl) URL.revokeObjectURL(audioUrl)
  }, [audioUrl])

  if (!task) return <div className="rounded-xl border border-slate-200 bg-white p-8">Task not found.</div>
  const currentTask = task

  function handlePhotos(event: ChangeEvent<HTMLInputElement>) {
    const files = Array.from(event.target.files ?? [])
    setError('')
    files.forEach((file) => {
      if (!file.type.startsWith('image/')) {
        setError('Only image files can be added as photographs.')
        return
      }
      const reader = new FileReader()
      reader.onload = () => setPhotos((current) => [
        ...current,
        { name: file.name, dataUrl: String(reader.result) },
      ])
      reader.onerror = () => setError('One of the selected images could not be read.')
      reader.readAsDataURL(file)
    })
  }

  async function startRecording() {
    setError('')
    if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
      setError('Audio recording is not supported by this browser.')
      return
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      const supportedMime = [
        'audio/webm;codecs=opus',
        'audio/webm',
        'audio/ogg;codecs=opus',
      ].find((mime) => MediaRecorder.isTypeSupported(mime))
      const recorder = supportedMime
        ? new MediaRecorder(stream, { mimeType: supportedMime })
        : new MediaRecorder(stream)
      chunksRef.current = []
      recorder.ondataavailable = (event) => {
        if (event.data.size) chunksRef.current.push(event.data)
      }
      recorder.onstop = async () => {
        const originalBlob = new Blob(chunksRef.current, {
          type: recorder.mimeType || supportedMime || 'audio/webm',
        })
        if (originalBlob.size === 0) {
          setError('The recording was empty. Try recording again.')
          setAudioBlob(null)
          stream.getTracks().forEach((track) => track.stop())
          return
        }
        const blob = await convertRecordedAudio(originalBlob)
        setAudioBlob(blob)
        setAudioUrl((current) => {
          if (current) URL.revokeObjectURL(current)
          return URL.createObjectURL(blob)
        })
        stream.getTracks().forEach((track) => track.stop())
      }
      recorder.onerror = () => {
        setError('The browser could not complete the audio recording.')
        setRecording(false)
        stream.getTracks().forEach((track) => track.stop())
      }
      recorder.start(250)
      recorderRef.current = recorder
      setRecording(true)
    } catch (reason) {
      const message = reason instanceof DOMException && reason.name === 'NotAllowedError'
        ? 'Microphone permission was denied. Allow microphone access and try again.'
        : 'Microphone access failed. Check the browser device settings and try again.'
      setError(message)
    }
  }

  function stopRecording() {
    if (recorderRef.current?.state === 'recording') {
      recorderRef.current.stop()
    }
    setRecording(false)
  }

  function blobToDataUrl(blob: Blob): Promise<string> {
    return new Promise((resolve, reject) => {
      const reader = new FileReader()
      reader.onload = () => resolve(String(reader.result))
      reader.onerror = () => reject(reader.error)
      reader.readAsDataURL(blob)
    })
  }

  async function saveEvidence() {
    if (!description.trim()) {
      setError('Add a description for the evidence.')
      return
    }
    if (photos.length === 0 && !audioBlob && type === 'Photograph') {
      setError('Add at least one photograph or select another evidence type.')
      return
    }
    try {
      for (const photo of photos) {
        addEvidence({
          taskId: currentTask.id,
          type: 'Photograph',
          source: 'Worker device upload (demo)',
          description: description.trim(),
          verification: 'Pending',
          dataUrl: photo.dataUrl,
          mimeType: 'image',
          checklistItemIds: linkedChecklistIds,
        })
      }
      if (audioBlob) {
        const recordedDataUrl = await blobToDataUrl(audioBlob)
        addEvidence({
          taskId: currentTask.id,
          type: 'Audio',
          source: 'Browser microphone recording (demo)',
          description: description.trim(),
          verification: 'Pending',
          dataUrl: recordedDataUrl,
          mimeType: audioBlob.type,
          checklistItemIds: linkedChecklistIds,
        })
      } else if (type !== 'Photograph' && photos.length === 0) {
        addEvidence({
          taskId: currentTask.id,
          type,
          source: 'Worker observation entry (demo)',
          description: description.trim(),
          verification: 'Pending',
          checklistItemIds: linkedChecklistIds,
        })
      }
    } catch {
      setError('The evidence could not be prepared for demo storage.')
      return
    }
    navigate(`/tasks/${currentTask.id}`)
  }

  return (
    <div className="mx-auto max-w-5xl">
      <PageHeader eyebrow={currentTask.id} title="Capture evidence" description="Frontend capture demonstration. No transcription or image analysis is performed." />
      {error && <p role="alert" className="mb-4 rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</p>}

      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_280px]">
        <section className="space-y-5 rounded-xl border border-slate-200 bg-white p-5">
          <label className="block text-sm font-medium">
            Evidence type
            <select value={type} onChange={(event) => setType(event.target.value as EvidenceType)} className="mt-2 w-full rounded-md border border-slate-300 px-3 py-2">
              <option>Photograph</option><option>Audio</option><option>Document</option><option>Location</option><option>Worker Observation</option>
            </select>
          </label>

          <label className="block text-sm font-medium">
            Observation description *
            <textarea value={description} onChange={(event) => setDescription(event.target.value)} rows={4} className="mt-2 w-full rounded-md border border-slate-300 px-3 py-2" />
          </label>

          <fieldset>
            <legend className="text-sm font-medium">Confirm linked demo checklist items</legend>
            <p className="mt-1 text-xs text-slate-500">
              Select only the requirements this evidence explicitly represents.
            </p>
            <div className="mt-3 space-y-2">
              {task.checklist.map((item) => (
                <label key={item.id} className="flex items-center gap-2 text-sm text-slate-700">
                  <input
                    type="checkbox"
                    checked={linkedChecklistIds.includes(item.id)}
                    onChange={(event) => setLinkedChecklistIds((current) =>
                      event.target.checked
                        ? [...current, item.id]
                        : current.filter((id) => id !== item.id),
                    )}
                    className="size-4 accent-blue-700"
                  />
                  {item.label}
                </label>
              ))}
            </div>
          </fieldset>

          <div>
            <p className="text-sm font-medium">Photographs</p>
            <label className="mt-2 flex min-h-32 cursor-pointer flex-col items-center justify-center rounded-lg border border-dashed border-slate-300 bg-slate-50 text-slate-500">
              <Upload size={22} aria-hidden="true" />
              <span className="mt-2 text-sm">Select multiple images</span>
              <input type="file" accept="image/*" multiple onChange={handlePhotos} className="sr-only" />
            </label>
            {photos.length > 0 && (
              <div className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-3">
                {photos.map((photo, index) => (
                  <div key={`${photo.name}-${index}`} className="relative">
                    <img src={photo.dataUrl} alt={photo.name} className="h-28 w-full rounded-md object-cover" />
                    <button type="button" onClick={() => setPhotos((current) => current.filter((_, itemIndex) => itemIndex !== index))} className="absolute right-2 top-2 flex size-7 items-center justify-center rounded-full bg-white text-red-600 shadow" aria-label={`Remove ${photo.name}`}>
                      <Trash2 size={14} />
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div>
            <p className="text-sm font-medium">Audio recording</p>
            <div className="mt-2 flex flex-wrap items-center gap-3 rounded-lg border border-slate-200 p-3">
              {!recording ? (
                <button type="button" onClick={startRecording} className="inline-flex items-center gap-2 rounded-md bg-slate-900 px-3 py-2 text-sm text-white">
                  <Mic size={16} /> Start recording
                </button>
              ) : (
                <button type="button" onClick={stopRecording} className="inline-flex items-center gap-2 rounded-md bg-red-600 px-3 py-2 text-sm text-white">
                  <Square size={15} /> Stop recording
                </button>
              )}
              {audioUrl && (
                <>
                  <audio
                    controls
                    src={audioUrl}
                    className="h-10 max-w-full"
                    onLoadedMetadata={(event) => {
                      const audio = event.currentTarget
                      if (!Number.isFinite(audio.duration)) {
                        audio.currentTime = Number.MAX_SAFE_INTEGER
                        audio.ontimeupdate = () => {
                          audio.currentTime = 0
                          audio.ontimeupdate = null
                        }
                      }
                    }}
                  />
                  <button
                    type="button"
                    onClick={() => {
                      URL.revokeObjectURL(audioUrl)
                      setAudioUrl('')
                      setAudioBlob(null)
                    }}
                    className="flex size-9 items-center justify-center rounded-md text-red-600 hover:bg-red-50"
                    aria-label="Remove recorded audio"
                  >
                    <Trash2 size={16} />
                  </button>
                </>
              )}
            </div>
          </div>

          <div className="flex justify-end gap-3">
            <button type="button" onClick={() => navigate(`/tasks/${task.id}`)} className="rounded-md border border-slate-300 px-4 py-2 text-sm">Cancel</button>
            <button type="button" onClick={saveEvidence} className="rounded-md bg-slate-900 px-4 py-2 text-sm text-white">Save demo evidence</button>
          </div>
        </section>

        <aside className="rounded-xl border border-slate-200 bg-white p-5">
          <h2 className="text-sm font-semibold">Linked task</h2>
          <p className="mt-3 text-sm font-medium">{task.title}</p>
          <p className="mt-1 text-xs text-slate-500">{task.id}</p>
        </aside>
      </div>
    </div>
  )
}
