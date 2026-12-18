import { Bell, CircleHelp, Settings } from 'lucide-react'
import { managementNavigation, primaryNavigation } from '../lib/navigation'
import type { NavigationItem } from '../types/navigation'

type SidebarProps = {
  activeItem: string
  onNavigate: (label: string) => void
}

function NavigationGroup({
  items,
  activeItem,
  onNavigate,
}: {
  items: NavigationItem[]
  activeItem: string
  onNavigate: (label: string) => void
}) {
  return (
    <nav className="space-y-1" aria-label="Primary navigation">
      {items.map((item) => {
        const Icon = item.icon
        const isActive = item.label === activeItem

        return (
          <button
            key={item.label}
            type="button"
            onClick={() => onNavigate(item.label)}
            className={`flex w-full items-center gap-3 rounded-md px-3 py-2 text-sm transition-colors ${
              isActive
                ? 'bg-slate-800 text-white'
                : 'text-slate-300 hover:bg-slate-800/70 hover:text-white'
            }`}
            aria-current={isActive ? 'page' : undefined}
          >
            <Icon size={18} strokeWidth={1.8} aria-hidden="true" />
            <span>{item.label}</span>
          </button>
        )
      })}
    </nav>
  )
}

export function Sidebar({ activeItem, onNavigate }: SidebarProps) {
  return (
    <aside className="flex h-screen w-64 shrink-0 flex-col border-r border-slate-800 bg-slate-950 px-4 py-5 text-slate-100">
      <div className="flex items-center gap-3 px-2">
        <div className="flex size-9 items-center justify-center rounded-lg bg-blue-600 text-sm font-bold">
          D
        </div>
        <div>
          <p className="text-sm font-semibold">DRISHTI</p>
          <p className="text-xs text-slate-400">AI Evidence Platform</p>
        </div>
      </div>

      <div className="mt-8">
        <p className="mb-2 px-3 text-xs font-semibold uppercase tracking-wider text-slate-500">
          Workspace
        </p>
        <NavigationGroup
          items={primaryNavigation}
          activeItem={activeItem}
          onNavigate={onNavigate}
        />
      </div>

      <div className="mt-7">
        <p className="mb-2 px-3 text-xs font-semibold uppercase tracking-wider text-slate-500">
          Management
        </p>
        <NavigationGroup
          items={managementNavigation}
          activeItem={activeItem}
          onNavigate={onNavigate}
        />
      </div>

      <div className="mt-auto space-y-1 border-t border-slate-800 pt-4">
        <button type="button" className="flex w-full items-center gap-3 rounded-md px-3 py-2 text-sm text-slate-300 hover:bg-slate-800/70 hover:text-white">
          <CircleHelp size={18} strokeWidth={1.8} aria-hidden="true" />
          Help center
        </button>
        <button type="button" className="flex w-full items-center gap-3 rounded-md px-3 py-2 text-sm text-slate-300 hover:bg-slate-800/70 hover:text-white">
          <Settings size={18} strokeWidth={1.8} aria-hidden="true" />
          Settings
        </button>
        <button type="button" className="mt-3 flex w-full items-center gap-3 rounded-md px-2 py-2 text-left hover:bg-slate-800/70">
          <div className="flex size-8 items-center justify-center rounded-full bg-slate-700 text-xs font-semibold">
            AJ
          </div>
          <div className="min-w-0">
            <p className="truncate text-sm font-medium">Anshika Jain</p>
            <p className="truncate text-xs text-slate-400">Administrator</p>
          </div>
          <Bell className="ml-auto text-slate-400" size={16} aria-hidden="true" />
        </button>
      </div>
    </aside>
  )
}
