import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { PasswordField } from '../../components/PasswordField'
import { AuthLayout } from '../../layout/AuthLayout'
import { DemoAuthError, resetDemoPassword } from '../../lib/demoAuth'

export function ForgotPasswordPage() {
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const [success, setSuccess] = useState(false)

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const email = String(form.get('email') ?? '').trim()
    const password = String(form.get('password') ?? '')
    const confirmation = String(form.get('confirmPassword') ?? '')
    if (!email || !password || !confirmation) {
      setError('Complete every required field.')
      return
    }
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
      setError('Enter a valid work email address.')
      return
    }
    if (password.length < 8) {
      setError('Password must be at least 8 characters.')
      return
    }
    if (password !== confirmation) {
      setError('Passwords do not match.')
      return
    }
    setError('')
    setLoading(true)
    try {
      resetDemoPassword(email, password)
      setLoading(false)
      setSuccess(true)
    } catch (reason) {
      setError(
        reason instanceof DemoAuthError
          ? reason.message
          : 'The demo password could not be reset.',
      )
      setLoading(false)
    }
  }

  return (
    <AuthLayout eyebrow="Password recovery" title="Reset your password">
      <p className="mt-2 text-sm leading-6 text-slate-500">
        Set a new password for an existing demo account. No email is sent. This local demo flow is not secure and does not use a backend.
      </p>
      <form onSubmit={handleSubmit} className="mt-6 space-y-5" noValidate>
        {error && <p role="alert" className="rounded-md border border-red-200 bg-red-50 px-3 py-2.5 text-sm text-red-700">{error}</p>}
        {success && <p role="status" className="rounded-md border border-emerald-200 bg-emerald-50 px-3 py-2.5 text-sm text-emerald-700">Demo password updated in this browser. Sign in with your new password.</p>}
        <label className="block text-sm font-medium text-slate-700">
          Work email
          <input name="email" type="email" autoComplete="email" placeholder="name@organization.com" className="mt-1.5 w-full rounded-md border border-slate-300 px-3 py-2.5 text-sm font-normal text-slate-950 outline-none focus:border-blue-600" />
        </label>
        <PasswordField name="password" label="New password" placeholder="At least 8 characters" autoComplete="new-password" />
        <PasswordField name="confirmPassword" label="Confirm new password" placeholder="Re-enter new password" autoComplete="new-password" />
        <button type="submit" disabled={loading} className="w-full rounded-md bg-slate-950 px-4 py-2.5 text-sm font-medium text-white hover:bg-slate-800 disabled:cursor-wait disabled:opacity-70">
          {loading ? 'Updating password...' : 'Update demo password'}
        </button>
        <p className="text-center text-sm">
          <Link to="/login" className="font-medium text-blue-700 hover:text-blue-800">Return to sign in</Link>
        </p>
      </form>
    </AuthLayout>
  )
}
