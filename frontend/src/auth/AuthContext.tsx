import { createContext, useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import { auth, refreshSession, setAccessToken, type Sesion, type Usuario } from '../api/client.ts'

interface AuthState {
  usuario: Usuario | null
  /** true mientras se intenta recuperar la sesión al cargar la app */
  cargando: boolean
  iniciarSesion: (sesion: Sesion) => void
  cerrarSesion: () => Promise<void>
  /** la sesión ya no existe en el servidor (p. ej. CU-15): se limpia sin llamar a la API
   * y el mensaje se muestra en el login, venga por la ruta que venga */
  terminarSesion: (aviso?: string) => void
  /** mensaje para el login después de terminarSesion (se consume al mostrarlo) */
  aviso: string | null
  consumirAviso: () => void
  /** refleja cambios del perfil (CU-18) sin pedir de nuevo la sesión */
  actualizarUsuario: (u: Usuario) => void
}

// eslint-disable-next-line react-refresh/only-export-components
export const AuthContext = createContext<AuthState | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [usuario, setUsuario] = useState<Usuario | null>(null)
  const [cargando, setCargando] = useState(true)
  const [aviso, setAviso] = useState<string | null>(null)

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

  const terminarSesion = useCallback((mensaje?: string) => {
    setAccessToken(null)
    setAviso(mensaje ?? null)
    setUsuario(null)
  }, [])
  const consumirAviso = useCallback(() => setAviso(null), [])

  const value = useMemo(
    () => ({
      usuario,
      cargando,
      iniciarSesion,
      cerrarSesion,
      actualizarUsuario: setUsuario,
      terminarSesion,
      aviso,
      consumirAviso,
    }),
    [usuario, cargando, iniciarSesion, cerrarSesion, terminarSesion, aviso, consumirAviso],
  )
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
