import { useState, type ReactNode } from 'react'
import { Menu, Search } from 'lucide-react'
import { Sidebar } from '../components/Sidebar'

export function AppShell({ children }: { children: ReactNode }) {
  const [activeItem, setActiveItem] = useState('Overview')

  return (
    <div className="flex min-h-screen bg-slate-100">
      <div className="hidden lg:block">
        <Sidebar activeItem={activeItem} onNavigate={setActiveItem} />
      </div>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex h-16 items-center justify-between border-b border-slate-200 bg-white px-4 lg:px-8">
          <div className="flex items-center gap-3">
            <button type="button" className="flex size-9 items-center justify-center rounded-md border border-slate-200 text-slate-600 lg:hidden" aria-label="Open navigation">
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
        </header>

        <main className="flex-1 overflow-auto p-4 lg:p-8">{children}</main>
      </div>
    </div>
  )
}
