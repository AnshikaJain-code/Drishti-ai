import { ApiError, apiRequest } from './apiClient'
import type { UserRole } from '../types/domain'

type BackendRole = 'admin' | 'worker' | 'expert'

const ROLE_LABELS: Record<BackendRole, UserRole> = {
  admin: 'Administrator',
  worker: 'Field Worker',
  expert: 'Reviewer',
}

export type UserProfile = {
  id: string
  name: string
  email: string
  role: UserRole
  is_active: boolean
  created_at: string
  updated_at: string
}

export type SignupInput = {
  name: string
  email: string
  password: string
}

type LoginResponse = {
  access_token: string
  token_type: 'bearer'
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function parseUserProfile(value: unknown): UserProfile {
  if (
    !isRecord(value) ||
    typeof value.id !== 'string' ||
    typeof value.name !== 'string' ||
    typeof value.email !== 'string' ||
    typeof value.role !== 'string' ||
    typeof value.is_active !== 'boolean' ||
    typeof value.created_at !== 'string' ||
    typeof value.updated_at !== 'string'
  ) {
    throw new ApiError('The server returned an invalid user profile.', 502)
  }

  const role = Object.entries(ROLE_LABELS).find(
    ([backendRole]) => backendRole === value.role,
  )?.[1]
  if (!role) {
    throw new ApiError('The server returned an unsupported user role.', 502)
  }

  return {
    id: value.id,
    name: value.name,
    email: value.email,
    role,
    is_active: value.is_active,
    created_at: value.created_at,
    updated_at: value.updated_at,
  }
}

function parseLoginResponse(value: unknown): LoginResponse {
  if (
    !isRecord(value) ||
    typeof value.access_token !== 'string' ||
    value.token_type !== 'bearer'
  ) {
    throw new ApiError('The server returned an invalid sign-in response.', 502)
  }
  return {
    access_token: value.access_token,
    token_type: 'bearer',
  }
}

export async function signUp(input: SignupInput): Promise<UserProfile> {
  const response = await apiRequest<unknown>('/users/', {
    method: 'POST',
    body: JSON.stringify(input),
  })
  return parseUserProfile(response)
}

export async function signIn(
  email: string,
  password: string,
): Promise<LoginResponse> {
  const response = await apiRequest<unknown>('/auth/login', {
    method: 'POST',
    body: JSON.stringify({ email, password }),
    unauthorizedMessage: 'Invalid email or password.',
  })
  return parseLoginResponse(response)
}

export async function getUserProfile(
  userId: string,
  token: string,
): Promise<UserProfile> {
  const response = await apiRequest<unknown>(
    `/users/${encodeURIComponent(userId)}`,
    { token },
  )
  return parseUserProfile(response)
}

export type AccessTokenClaims = {
  subject: string
  expiresAtMs: number
}

export function decodeAccessToken(token: string): AccessTokenClaims | null {
  try {
    const segments = token.split('.')
    if (segments.length !== 3 || !segments[1]) return null

    const base64 = segments[1]
      .replace(/-/g, '+')
      .replace(/_/g, '/')
      .padEnd(Math.ceil(segments[1].length / 4) * 4, '=')
    const bytes = Uint8Array.from(atob(base64), (character) =>
      character.charCodeAt(0),
    )
    const payload: unknown = JSON.parse(new TextDecoder().decode(bytes))
    if (
      !isRecord(payload) ||
      typeof payload.sub !== 'string' ||
      !/^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(payload.sub) ||
      typeof payload.exp !== 'number' ||
      !Number.isFinite(payload.exp) ||
      payload.exp <= Date.now() / 1000 ||
      payload.token_type !== 'access'
    ) {
      return null
    }

    return {
      subject: payload.sub,
      expiresAtMs: payload.exp * 1000,
    }
  } catch {
    return null
  }
}
