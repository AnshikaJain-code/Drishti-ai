import type { RoleDefinition, UserRole } from '../types/domain'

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
  {
    role: 'Manager',
    description: 'Monitor operations, review progress, and oversee reports.',
    permissions: ['view_reports', 'view_operations', 'manage_task_assignments'],
  },
]

export const roleNames: readonly UserRole[] = roles.map((definition) => definition.role)
