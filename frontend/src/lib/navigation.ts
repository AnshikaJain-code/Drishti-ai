import {
  BarChart3,
  ClipboardCheck,
  FileCheck2,
  LayoutDashboard,
  Settings,
  ShieldCheck,
} from 'lucide-react'
import type { NavigationItem } from '../types/navigation'

export const primaryNavigation: NavigationItem[] = [
  { label: 'Overview', icon: LayoutDashboard, path: '/' },
  { label: 'Field Tasks', icon: ClipboardCheck, path: '/tasks' },
  { label: 'Evidence Explorer', icon: FileCheck2, path: '/evidence' },
  { label: 'Review Queue', icon: ShieldCheck, path: '/review' },
  { label: 'Reports', icon: BarChart3, path: '/reports' },
  { label: 'Settings', icon: Settings, path: '/settings' },
]
