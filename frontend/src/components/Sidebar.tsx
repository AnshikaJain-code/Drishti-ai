import { Bell, CircleHelp, Settings } from 'lucide-react'
import { NavLink } from 'react-router-dom'
import type { NavigationItem } from '../types/navigation'
import { useAuth } from '../hooks/useAuth'

type SidebarProps = {
  activeItem: string
  items: NavigationItem[]
}

function NavigationGroup({
  items,
  activeItem,
}: {
  items: NavigationItem[]
  activeItem: string
}) {
  return (
    <nav className="space-y-1" aria-label="Primary navigation">
      {items.map((item) => {
        const Icon = item.icon
        const isActive = item.label === activeItem

        return (
          <NavLink
            key={item.label}
            to={item.path ?? `/${item.label.toLowerCase().replaceAll(' ', '-')}`}
            className={`flex w-full items-center gap-3 rounded-md px-3 py-2 text-sm transition-colors ${
              isActive
                ? 'bg-slate-800 text-white'
                : 'text-slate-300 hover:bg-slate-800/70 hover:text-white'
            }`}
            aria-current={isActive ? 'page' : undefined}
          >
            <Icon size={18} strokeWidth={1.8} aria-hidden="true" />
            <span>{item.label}</span>
          </NavLink>
        )
      })}
    </nav>
  )
}

export function Sidebar({ activeItem, items }: SidebarProps) {
  const { user } = useAuth()
  const initials = user?.name
    .trim()
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part.charAt(0))
    .join('')
    .toUpperCase() || 'U'

  return (
    <aside className="flex h-dvh w-64 shrink-0 flex-col overflow-y-auto border-r border-slate-800 bg-slate-950 px-4 py-5 text-slate-100">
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
        <NavigationGroup items={items} activeItem={activeItem} />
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
            {initials}
          </div>
          <div className="min-w-0">
            <p className="truncate text-sm font-medium">{user?.name ?? 'Account'}</p>
            <p className="truncate text-xs text-slate-400">{user?.role ?? ''}</p>
          </div>
          <Bell className="ml-auto text-slate-400" size={16} aria-hidden="true" />
        </button>
      </div>
    </aside>
  )
}
