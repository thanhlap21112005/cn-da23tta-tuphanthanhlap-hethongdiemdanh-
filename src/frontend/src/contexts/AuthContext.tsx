import { createContext, ReactNode, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { ApiError, setAccessToken, setUnauthorizedHandler } from '../services/api'
import { authApi, AuthUser } from '../services/auth'

type LoginResult = { success: boolean; message?: string }
type AuthContextValue = { user: AuthUser | null; isAuthenticated: boolean; sessionExpired: boolean; login: (username: string, password: string) => Promise<LoginResult>; logout: () => void }
const AuthContext = createContext<AuthContextValue | undefined>(undefined)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null)
  const [sessionExpired, setSessionExpired] = useState(false)

  const login = useCallback(async (username: string, password: string): Promise<LoginResult> => {
    try {
      const response = await authApi.login(username.trim(), password)
      // Token and password never enter browser storage.
      setAccessToken(response.access_token)
      setUser({ ...response.user, displayName: response.user.username })
      setSessionExpired(false)
      return { success: true }
    } catch (error) {
      setAccessToken(null); setUser(null)
      return { success: false, message: error instanceof ApiError ? error.message : 'Không thể đăng nhập.' }
    }
  }, [])

  const logout = useCallback(() => { setAccessToken(null); setUser(null); setSessionExpired(false) }, [])

  useEffect(() => {
    setUnauthorizedHandler(() => { setAccessToken(null); setUser(null); setSessionExpired(true) })
    return () => setUnauthorizedHandler(null)
  }, [])

  const value = useMemo(() => ({ user, isAuthenticated: user !== null, sessionExpired, login, logout }), [user, sessionExpired, login, logout])
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) throw new Error('useAuth phải được sử dụng bên trong AuthProvider.')
  return context
}
