export class ApiError extends Error {
  constructor(public readonly status: number, message: string) { super(message) }
}

const apiBaseUrl = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/$/, '')
const defaultTimeoutMs = 12_000
let accessToken: string | null = null
let unauthorizedHandler: (() => void) | null = null

export type ApiRequestOptions = RequestInit & { timeoutMs?: number }

export function setAccessToken(token: string | null) {
  accessToken = token
}

/** Called once when an authenticated request is rejected because the session expired. */
export function setUnauthorizedHandler(handler: (() => void) | null) {
  unauthorizedHandler = handler
}

export async function apiRequest<T>(path: string, options: ApiRequestOptions = {}): Promise<T> {
  if (!apiBaseUrl) throw new ApiError(0, 'Chưa cấu hình VITE_API_BASE_URL để kết nối backend.')
  const { timeoutMs = defaultTimeoutMs, ...init } = options
  const controller = new AbortController()
  const timeout = window.setTimeout(() => controller.abort(), timeoutMs)
  const sentToken = accessToken
  try {
    const response = await fetch(`${apiBaseUrl}${path}`, {
      ...init,
      headers: { Accept: 'application/json', ...(sentToken ? { Authorization: `Bearer ${sentToken}` } : {}), ...init.headers },
      signal: controller.signal,
    })
    if (response.status === 204) return undefined as T
    const body = await response.json().catch(() => null)
    if (!response.ok) {
      // A rejected token (expired, or the server restarted with a new secret)
      // ends the browser session instead of leaving every page in an error state.
      if (response.status === 401 && sentToken && sentToken === accessToken) unauthorizedHandler?.()
      throw new ApiError(response.status, typeof body?.detail === 'string' ? body.detail : `Yêu cầu thất bại (HTTP ${response.status}).`)
    }
    return body as T
  } catch (error) {
    if (error instanceof ApiError) throw error
    if (error instanceof DOMException && error.name === 'AbortError') throw new ApiError(0, 'Kết nối backend quá thời gian chờ.')
    throw new ApiError(0, 'Không thể kết nối backend. Hãy kiểm tra server và VITE_API_BASE_URL.')
  } finally {
    window.clearTimeout(timeout)
  }
}

export function jsonRequest<T>(path: string, method: 'POST' | 'PUT' | 'DELETE', body?: unknown) {
  return apiRequest<T>(path, { method, headers: body === undefined ? undefined : { 'Content-Type': 'application/json' }, body: body === undefined ? undefined : JSON.stringify(body) })
}
