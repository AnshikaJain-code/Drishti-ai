import { useState, type FormEvent } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { PasswordField } from '../../components/PasswordField'
import { useAuth } from '../../hooks/useAuth'
import { AuthLayout } from '../../layout/AuthLayout'
import { ApiError } from '../../lib/apiClient'
import { AuthStorageError } from '../../lib/authStorage'

export function LoginPage() {
  const navigate = useNavigate()
  const location = useLocation()
  const { login, error: sessionError } = useAuth()
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const routeState = location.state as {
    from?: { pathname?: string }
    registeredEmail?: string
  } | null
  const registeredEmail = routeState?.registeredEmail ?? ''

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const email = String(form.get('email') ?? '').trim()
    const password = String(form.get('password') ?? '')
    if (!email || !password) {
      setError('Enter your work email and password.')
      return
    }
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
      setError('Enter a valid work email address.')
      return
    }
    setError('')
    setLoading(true)
    try {
      await login(email, password)
      const returnPath = routeState?.from?.pathname
      navigate(
        returnPath?.startsWith('/') ? returnPath : '/',
        { replace: true },
      )
    } catch (reason) {
      setError(
        reason instanceof ApiError || reason instanceof AuthStorageError
          ? reason.message
          : 'Sign in failed. Please try again.',
      )
    } finally {
      setLoading(false)
    }
  }

  return (
    <AuthLayout eyebrow="Welcome back" title="Sign in to DRISHTI">
      <form onSubmit={handleSubmit} className="mt-6 space-y-5" noValidate>
        {(error || sessionError) && <p role="alert" className="rounded-md border border-red-200 bg-red-50 px-3 py-2.5 text-sm text-red-700">{error || sessionError}</p>}
        {registeredEmail && <p role="status" className="rounded-md border border-emerald-200 bg-emerald-50 px-3 py-2.5 text-sm text-emerald-700">Account created for {registeredEmail}. Sign in to continue.</p>}
        <p className="rounded-md border border-blue-200 bg-blue-50 px-3 py-2.5 text-xs leading-5 text-blue-800">
          Sign in with your DRISHTI account to access the operations workspace.
        </p>

        <label className="block text-sm font-medium text-slate-700">
          Work email
          <input
            name="email"
            type="email"
            autoComplete="email"
            placeholder="name@organization.com"
            className="mt-1.5 w-full rounded-md border border-slate-300 px-3 py-2.5 text-sm font-normal text-slate-950 outline-none focus:border-blue-600"
          />
        </label>

        <PasswordField name="password" label="Password" placeholder="Enter your password" autoComplete="current-password" />

        <div className="flex justify-end">
          <Link to="/forgot-password" className="text-sm font-medium text-blue-700 hover:text-blue-800">
            Forgot password?
          </Link>
        </div>

        <button
          type="submit"
          disabled={loading}
          className="w-full rounded-md bg-slate-950 px-4 py-2.5 text-sm font-medium text-white hover:bg-slate-800 disabled:cursor-wait disabled:opacity-70"
        >
          {loading ? 'Signing in...' : 'Sign in'}
        </button>

        <p className="text-center text-sm text-slate-600">
          New to DRISHTI?{' '}
          <Link to="/signup" className="font-medium text-blue-700 hover:text-blue-800">Create an account</Link>
        </p>
      </form>
    </AuthLayout>
  )
}
