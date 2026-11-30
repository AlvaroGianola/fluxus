import type { ReactNode } from 'react'
import { render } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { vi } from 'vitest'
import { AuthProvider } from '../auth/AuthContext.tsx'
import { AppRoutes, ROUTER_FUTURE } from '../App.tsx'

export type Ruta = { status: number; body?: unknown }
type Manejador = (body: unknown) => Ruta

/**
 * Simula la API: cada clave es "MÉTODO /ruta" y devuelve status + body.
 * Las rutas no declaradas responden 401 (p. ej. /auth/refresh sin sesión).
 */
export function mockApi(rutas: Record<string, Ruta | Manejador>) {
  const fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
    const clave = `${init?.method ?? 'GET'} ${url.replace(/^\/api/, '')}`
    const def = rutas[clave]
    const body = init?.body ? JSON.parse(String(init.body)) : undefined
    const r: Ruta = typeof def === 'function' ? def(body) : (def ?? { status: 401, body: {} })
    return new Response(r.status === 204 ? null : JSON.stringify(r.body ?? {}), {
      status: r.status,
    })
  })
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

export function renderApp(ruta: string, extra?: ReactNode) {
  return render(
    <MemoryRouter initialEntries={[ruta]} future={ROUTER_FUTURE}>
      <AuthProvider>
        <AppRoutes />
        {extra}
      </AuthProvider>
    </MemoryRouter>,
  )
}

export const SESION = {
  mensaje: 'Sesión iniciada exitosamente. Bienvenido.',
  access_token: 'token-de-prueba',
  token_type: 'bearer',
  expira_en: 900,
  usuario: { id: 'u1', nombre: 'Ana', email: 'ana@example.com', rol: 'USUARIO', ultimo_login: null },
}
