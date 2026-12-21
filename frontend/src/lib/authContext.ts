import { createContext } from 'react'
import type { ApiRequestOptions } from './apiClient'
import type { SignupInput, UserProfile } from './authApi'

export type AuthStatus = 'loading' | 'anonymous' | 'authenticated' | 'error'

export type AuthState = {
  status: AuthStatus
  token: string | null
  user: UserProfile | null
  error: string | null
}

export type AuthContextValue = AuthState & {
  login: (email: string, password: string) => Promise<void>
  signup: (input: SignupInput) => Promise<UserProfile>
  logout: (reason?: string) => void
  retrySession: () => void
  request: <T>(
    path: string,
    options?: Omit<ApiRequestOptions, 'token'>,
  ) => Promise<T>
  requestBlob: (
    path: string,
    options?: Omit<ApiRequestOptions, 'token'>,
  ) => Promise<Blob>
}

export const EMPTY_SESSION: AuthState = {
  status: 'anonymous',
  token: null,
  user: null,
  error: null,
}

export const AuthContext = createContext<AuthContextValue | null>(null)
