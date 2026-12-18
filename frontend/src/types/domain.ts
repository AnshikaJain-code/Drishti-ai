export type TaskStatus =
  | 'Draft'
  | 'In Progress'
  | 'Incomplete'
  | 'Ready for Review'

export type Priority = 'Low' | 'Medium' | 'High' | 'Critical'

export type EvidenceType =
  | 'Photograph'
  | 'Audio'
  | 'Document'
  | 'Location'
  | 'Worker Observation'

export type VerificationStatus =
  | 'Pending'
  | 'Verified'
  | 'Contradictory'
  | 'Missing'

export type Activity = {
  id: string
  timestamp: string
  title: string
  detail: string
}

export type EvidenceChecklistItem = {
  id: string
  label: string
  complete: boolean
  configurable: true
}

export type Evidence = {
  id: string
  taskId: string
  type: EvidenceType
  source: string
  capturedAt: string
  description: string
  verification: VerificationStatus
  dataUrl?: string
  mimeType?: string
  conflictNote?: string
  checklistItemIds?: string[]
}

export type FieldTask = {
  id: string
  title: string
  equipmentId: string
  location: string
  workerName: string
  description: string
  priority: Priority
  status: TaskStatus
  createdAt: string
  submittedAt?: string
  checklist: EvidenceChecklistItem[]
  activity: Activity[]
  reviewerComment?: string
  reviewDecision?: 'Pending' | 'Requested Evidence' | 'Approved for Professional Review' | 'Escalated'
}

export type UserRole = 'Administrator' | 'Field Worker' | 'Reviewer' | 'Manager'

export type RoleDefinition = {
  role: UserRole
  description: string
  permissions: readonly string[]
}
