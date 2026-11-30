import type { ReactNode } from 'react'
import { BrowserRouter, Link, NavLink, Navigate, Route, Routes } from 'react-router-dom'
import { AuthProvider } from './auth/AuthContext.tsx'
import RutaProtegida from './auth/RutaProtegida.tsx'
import { useAuth } from './auth/useAuth.ts'
import ActivarPage from './pages/ActivarPage.tsx'
import BalancesPage from './pages/BalancesPage.tsx'
import CuentasPage from './pages/CuentasPage.tsx'
import HealthPage from './pages/HealthPage.tsx'
import HistoricoPage from './pages/HistoricoPage.tsx'
import InicioPage from './pages/InicioPage.tsx'
import LoginPage from './pages/LoginPage.tsx'
import NuevoMovimientoPage from './pages/NuevoMovimientoPage.tsx'
import RegistroPage from './pages/RegistroPage.tsx'

const protegida = (pagina: ReactNode) => <RutaProtegida>{pagina}</RutaProtegida>

export function AppRoutes() {
  return (
    <Routes>
      <Route path="/" element={protegida(<InicioPage />)} />
      <Route path="/balances" element={protegida(<BalancesPage />)} />
      <Route path="/cuentas" element={protegida(<CuentasPage />)} />
      <Route path="/movimientos/nuevo" element={protegida(<NuevoMovimientoPage />)} />
      <Route path="/historico" element={protegida(<HistoricoPage />)} />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/registro" element={<RegistroPage />} />
      <Route path="/activar" element={<ActivarPage />} />
      <Route path="/estado" element={<HealthPage />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}

function Barra() {
  const { usuario } = useAuth()
  return (
    <header className="barra">
      <Link to="/" className="marca">
        Fluxus
      </Link>
      {usuario && (
        <nav>
          <NavLink to="/movimientos/nuevo">Registrar</NavLink>
          <NavLink to="/historico">Histórico</NavLink>
          <NavLink to="/balances">Balances</NavLink>
          <NavLink to="/cuentas">Cuentas</NavLink>
        </nav>
      )}
      <NavLink to="/estado" className="derecha">
        Estado
      </NavLink>
    </header>
  )
}

// Comportamiento de React Router v7 activado desde ya (evita avisos y sorpresas al migrar).
export const ROUTER_FUTURE = { v7_startTransition: true, v7_relativeSplatPath: true } as const

export default function App() {
  return (
    <BrowserRouter future={ROUTER_FUTURE}>
      <AuthProvider>
        <Barra />
        <AppRoutes />
      </AuthProvider>
    </BrowserRouter>
  )
}
