import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from 'react'
import {
  ApiError,
  apiRequest,
  apiRequestBlob,
  type ApiRequestOptions,
} from '../lib/apiClient'
import {
  decodeAccessToken,
  getUserProfile,
  signIn,
  signUp,
  type UserProfile,
} from '../lib/authApi'
import {
  AuthStorageError,
  clearAuthToken,
  clearLegacyDemoCredentials,
  readAuthToken,
  saveAuthToken,
} from '../lib/authStorage'
import {
  AuthContext,
  EMPTY_SESSION,
  type AuthState,
} from '../lib/authContext'

function errorMessage(error: unknown): string {
  if (error instanceof ApiError || error instanceof AuthStorageError) {
    return error.message
  }
  return 'The session could not be verified. Try again.'
}

type StoredSession = {
  token: string
  user: UserProfile
}

type StoredSessionResult = {
  session: StoredSession | null
  notice: string | null
}

async function loadStoredSession(): Promise<StoredSessionResult> {
  clearLegacyDemoCredentials()
  const token = readAuthToken()
  if (!token) return { session: null, notice: null }

  const claims = decodeAccessToken(token)
  if (!claims) {
    clearAuthToken()
    return {
      session: null,
      notice: 'Your saved session is invalid or expired. Please sign in again.',
    }
  }

  try {
    const user = await getUserProfile(claims.subject, token)
    return {
      session: { token, user },
      notice: null,
    }
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) {
      clearAuthToken()
      return {
        session: null,
        notice: 'Your session is invalid or expired. Please sign in again.',
      }
    }
    throw error
  }
}

function restoredState({ session, notice }: StoredSessionResult): AuthState {
  if (!session) return { ...EMPTY_SESSION, error: notice }
  return {
    status: 'authenticated',
    token: session.token,
    user: session.user,
    error: null,
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<AuthState>({
    status: 'loading',
    token: null,
    user: null,
    error: null,
  })
  const operationId = useRef(0)

  useEffect(() => {
    const currentOperation = ++operationId.current
    let active = true
    void loadStoredSession()
      .then((result) => {
        if (!active || currentOperation !== operationId.current) return
        setState(restoredState(result))
      })
      .catch((error: unknown) => {
        if (!active || currentOperation !== operationId.current) return
        setState({
          ...EMPTY_SESSION,
          status: 'error',
          error: errorMessage(error),
        })
      })
    return () => {
      active = false
    }
  }, [])

  const login = useCallback(
    async (email: string, password: string) => {
      const currentOperation = ++operationId.current
      const result = await signIn(email, password)
      const claims = decodeAccessToken(result.access_token)
      if (!claims) {
        throw new ApiError('The server returned an invalid access token.', 502)
      }

      const user = await getUserProfile(claims.subject, result.access_token)
      if (currentOperation !== operationId.current) {
        throw new ApiError('Sign-in was interrupted. Try again.', null)
      }

      saveAuthToken(result.access_token)
      setState({
        status: 'authenticated',
        token: result.access_token,
        user,
        error: null,
      })
    },
    [],
  )

  const signup = useCallback((input: Parameters<typeof signUp>[0]) => signUp(input), [])

  const logout = useCallback((reason?: string) => {
    operationId.current += 1
    try {
      clearAuthToken()
      setState({ ...EMPTY_SESSION, error: reason ?? null })
    } catch (error) {
      setState({
        ...EMPTY_SESSION,
        error: errorMessage(error),
      })
    }
  }, [])

  const retrySession = useCallback(() => {
    const currentOperation = ++operationId.current
    setState({
      status: 'loading',
      token: null,
      user: null,
      error: null,
    })
    void loadStoredSession()
      .then((result) => {
        if (currentOperation !== operationId.current) return
        setState(restoredState(result))
      })
      .catch((error: unknown) => {
        if (currentOperation !== operationId.current) return
        setState({
          ...EMPTY_SESSION,
          status: 'error',
          error: errorMessage(error),
        })
      })
  }, [])

  useEffect(() => {
    if (state.status !== 'authenticated' || !state.token) return

    const claims = decodeAccessToken(state.token)
    if (!claims) {
      const invalidTokenTimeout = window.setTimeout(
        () => logout('Your session is invalid or expired. Please sign in again.'),
        0,
      )
      return () => window.clearTimeout(invalidTokenTimeout)
    }

    let timeoutId: number | undefined
    const scheduleExpiry = () => {
      const remainingMs = claims.expiresAtMs - Date.now()
      timeoutId = window.setTimeout(
        () => {
          if (Date.now() >= claims.expiresAtMs) {
            logout('Your session has expired. Please sign in again.')
            return
          }
          scheduleExpiry()
        },
        Math.min(Math.max(remainingMs, 0), 2_147_483_647),
      )
    }
    scheduleExpiry()

    return () => {
      if (timeoutId !== undefined) window.clearTimeout(timeoutId)
    }
  }, [logout, state.status, state.token])

  const request = useCallback(
    async <T,>(
      path: string,
      options: Omit<ApiRequestOptions, 'token'> = {},
    ): Promise<T> => {
      if (!state.token) {
        throw new ApiError('Authentication is required.', 401)
      }
      try {
        return await apiRequest<T>(path, {
          ...options,
          token: state.token,
        })
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) {
          logout(error.message)
        }
        throw error
      }
    },
    [logout, state.token],
  )

  const requestBlob = useCallback(
    async (
      path: string,
      options: Omit<ApiRequestOptions, 'token'> = {},
    ): Promise<Blob> => {
      if (!state.token) {
        throw new ApiError('Authentication is required.', 401)
      }
      try {
        return await apiRequestBlob(path, {
          ...options,
          token: state.token,
        })
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) {
          logout(error.message)
        }
        throw error
      }
    },
    [logout, state.token],
  )

  const value = useMemo(
    () => ({
      ...state,
      login,
      signup,
      logout,
      retrySession,
      request,
      requestBlob,
    }),
    [state, login, signup, logout, retrySession, request, requestBlob],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
