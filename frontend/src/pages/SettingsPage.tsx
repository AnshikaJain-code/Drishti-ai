import { useState } from 'react'
import { PageHeader } from '../ui/PageHeader'

export function SettingsPage() {
  const [protocolNote, setProtocolNote] = useState(
    'Illustrative field checklist only. Replace with versioned official protocol materials when integrated.',
  )
  const [saved, setSaved] = useState(false)

  return (
    <div className="mx-auto max-w-4xl">
      <PageHeader eyebrow="DEMO CONFIGURATION" title="Settings" description="Configure frontend demonstration behavior. This does not alter an official task protocol." />
      <form onSubmit={(event) => { event.preventDefault(); setSaved(true) }} className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <h2 className="text-sm font-semibold">Evidence protocol note</h2>
        <p className="mt-1 text-xs text-slate-500">Keep this configurable until official EY task protocol and case packs are integrated.</p>
        <textarea value={protocolNote} onChange={(event) => { setProtocolNote(event.target.value); setSaved(false) }} rows={4} className="mt-4 w-full rounded-md border border-slate-300 px-3 py-2 text-sm" />
        <div className="mt-5 flex items-center justify-between">
          {saved ? <p role="status" className="text-sm text-emerald-700">Demo configuration saved for this session.</p> : <p className="text-xs text-slate-500">Stored only in component state in this milestone.</p>}
          <button type="submit" className="rounded-md bg-slate-900 px-4 py-2 text-sm text-white">Save settings</button>
        </div>
      </form>
    </div>
  )
}
