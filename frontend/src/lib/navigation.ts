import {
  BarChart3,
  ClipboardCheck,
  FileCheck2,
  LayoutDashboard,
  Settings,
  ShieldCheck,
} from 'lucide-react'
import type { NavigationItem } from '../types/navigation'
import type { UserRole } from '../types/domain'
import { roleAccess } from './roles'

export const primaryNavigation: NavigationItem[] = [
  { label: 'Overview', icon: LayoutDashboard, path: '/', allowedRoles: roleAccess.all },
  { label: 'Field Tasks', icon: ClipboardCheck, path: '/tasks', allowedRoles: roleAccess.workspace },
  { label: 'Evidence Explorer', icon: FileCheck2, path: '/evidence', allowedRoles: roleAccess.all },
  { label: 'Review Queue', icon: ShieldCheck, path: '/review', allowedRoles: roleAccess.review },
  { label: 'Reports', icon: BarChart3, path: '/reports', allowedRoles: roleAccess.review },
  { label: 'Settings', icon: Settings, path: '/settings', allowedRoles: roleAccess.administrator },
]

export function navigationForRole(role: UserRole): NavigationItem[] {
  return primaryNavigation.filter((item) => item.allowedRoles.includes(role))
}
