import { BrowserRouter, Link, Navigate, Route, Routes } from 'react-router-dom'
import { AuthProvider } from './auth/AuthContext.tsx'
import RutaProtegida from './auth/RutaProtegida.tsx'
import ActivarPage from './pages/ActivarPage.tsx'
import HealthPage from './pages/HealthPage.tsx'
import InicioPage from './pages/InicioPage.tsx'
import LoginPage from './pages/LoginPage.tsx'
import RegistroPage from './pages/RegistroPage.tsx'

export function AppRoutes() {
  return (
    <Routes>
      <Route
        path="/"
        element={
          <RutaProtegida>
            <InicioPage />
          </RutaProtegida>
        }
      />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/registro" element={<RegistroPage />} />
      <Route path="/activar" element={<ActivarPage />} />
      <Route path="/estado" element={<HealthPage />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}

// Comportamiento de React Router v7 activado desde ya (evita avisos y sorpresas al migrar).
export const ROUTER_FUTURE = { v7_startTransition: true, v7_relativeSplatPath: true } as const

export default function App() {
  return (
    <BrowserRouter future={ROUTER_FUTURE}>
      <AuthProvider>
        <header className="barra">
          <Link to="/" className="marca">
            Fluxus
          </Link>
          <Link to="/estado">Estado</Link>
        </header>
        <AppRoutes />
      </AuthProvider>
    </BrowserRouter>
  )
}
