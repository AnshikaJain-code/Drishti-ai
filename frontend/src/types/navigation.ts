import type { LucideIcon } from 'lucide-react'
import type { UserRole } from './domain'

export type NavigationItem = {
  label: string
  icon: LucideIcon
  path?: string
  allowedRoles: readonly UserRole[]
}
