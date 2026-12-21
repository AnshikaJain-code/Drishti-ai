import { Link } from 'react-router-dom'
import { AuthLayout } from '../../layout/AuthLayout'

export function ForgotPasswordPage() {
  return (
    <AuthLayout eyebrow="Password recovery" title="Reset your password">
      <p className="mt-2 text-sm leading-6 text-slate-500">
        Password recovery is not available through the authentication API yet. Contact your workspace administrator for help.
      </p>
      <p role="status" className="mt-6 rounded-md border border-blue-200 bg-blue-50 px-3 py-2.5 text-sm text-blue-800">
        No password is collected or stored on this page.
      </p>
      <p className="mt-6 text-center text-sm">
        <Link to="/login" className="font-medium text-blue-700 hover:text-blue-800">Return to sign in</Link>
      </p>
    </AuthLayout>
  )
}
