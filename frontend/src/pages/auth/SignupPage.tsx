import { useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { PasswordField } from '../../components/PasswordField'
import { useAuth } from '../../hooks/useAuth'
import { AuthLayout } from '../../layout/AuthLayout'
import { ApiError } from '../../lib/apiClient'

export function SignupPage() {
  const navigate = useNavigate()
  const { signup } = useAuth()
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const fullName = String(form.get('fullName') ?? '').trim()
    const email = String(form.get('email') ?? '').trim()
    const password = String(form.get('password') ?? '')
    const confirmPassword = String(form.get('confirmPassword') ?? '')
    const accepted = form.get('terms') === 'on'

    if (!fullName || !email || !password || !confirmPassword) {
      setError('Complete every required field.')
      return
    }
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
      setError('Enter a valid work email address.')
      return
    }
    if (password.length < 12 || password.length > 128) {
      setError('Password must be between 12 and 128 characters.')
      return
    }
    if (password !== confirmPassword) {
      setError('Passwords do not match.')
      return
    }
    if (!accepted) {
      setError('Accept the terms to continue.')
      return
    }

    setError('')
    setLoading(true)
    try {
      await signup({ name: fullName, email, password })
      navigate('/login', {
        replace: true,
        state: { registeredEmail: email },
      })
    } catch (reason) {
      setError(
        reason instanceof ApiError
          ? reason.message
          : 'Account creation failed. Please try again.',
      )
    } finally {
      setLoading(false)
    }
  }

  return (
    <AuthLayout eyebrow="Create workspace" title="Create your DRISHTI account">
      <form onSubmit={handleSubmit} className="mt-6 space-y-4" noValidate>
        {error && <p role="alert" className="rounded-md border border-red-200 bg-red-50 px-3 py-2.5 text-sm text-red-700">{error}</p>}
        <p className="rounded-md border border-blue-200 bg-blue-50 px-3 py-2.5 text-xs leading-5 text-blue-800">
          New accounts are assigned the Field Worker role.
        </p>

        {[
          ['fullName', 'Full name', 'text', 'name', 'Alex Morgan'],
          ['email', 'Work email', 'email', 'email', 'name@organization.com'],
        ].map(([name, label, type, autoComplete, placeholder]) => (
          <label key={name} className="block text-sm font-medium text-slate-700">
            {label}
            <input
              name={name}
              type={type}
              autoComplete={autoComplete}
              placeholder={placeholder}
              className="mt-1.5 w-full rounded-md border border-slate-300 px-3 py-2.5 text-sm font-normal text-slate-950 outline-none focus:border-blue-600"
            />
          </label>
        ))}

        <PasswordField name="password" label="Password" placeholder="At least 12 characters" autoComplete="new-password" />
        <PasswordField name="confirmPassword" label="Confirm password" placeholder="Re-enter password" autoComplete="new-password" />

        <label className="flex items-start gap-2 text-sm text-slate-600">
          <input name="terms" type="checkbox" className="mt-0.5 size-4 accent-blue-700" />
          <span>I agree to the terms and understand that this account will have the Field Worker role.</span>
        </label>

        <button type="submit" disabled={loading} className="w-full rounded-md bg-slate-950 px-4 py-2.5 text-sm font-medium text-white hover:bg-slate-800 disabled:cursor-wait disabled:opacity-70">
          {loading ? 'Creating account...' : 'Create account'}
        </button>

        <p className="text-center text-sm text-slate-600">
          Already have an account?{' '}
          <Link to="/login" className="font-medium text-blue-700 hover:text-blue-800">Sign in</Link>
        </p>
      </form>
    </AuthLayout>
  )
}
