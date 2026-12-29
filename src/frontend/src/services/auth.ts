import { apiRequest } from './api'

export type AuthUser = { id: string; username: string; displayName?: string; email?: string; role: string }
export type LoginResponse = { access_token: string; token_type: 'bearer'; expires_at: number; user: AuthUser }

export const authApi = {
  login: (username: string, password: string) => apiRequest<LoginResponse>('/api/auth/login', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ username, password }) }),
  me: () => apiRequest<AuthUser>('/api/auth/me'),
}
