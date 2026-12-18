import {
  ClipboardCheck,
  FileCheck2,
  LayoutDashboard,
  MapPin,
  ShieldCheck,
  Users,
} from 'lucide-react'
import type { NavigationItem } from '../types/navigation'

export const primaryNavigation: NavigationItem[] = [
  { label: 'Overview', icon: LayoutDashboard },
  { label: 'Field Tasks', icon: ClipboardCheck },
  { label: 'Evidence', icon: FileCheck2 },
  { label: 'Locations', icon: MapPin },
]

export const managementNavigation: NavigationItem[] = [
  { label: 'Review Queue', icon: ShieldCheck },
  { label: 'Team', icon: Users },
]
