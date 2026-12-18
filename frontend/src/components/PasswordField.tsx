import { useState } from 'react'
import { Eye, EyeOff } from 'lucide-react'

export function PasswordField({
  name,
  label,
  placeholder,
  autoComplete,
}: {
  name: string
  label: string
  placeholder: string
  autoComplete: string
}) {
  const [visible, setVisible] = useState(false)

  return (
    <label className="block text-sm font-medium text-slate-700">
      {label}
      <div className="mt-1.5 flex items-center rounded-md border border-slate-300 bg-white focus-within:border-blue-600">
        <input
          name={name}
          type={visible ? 'text' : 'password'}
          autoComplete={autoComplete}
          placeholder={placeholder}
          className="min-w-0 flex-1 rounded-md px-3 py-2.5 text-sm font-normal text-slate-950 outline-none"
        />
        <button
          type="button"
          onClick={() => setVisible((current) => !current)}
          className="mr-1 flex size-9 shrink-0 items-center justify-center rounded-md text-slate-500 hover:bg-slate-100"
          aria-label={visible ? `Hide ${label.toLowerCase()}` : `Show ${label.toLowerCase()}`}
        >
          {visible ? <EyeOff size={17} /> : <Eye size={17} />}
        </button>
      </div>
    </label>
  )
}
