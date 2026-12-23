import type { ApiRequestOptions } from './apiClient'

export type ExtractionModality = 'audio' | 'image'

export type ImageRegion = {
  x: number
  y: number
  width: number
  height: number
}

export type ExtractionSourceReference = {
  evidence_id: string
  modality: ExtractionModality
  audio_start_seconds: number | null
  audio_end_seconds: number | null
  image_region: ImageRegion | null
  supporting_excerpt: string | null
}

export type ExtractionUncertainty = {
  code: string
  message: string
  source_evidence_ids: string[]
}

export type ObservationProposal = {
  observation_type: string
  extracted_value: unknown
  confidence: number | null
  source_references: ExtractionSourceReference[]
  explanation: string | null
  uncertainty_notes: string[]
  review_status: 'proposed'
}

export type AudioTranscriptionSegment = {
  start_seconds: number
  end_seconds: number
  text: string
}

export type AudioTranscriptionResult = {
  source_evidence_id: string
  transcript: string
  segments: AudioTranscriptionSegment[]
  uncertainties: ExtractionUncertainty[]
}

export type AudioObservationResult = {
  source_evidence_id: string
  observations: ObservationProposal[]
  uncertainties: ExtractionUncertainty[]
}

export type VisualExtractionResult = {
  source_evidence_id: string
  observations: ObservationProposal[]
  uncertainties: ExtractionUncertainty[]
}

export type ExtractionResponse = {
  task_id: string
  evidence_ids: string[]
  proposed_observations: ObservationProposal[]
  audio_transcription: AudioTranscriptionResult | null
  visual_extraction: VisualExtractionResult | null
  uncertainties: ExtractionUncertainty[]
}

export type EvidenceGraphEvidenceNode = {
  node_type: 'evidence'
  id: string
  evidence_type: 'image' | 'audio' | 'video' | 'document'
  mime_type: string | null
  captured_at: string | null
  created_at: string
}

export type EvidenceGraphObservationNode = {
  node_type: 'observation'
  id: string
  observation_type: string
  extracted_value: unknown
  confidence: number | null
  extraction_source: string | null
  created_at: string
  updated_at: string
}

export type EvidenceGraphFindingNode = {
  node_type: 'validation_finding'
  id: string
  finding_type: string
  status: string
  rule_id: string | null
  details: Record<string, unknown>
  created_at: string
  updated_at: string
}

export type EvidenceGraphEdge = {
  id: string
  source_evidence_id: string
  target_observation_id: string
  relationship_type: string
  relationship_metadata: Record<string, unknown>
  created_at: string
}

export type FindingObservationGraphEdge = {
  id: string
  source_finding_id: string
  target_observation_id: string
  relationship_type: string
  relationship_metadata: Record<string, unknown>
  created_at: string
}

export type EvidenceGraphResponse = {
  task_id: string
  evidence: EvidenceGraphEvidenceNode[]
  observations: EvidenceGraphObservationNode[]
  findings: EvidenceGraphFindingNode[]
  evidence_observation_edges: EvidenceGraphEdge[]
  finding_observation_edges: FindingObservationGraphEdge[]
}

type AuthenticatedRequest = <T>(
  path: string,
  options?: Omit<ApiRequestOptions, 'token'>,
) => Promise<T>

export function createExtractionApi(request: AuthenticatedRequest) {
  return {
    extract: (taskId: string, evidenceIds: string[]) =>
      request<ExtractionResponse>(
        `/tasks/${encodeURIComponent(taskId)}/extract`,
        {
          method: 'POST',
          body: JSON.stringify({ task_id: taskId, evidence_ids: evidenceIds }),
        },
      ),
    getEvidenceGraph: (taskId: string) =>
      request<EvidenceGraphResponse>(
        `/tasks/${encodeURIComponent(taskId)}/evidence-graph`,
      ),
  }
}
