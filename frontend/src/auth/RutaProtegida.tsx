import type { ReactNode } from 'react'
import { Navigate, useLocation } from 'react-router-dom'
import { useAuth } from './useAuth.ts'

export default function RutaProtegida({ children }: { children: ReactNode }) {
  const { usuario, cargando } = useAuth()
  const location = useLocation()
  if (cargando)
    return (
      <div className="acceso" style={{ gridTemplateColumns: '1fr', justifyItems: 'center' }}>
        <span className="logo-f" aria-label="Cargando">F</span>
      </div>
    )
  if (!usuario) return <Navigate to="/login" replace state={{ desde: location.pathname }} />
  return <>{children}</>
}
