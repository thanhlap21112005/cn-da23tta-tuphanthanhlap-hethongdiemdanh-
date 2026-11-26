import { createContext, ReactNode, useContext, useMemo, useState } from 'react'
import { ApiError, setAccessToken } from '../services/api'
import { authApi, AuthUser } from '../services/auth'

type LoginResult = { success: boolean; message?: string }
type AuthContextValue = { user: AuthUser | null; isAuthenticated: boolean; login: (username: string, password: string, remember: boolean) => Promise<LoginResult>; logout: () => void }
const AuthContext = createContext<AuthContextValue | undefined>(undefined)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null)
  async function login(username: string, password: string, _remember: boolean): Promise<LoginResult> {
    try {
      const response = await authApi.login(username, password)
      // Token and password never enter browser storage.
      setAccessToken(response.access_token)
      setUser({ ...response.user, displayName: response.user.username })
      return { success: true }
    } catch (error) {
      setAccessToken(null); setUser(null)
      return { success: false, message: error instanceof ApiError ? error.message : 'Không thể đăng nhập.' }
    }
  }
  function logout() { setAccessToken(null); setUser(null) }
  const value = useMemo(() => ({ user, isAuthenticated: user !== null, login, logout }), [user])
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) throw new Error('useAuth phải được sử dụng bên trong AuthProvider.')
  return context
}
