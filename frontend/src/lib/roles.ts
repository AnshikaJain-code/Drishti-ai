import type { RoleDefinition, UserRole } from '../types/domain'

export const roleAccess = {
  all: ['Field Worker', 'Reviewer', 'Administrator'],
  workspace: ['Field Worker', 'Administrator'],
  review: ['Reviewer', 'Administrator'],
  administrator: ['Administrator'],
} as const satisfies Record<string, readonly UserRole[]>

export const roles: readonly RoleDefinition[] = [
  {
    role: 'Administrator',
    description: 'Workspace administration and system configuration.',
    permissions: ['manage_users', 'manage_workspace', 'manage_settings'],
  },
  {
    role: 'Field Worker',
    description: 'Capture field tasks and supporting evidence.',
    permissions: ['create_tasks', 'capture_evidence', 'view_assigned_tasks'],
  },
  {
    role: 'Reviewer',
    description: 'Review submitted evidence and record expert review decisions.',
    permissions: ['review_tasks', 'request_evidence', 'approve_for_professional_review'],
  },
]

export const roleNames: readonly UserRole[] = roles.map((definition) => definition.role)
