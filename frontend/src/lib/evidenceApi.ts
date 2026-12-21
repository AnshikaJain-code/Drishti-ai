import type { ApiRequestOptions } from './apiClient'

export type EvidenceType = 'image' | 'audio' | 'video' | 'document'
export type UploadEvidenceType = Extract<EvidenceType, 'image' | 'audio'>

export type EvidenceResponse = {
  id: string
  task_id: string
  evidence_type: EvidenceType
  original_filename: string | null
  mime_type: string | null
  captured_at: string | null
  evidence_metadata: Record<string, unknown>
  created_at: string
}

export type EvidenceUpdateInput = {
  original_filename?: string | null
  mime_type?: string | null
  captured_at?: string | null
}

type AuthenticatedRequest = <T>(
  path: string,
  options?: Omit<ApiRequestOptions, 'token'>,
) => Promise<T>

type AuthenticatedBlobRequest = (
  path: string,
  options?: Omit<ApiRequestOptions, 'token'>,
) => Promise<Blob>

export function createEvidenceApi(
  request: AuthenticatedRequest,
  requestBlob: AuthenticatedBlobRequest,
) {
  return {
    list: async (taskId?: string): Promise<EvidenceResponse[]> => {
      const evidence: EvidenceResponse[] = []
      let skip = 0

      while (true) {
        const query = new URLSearchParams({
          skip: String(skip),
          limit: '100',
        })
        if (taskId) query.set('task_id', taskId)

        const page = await request<EvidenceResponse[]>(
          `/evidence/?${query.toString()}`,
        )
        evidence.push(...page)
        if (page.length < 100) {
          return evidence.sort(
            (left, right) =>
              Date.parse(right.created_at) - Date.parse(left.created_at),
          )
        }
        skip += page.length
      }
    },
    get: (evidenceId: string) =>
      request<EvidenceResponse>(`/evidence/${encodeURIComponent(evidenceId)}`),
    getContent: (evidenceId: string) =>
      requestBlob(
        `/evidence/${encodeURIComponent(evidenceId)}/content`,
      ),
    upload: (
      taskId: string,
      file: File,
      evidenceType: UploadEvidenceType,
    ) => {
      const formData = new FormData()
      formData.append('evidence_type', evidenceType)
      formData.append('file', file)

      return request<EvidenceResponse>(
        `/evidence/upload/${encodeURIComponent(taskId)}`,
        {
          method: 'POST',
          body: formData,
        },
      )
    },
    update: (evidenceId: string, input: EvidenceUpdateInput) =>
      request<EvidenceResponse>(
        `/evidence/${encodeURIComponent(evidenceId)}`,
        {
          method: 'PATCH',
          body: JSON.stringify(input),
        },
      ),
  }
}

export function evidenceTypeLabel(type: EvidenceType): string {
  switch (type) {
    case 'image':
      return 'Image'
    case 'audio':
      return 'Audio'
    case 'video':
      return 'Video'
    case 'document':
      return 'Document'
  }
}
