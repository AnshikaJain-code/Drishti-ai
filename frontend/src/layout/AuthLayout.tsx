import type { ReactNode } from 'react'
import { ShieldCheck } from 'lucide-react'

export function AuthLayout({
  eyebrow,
  title,
  children,
}: {
  eyebrow: string
  title: string
  children: ReactNode
}) {
  return (
    <main className="grid min-h-dvh bg-slate-100 lg:grid-cols-[minmax(320px,0.82fr)_minmax(520px,1.18fr)]">
      <section className="hidden bg-slate-950 px-12 py-10 text-white lg:flex lg:flex-col">
        <div className="flex items-center gap-3">
          <div className="flex size-10 items-center justify-center rounded-lg bg-blue-600 text-base font-bold">
            D
          </div>
          <div>
            <p className="text-base font-semibold">DRISHTI</p>
            <p className="text-xs text-slate-400">AI Evidence Platform</p>
          </div>
        </div>

        <div className="my-auto max-w-lg">
          <div className="mb-7 flex size-12 items-center justify-center rounded-xl border border-slate-700 bg-slate-900">
            <ShieldCheck size={24} className="text-blue-400" aria-hidden="true" />
          </div>

          <p className="text-sm font-semibold tracking-wide text-blue-400">
            ENTERPRISE FIELD OPERATIONS
          </p>

          <h1 className="mt-4 text-4xl font-semibold leading-[1.2] tracking-tight">
            Document work on-site.
            <span className="block text-blue-400">
              Turn evidence into confidence.
            </span>
          </h1>

          <p className="mt-6 max-w-md text-base leading-7 text-slate-400">
            Capture field evidence, structure observations, and help experts review
            every task with clarity.
          </p>
        </div>

        <p className="text-xs text-slate-500">DRISHTI · AI Evidence Platform</p>
      </section>

      <section className="flex min-h-dvh items-center justify-center px-4 py-8 sm:px-8">
        <div className="w-full max-w-md">
          <div className="mb-8 flex items-center gap-3 lg:hidden">
            <div className="flex size-10 items-center justify-center rounded-lg bg-blue-600 text-base font-bold text-white">
              D
            </div>
            <div>
              <p className="text-sm font-semibold text-slate-950">DRISHTI</p>
              <p className="text-xs text-slate-500">AI Evidence Platform</p>
            </div>
          </div>
          <p className="text-sm font-medium text-blue-700">{eyebrow}</p>
          <h1 className="mt-1 text-2xl font-semibold tracking-tight text-slate-950">{title}</h1>
          {children}
        </div>
      </section>
    </main>
  )
}
