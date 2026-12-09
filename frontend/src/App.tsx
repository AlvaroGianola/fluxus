import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { AuthProvider } from './auth/AuthContext.tsx'
import RutaProtegida from './auth/RutaProtegida.tsx'
import { ConfirmarProvider } from './components/Confirmar.tsx'
import AppLayout from './layout/AppLayout.tsx'
import { MonedaProvider } from './layout/MonedaContext.tsx'
import ActivarPage from './pages/ActivarPage.tsx'
import AdminPage from './pages/AdminPage.tsx'
import AlertasPage from './pages/AlertasPage.tsx'
import ConfiguracionPage from './pages/ConfiguracionPage.tsx'
import DashboardPage from './pages/DashboardPage.tsx'
import HealthPage from './pages/HealthPage.tsx'
import LegalPage from './pages/LegalPage.tsx'
import LoginPage from './pages/LoginPage.tsx'
import MovimientosPage from './pages/MovimientosPage.tsx'
import { RecuperarPage, RestablecerPage } from './pages/RecuperarPage.tsx'
import RegistroPage from './pages/RegistroPage.tsx'
import SimuladorPage from './pages/SimuladorPage.tsx'

export function AppRoutes() {
  return (
    <Routes>
      <Route
        element={
          <RutaProtegida>
            <MonedaProvider>
              <ConfirmarProvider>
                <AppLayout />
              </ConfirmarProvider>
            </MonedaProvider>
          </RutaProtegida>
        }
      >
        <Route index element={<DashboardPage />} />
        <Route path="movimientos" element={<MovimientosPage />} />
        <Route path="configuracion" element={<ConfiguracionPage />} />
        <Route path="alertas" element={<AlertasPage />} />
        <Route path="simulador" element={<SimuladorPage />} />
        <Route path="admin" element={<AdminPage />} />
      </Route>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/registro" element={<RegistroPage />} />
      <Route path="/activar" element={<ActivarPage />} />
      <Route path="/recuperar" element={<RecuperarPage />} />
      <Route path="/restablecer" element={<RestablecerPage />} />
      <Route path="/estado" element={<HealthPage />} />
      <Route path="/terminos" element={<LegalPage documento="terminos" />} />
      <Route path="/privacidad" element={<LegalPage documento="privacidad" />} />
      {/* Rutas de la versión anterior de la UI */}
      <Route path="/historico" element={<Navigate to="/movimientos" replace />} />
      <Route path="/movimientos/nuevo" element={<Navigate to="/movimientos?nuevo=1" replace />} />
      <Route path="/balances" element={<Navigate to="/" replace />} />
      <Route path="/cuentas" element={<Navigate to="/configuracion?tab=cuentas" replace />} />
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
        <AppRoutes />
      </AuthProvider>
    </BrowserRouter>
  )
}
