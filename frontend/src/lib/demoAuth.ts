import type { UserRole } from '../types/domain'

export type DemoUser = {
  fullName: string
  email: string
  organization: string
  password: string
  role: UserRole
}

export type DemoSession = Pick<DemoUser, 'fullName' | 'email' | 'organization' | 'role'>

const USERS_KEY = 'drishti-demo-users-v1'
const SESSION_KEY = 'drishti-demo-session-v1'

export class DemoAuthError extends Error {
  constructor(message: string) {
    super(message)
    this.name = 'DemoAuthError'
  }
}

function readUsers(): DemoUser[] {
  try {
    const stored = window.localStorage.getItem(USERS_KEY)
    if (!stored) return []
    const users: unknown = JSON.parse(stored)
    if (!Array.isArray(users)) {
      throw new DemoAuthError('Stored demo accounts are invalid. Clear the demo data and try again.')
    }
    return users as DemoUser[]
  } catch (error) {
    if (error instanceof DemoAuthError) throw error
    throw new DemoAuthError('Demo accounts could not be read from browser storage.')
  }
}

export function registerDemoUser(input: Omit<DemoUser, 'role'>): void {
  const users = readUsers()
  const normalizedEmail = input.email.trim().toLowerCase()
  if (users.some((user) => user.email.toLowerCase() === normalizedEmail)) {
    throw new DemoAuthError('An account with this email is already registered.')
  }
  try {
    window.localStorage.setItem(
      USERS_KEY,
      JSON.stringify([...users, { ...input, email: normalizedEmail, role: 'Field Worker' }]),
    )
  } catch {
    throw new DemoAuthError('The demo account could not be saved in browser storage.')
  }
}

export function authenticateDemoUser(email: string, password: string): DemoSession {
  const normalizedEmail = email.trim().toLowerCase()
  const user = readUsers().find(
    (candidate) =>
      candidate.email.toLowerCase() === normalizedEmail &&
      candidate.password === password,
  )
  if (!user) throw new DemoAuthError('The email or password is incorrect.')

  return {
    fullName: user.fullName,
    email: user.email,
    organization: user.organization,
    role: user.role,
  }
}

export function saveDemoSession(session: DemoSession, remember: boolean): void {
  clearDemoSession()
  const storage = remember ? window.localStorage : window.sessionStorage
  try {
    storage.setItem(SESSION_KEY, JSON.stringify(session))
  } catch {
    throw new DemoAuthError('The demo session could not be saved in browser storage.')
  }
}

export function getDemoSession(): DemoSession | null {
  try {
    const stored =
      window.localStorage.getItem(SESSION_KEY) ??
      window.sessionStorage.getItem(SESSION_KEY)
    if (!stored) return null
    const session: unknown = JSON.parse(stored)
    if (
      typeof session !== 'object' ||
      session === null ||
      !('email' in session) ||
      !('role' in session)
    ) {
      clearDemoSession()
      return null
    }
    return session as DemoSession
  } catch {
    return null
  }
}

export function clearDemoSession(): void {
  window.localStorage.removeItem(SESSION_KEY)
  window.sessionStorage.removeItem(SESSION_KEY)
}

export function resetDemoPassword(email: string, password: string): void {
  const users = readUsers()
  const normalizedEmail = email.trim().toLowerCase()
  const userIndex = users.findIndex((user) => user.email.toLowerCase() === normalizedEmail)
  if (userIndex === -1) {
    throw new DemoAuthError('No demo account is registered with this email.')
  }
  users[userIndex] = { ...users[userIndex], password }
  try {
    window.localStorage.setItem(USERS_KEY, JSON.stringify(users))
  } catch {
    throw new DemoAuthError('The demo password could not be updated in browser storage.')
  }
}
