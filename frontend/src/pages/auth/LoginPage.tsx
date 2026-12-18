import { useState, type FormEvent } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { PasswordField } from '../../components/PasswordField'
import { AuthLayout } from '../../layout/AuthLayout'
import { authenticateDemoUser, DemoAuthError, saveDemoSession } from '../../lib/demoAuth'

export function LoginPage() {
  const navigate = useNavigate()
  const location = useLocation()
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const [registeredEmail] = useState(
    (location.state as { registeredEmail?: string } | null)?.registeredEmail ?? '',
  )

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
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
      const session = authenticateDemoUser(email, password)
      saveDemoSession(session, form.get('remember') === 'on')
      setLoading(false)
      navigate('/', { replace: true })
    } catch (reason) {
      setError(
        reason instanceof DemoAuthError
          ? reason.message
          : 'Demo sign in failed. Please try again.',
      )
      setLoading(false)
    }
  }

  return (
    <AuthLayout eyebrow="Welcome back" title="Sign in to DRISHTI">
      <form onSubmit={handleSubmit} className="mt-6 space-y-5" noValidate>
        {error && <p role="alert" className="rounded-md border border-red-200 bg-red-50 px-3 py-2.5 text-sm text-red-700">{error}</p>}
        {registeredEmail && <p role="status" className="rounded-md border border-emerald-200 bg-emerald-50 px-3 py-2.5 text-sm text-emerald-700">Demo account created for {registeredEmail}. Sign in to continue.</p>}
        <p className="rounded-md border border-blue-200 bg-blue-50 px-3 py-2.5 text-xs leading-5 text-blue-800">
          Demo-only authentication. Credentials are stored in this browser and are not secure; no backend authentication is implemented.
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

        <div className="flex items-center justify-between gap-4">
          <label className="flex items-center gap-2 text-sm text-slate-600">
            <input name="remember" type="checkbox" className="size-4 accent-blue-700" />
            Remember me
          </label>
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
