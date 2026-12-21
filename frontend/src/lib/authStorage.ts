const TOKEN_KEY = 'drishti-auth-token-v1'
const LEGACY_DEMO_KEYS = [
  'drishti-demo-users-v1',
  'drishti-demo-session-v1',
] as const

export class AuthStorageError extends Error {
  constructor(message: string) {
    super(message)
    this.name = 'AuthStorageError'
  }
}

export function readAuthToken(): string | null {
  try {
    return window.sessionStorage.getItem(TOKEN_KEY)
  } catch {
    throw new AuthStorageError('The saved session could not be read.')
  }
}

export function saveAuthToken(token: string): void {
  clearAuthToken()
  try {
    window.sessionStorage.setItem(TOKEN_KEY, token)
  } catch {
    throw new AuthStorageError('The session could not be saved in this browser.')
  }
}

export function clearAuthToken(): void {
  let failed = false
  try {
    window.sessionStorage.removeItem(TOKEN_KEY)
  } catch {
    failed = true
  }
  try {
    window.localStorage.removeItem(TOKEN_KEY)
  } catch {
    failed = true
  }
  if (failed) {
    throw new AuthStorageError('The saved session could not be cleared.')
  }
}

export function clearLegacyDemoCredentials(): void {
  try {
    for (const storage of [window.localStorage, window.sessionStorage]) {
      for (const key of LEGACY_DEMO_KEYS) {
        storage.removeItem(key)
      }
    }
    window.localStorage.removeItem(TOKEN_KEY)
  } catch {
    throw new AuthStorageError(
      'Legacy demo credentials could not be removed from this browser.',
    )
  }
}
