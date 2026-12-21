const DEFAULT_API_BASE_URL = 'http://localhost:8000/api/v1'

const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL?.trim() || DEFAULT_API_BASE_URL
).replace(/\/+$/, '')

export class ApiError extends Error {
  readonly status: number | null

  constructor(
    message: string,
    status: number | null,
  ) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

export type ApiRequestOptions = Omit<RequestInit, 'headers'> & {
  headers?: HeadersInit
  token?: string
  unauthorizedMessage?: string
}

function messageForResponse(
  status: number,
  detail: unknown,
  unauthorizedMessage?: string,
): string {
  if (status === 401) {
    return unauthorizedMessage ?? 'Your session is invalid or has expired. Please sign in again.'
  }
  if (status === 403) return 'You do not have permission to perform this action.'
  if (status === 409) return 'An account with this email already exists.'
  if (status >= 500) return 'The service is temporarily unavailable.'
  if (typeof detail === 'string') return detail
  return `The request failed (${status}).`
}

function responseDetail(payload: unknown): unknown {
  if (
    typeof payload === 'object' &&
    payload !== null &&
    'detail' in payload
  ) {
    return payload.detail
  }
  return undefined
}

async function fetchApiResponse(
  path: string,
  options: ApiRequestOptions = {},
): Promise<Response> {
  const {
    token,
    headers: providedHeaders,
    unauthorizedMessage,
    ...requestOptions
  } = options
  const headers = new Headers(providedHeaders)

  if (
    requestOptions.body &&
    !headers.has('Content-Type') &&
    !(
      typeof FormData !== 'undefined' &&
      requestOptions.body instanceof FormData
    )
  ) {
    headers.set('Content-Type', 'application/json')
  }
  if (token) headers.set('Authorization', `Bearer ${token}`)

  let response: Response
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...requestOptions,
      headers,
    })
  } catch {
    throw new ApiError(
      'Unable to connect to DRISHTI. Check your connection and try again.',
      null,
    )
  }

  if (!response.ok) {
    let payload: unknown
    try {
      payload = await response.json()
    } catch {
      throw new ApiError(
        'The server returned an invalid response.',
        response.status,
      )
    }
    throw new ApiError(
      messageForResponse(
        response.status,
        responseDetail(payload),
        unauthorizedMessage,
      ),
      response.status,
    )
  }

  return response
}

export async function apiRequest<T>(
  path: string,
  options: ApiRequestOptions = {},
): Promise<T> {
  const response = await fetchApiResponse(path, options)
  try {
    return await response.json() as T
  } catch {
    throw new ApiError(
      'The server returned an invalid response.',
      response.status,
    )
  }
}

export async function apiRequestBlob(
  path: string,
  options: ApiRequestOptions = {},
): Promise<Blob> {
  const response = await fetchApiResponse(path, options)
  try {
    return await response.blob()
  } catch {
    throw new ApiError(
      'The server returned an invalid response.',
      response.status,
    )
  }
}
