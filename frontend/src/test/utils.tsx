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
    // Primero la URL exacta (con query string) y si no, la ruta sin query.
    const def = rutas[clave] ?? rutas[clave.split('?')[0]]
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

export const CUENTAS = [
  {
    id: 'c1',
    alias: 'Caja',
    tipo: 'CAJA_AHORRO',
    moneda: 'ARS',
    es_principal: true,
    activa: true,
    saldos: [{ moneda: 'ARS', saldo: '1000.00' }],
  },
  {
    id: 'c2',
    alias: 'Visa',
    tipo: 'TARJETA_CREDITO',
    moneda: 'ARS',
    es_principal: false,
    activa: true,
    saldos: [
      { moneda: 'ARS', saldo: '-500.00' },
      { moneda: 'USD', saldo: '-12.99' },
    ],
  },
]

export const CATEGORIAS = [
  { id: 'k1', nombre: 'Alimentación', descripcion: null, color: null, es_sistema: true },
  { id: 'k7', nombre: 'Otros', descripcion: null, color: null, es_sistema: true },
]

/** Rutas comunes de una sesión iniciada (refresh OK + cuentas + categorías). */
export const CON_SESION = {
  'POST /auth/refresh': { status: 200, body: null as unknown },
  'GET /cuentas': { status: 200, body: CUENTAS },
  'GET /categorias': { status: 200, body: CATEGORIAS },
}

export const SESION = {
  mensaje: 'Sesión iniciada exitosamente. Bienvenido.',
  access_token: 'token-de-prueba',
  token_type: 'bearer',
  expira_en: 900,
  usuario: { id: 'u1', nombre: 'Ana', email: 'ana@example.com', rol: 'USUARIO', ultimo_login: null },
}
CON_SESION['POST /auth/refresh'].body = SESION
