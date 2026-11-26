export class ApiError extends Error {
  constructor(public readonly status: number, message: string) { super(message) }
}

const apiBaseUrl = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/$/, '')
const timeoutMs = 12_000
let accessToken: string | null = null

export function setAccessToken(token: string | null) {
  accessToken = token
}

export async function apiRequest<T>(path: string, options: RequestInit = {}): Promise<T> {
  if (!apiBaseUrl) throw new ApiError(0, 'Chưa cấu hình VITE_API_BASE_URL để kết nối backend.')
  const controller = new AbortController()
  const timeout = window.setTimeout(() => controller.abort(), timeoutMs)
  try {
    const response = await fetch(`${apiBaseUrl}${path}`, {
      ...options,
      headers: { Accept: 'application/json', ...(accessToken ? { Authorization: `Bearer ${accessToken}` } : {}), ...options.headers },
      signal: controller.signal,
    })
    if (response.status === 204) return undefined as T
    const body = await response.json().catch(() => null)
    if (!response.ok) throw new ApiError(response.status, body?.detail || `Yêu cầu thất bại (HTTP ${response.status}).`)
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
