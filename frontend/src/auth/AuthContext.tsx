import { createContext, useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import { auth, refreshSession, setAccessToken, type Sesion, type Usuario } from '../api/client.ts'

interface AuthState {
  usuario: Usuario | null
  /** true mientras se intenta recuperar la sesión al cargar la app */
  cargando: boolean
  iniciarSesion: (sesion: Sesion) => void
  cerrarSesion: () => Promise<void>
  /** refleja cambios del perfil (CU-18) sin pedir de nuevo la sesión */
  actualizarUsuario: (u: Usuario) => void
}

// eslint-disable-next-line react-refresh/only-export-components
export const AuthContext = createContext<AuthState | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [usuario, setUsuario] = useState<Usuario | null>(null)
  const [cargando, setCargando] = useState(true)

  // Al cargar la app, la cookie de refresh (si existe) recupera la sesión.
  useEffect(() => {
    let activo = true
    refreshSession().then((s) => {
      if (!activo) return
      setUsuario(s?.usuario ?? null)
      setCargando(false)
    })
    return () => {
      activo = false
    }
  }, [])

  const iniciarSesion = useCallback((sesion: Sesion) => {
    setAccessToken(sesion.access_token)
    setUsuario(sesion.usuario)
  }, [])

  const cerrarSesion = useCallback(async () => {
    try {
      await auth.logout()
    } finally {
      setAccessToken(null)
      setUsuario(null)
    }
  }, [])

  const value = useMemo(
    () => ({ usuario, cargando, iniciarSesion, cerrarSesion, actualizarUsuario: setUsuario }),
    [usuario, cargando, iniciarSesion, cerrarSesion],
  )
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
