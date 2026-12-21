import { type ReactNode, useState } from 'react'
import { LogOut, Menu, Search } from 'lucide-react'
import { NavLink, useLocation, useNavigate } from 'react-router-dom'
import { Sidebar } from '../components/Sidebar'
import { navigationForRole } from '../lib/navigation'
import { useAuth } from '../hooks/useAuth'

function titleForPath(pathname: string): string {
  if (pathname.startsWith('/tasks')) return 'Field Tasks'
  if (pathname.startsWith('/evidence')) return 'Evidence Explorer'
  if (pathname.startsWith('/review')) return 'Review Queue'
  if (pathname.startsWith('/reports')) return 'Reports'
  if (pathname.startsWith('/settings')) return 'Settings'
  return 'Overview'
}

export function AppShell({ children }: { children: ReactNode }) {
  const [mobileOpen, setMobileOpen] = useState(false)
  const location = useLocation()
  const navigate = useNavigate()
  const { user, logout, error } = useAuth()
  const navigation = user ? navigationForRole(user.role) : []
  const activeItem = titleForPath(location.pathname)

  return (
    <div className="flex h-dvh overflow-hidden bg-slate-100">
      <div className="hidden h-dvh shrink-0 lg:block">
        <Sidebar
          activeItem={activeItem}
          items={navigation}
        />
      </div>

      {mobileOpen && (
        <div className="fixed inset-0 z-40 lg:hidden">
          <button
            type="button"
            className="absolute inset-0 bg-slate-950/40"
            aria-label="Close navigation"
            onClick={() => setMobileOpen(false)}
          />
          <aside className="relative h-dvh w-64 overflow-y-auto bg-slate-950 p-4 text-white">
            <div className="mb-6 flex items-center gap-3 px-2">
              <div className="flex size-9 items-center justify-center rounded-lg bg-blue-600 text-sm font-bold">D</div>
              <div>
                <p className="text-sm font-semibold">DRISHTI</p>
                <p className="text-xs text-slate-400">AI Evidence Platform</p>
              </div>
            </div>
            <nav className="space-y-1">
              {navigation.map((item) => (
                <NavLink
                  key={item.label}
                  to={item.path ?? `/${item.label.toLowerCase().replaceAll(' ', '-')}`}
                  onClick={() => setMobileOpen(false)}
                  className={({ isActive }) =>
                    `flex items-center gap-3 rounded-md px-3 py-2 text-sm ${
                      isActive ? 'bg-slate-800 text-white' : 'text-slate-300'
                    }`
                  }
                >
                  <item.icon size={18} aria-hidden="true" />
                  {item.label}
                </NavLink>
              ))}
            </nav>
          </aside>
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col overflow-hidden">
        <header className="sticky top-0 z-20 flex h-16 shrink-0 items-center justify-between border-b border-slate-200 bg-white px-4 lg:px-8">
          <div className="flex items-center gap-3">
            <button type="button" onClick={() => setMobileOpen(true)} className="flex size-9 items-center justify-center rounded-md border border-slate-200 text-slate-600 lg:hidden" aria-label="Open navigation">
              <Menu size={19} aria-hidden="true" />
            </button>
            <div>
              <p className="text-sm font-semibold text-slate-900">{activeItem}</p>
              <p className="text-xs text-slate-500">Operations workspace</p>
            </div>
          </div>

          <label className="hidden w-full max-w-sm items-center gap-2 rounded-md border border-slate-200 bg-slate-50 px-3 py-2 md:flex">
            <Search size={16} className="text-slate-400" aria-hidden="true" />
            <span className="sr-only">Search workspace</span>
            <input type="search" placeholder="Search tasks or evidence" className="w-full bg-transparent text-sm text-slate-900 outline-none placeholder:text-slate-400" />
          </label>
          <div className="flex items-center gap-2 pl-3">
            <span className="hidden text-sm text-slate-600 sm:inline">{user?.name ?? 'Account'}</span>
            <button
              type="button"
              onClick={() => {
                logout()
                navigate('/login', { replace: true })
              }}
              className="inline-flex items-center gap-2 rounded-md border border-slate-200 px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
              aria-label="Log out"
            >
              <LogOut size={16} aria-hidden="true" />
              <span className="hidden sm:inline">Log out</span>
            </button>
          </div>
        </header>

        {error && (
          <p role="alert" className="border-b border-red-200 bg-red-50 px-4 py-2 text-sm text-red-700 lg:px-8">
            {error}
          </p>
        )}
        <main className="flex-1 overflow-auto p-4 lg:p-8">{children}</main>
      </div>
    </div>
  )
}
