import type { LucideIcon } from 'lucide-react'

type StatCardProps = {
  title: string
  value: string
  detail: string
  icon: LucideIcon
}

export function StatCard({ title, value, detail, icon: Icon }: StatCardProps) {
  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="flex items-start justify-between">
        <div>
          <p className="text-sm font-medium text-slate-500">{title}</p>
          <p className="mt-2 text-3xl font-semibold tracking-tight text-slate-950">{value}</p>
        </div>
        <div className="flex size-10 items-center justify-center rounded-lg bg-slate-100 text-slate-600">
          <Icon size={20} strokeWidth={1.8} aria-hidden="true" />
        </div>
      </div>
      <p className="mt-3 text-xs text-slate-500">{detail}</p>
    </section>
  )
}
