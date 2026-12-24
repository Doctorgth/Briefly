import { API_BASE_URL } from '@/config/env'
import type { ApiErrorDetail, ApiErrorEnvelope } from '@/types/meeting'

export class ApiRequestError extends Error {
  readonly status: number
  readonly code: string
  readonly detail: ApiErrorDetail | null

  constructor(status: number, code: string, message: string, detail: ApiErrorDetail | null = null) {
    super(message)
    this.name = 'ApiRequestError'
    this.status = status
    this.code = code
    this.detail = detail
  }
}

function isErrorEnvelope(payload: unknown): payload is ApiErrorEnvelope {
  return (
    typeof payload === 'object' &&
    payload !== null &&
    'error' in payload &&
    typeof (payload as ApiErrorEnvelope).error?.message === 'string'
  )
}

export async function requestJson<T>(path: string, init: RequestInit = {}): Promise<T> {
  const url = `${API_BASE_URL}${path}`
  let response: Response

  try {
    response = await fetch(url, {
      credentials: 'include',
      ...init,
      headers: {
        'Content-Type': 'application/json',
        ...(init.headers || {}),
      },
    })
  } catch {
    throw new ApiRequestError(
      0,
      'NETWORK_ERROR',
      'Не удалось подключиться к серверу. Проверьте соединение и попробуйте снова.',
    )
  }

  let data: unknown = null
  const rawText = await response.text()
  if (rawText) {
    try {
      data = JSON.parse(rawText)
    } catch {
      data = null
    }
  }

  if (!response.ok) {
    if (isErrorEnvelope(data)) {
      throw new ApiRequestError(response.status, data.error.code, data.error.message, data.error)
    }
    throw new ApiRequestError(
      response.status,
      'HTTP_ERROR',
      'Произошла ошибка при обработке запроса. Попробуйте повторить попытку.',
    )
  }

  return data as T
}
