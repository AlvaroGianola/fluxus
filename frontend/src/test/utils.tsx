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
    const body = typeof init?.body === 'string' ? JSON.parse(init.body) : init?.body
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

export const MOV = {
  id: 'm1',
  tipo: 'GASTO',
  monto: '300.00',
  moneda: 'ARS',
  fecha: '2026-11-10T12:00:00-03:00',
  descripcion: 'Supermercado',
  cuenta_id: 'c1',
  cuenta_alias: 'Caja',
  categoria_id: 'k1',
  categoria_nombre: 'Alimentación',
  categoria_origen: 'MODELO',
  categoria_confianza: '0.87',
  origen: 'MANUAL',
  estado: 'CATEGORIZADA',
}

export const RESUMEN = {
  moneda: 'ARS',
  monedas: ['ARS', 'USD'],
  saldo_actual: '1901408.00',
  ingresos_mes: '950000.00',
  gastos_mes: '420000.00',
  neto_mes: '530000.00',
  gastos_por_categoria: [
    { categoria_id: 'k1', nombre: 'Alimentación', color: '#16a34a', total: '300000.00', porcentaje: '71.4' },
    { categoria_id: 'k7', nombre: 'Otros', color: '#64748b', total: '120000.00', porcentaje: '28.6' },
  ],
  evolucion: Array.from({ length: 30 }, (_, i) => ({
    fecha: `2026-11-${String(i + 1).padStart(2, '0')}`,
    saldo: String(1000000 + i * 10000),
  })),
  recientes: [MOV],
}

export const METRICAS = {
  modelo: { estado: 'ok', version: 'tfidf-logreg-abc', entrenado: '2026-12-01', umbral: 0.55, precision_no_vistos: 0.988, precision_vistos: 0.98 },
  uso: {
    gastos: 10,
    por_origen: { MANUAL: 3, REGLA: 1, HISTORIAL: 1, MODELO: 4, OTROS: 1 },
    automaticos: 6,
    sugerencias_evaluadas: 6,
    sugerencias_corregidas: 1,
    precision_observada: 0.8333,
  },
}

/** Rutas comunes de una sesión iniciada (refresh OK + cuentas + categorías + resumen). */
export const CON_SESION = {
  'GET /categorizacion/metricas': { status: 200, body: METRICAS },
  'GET /reglas': { status: 200, body: [] as unknown },
  'POST /categorizacion/sugerir': {
    status: 200,
    body: { categoria_id: 'k1', categoria_nombre: 'Alimentación', metodo: 'MODELO', confianza: '0.91' },
  },
  'POST /auth/refresh': { status: 200, body: null as unknown },
  'GET /cuentas': { status: 200, body: CUENTAS },
  'GET /categorias': { status: 200, body: CATEGORIAS },
  'GET /resumen': { status: 200, body: RESUMEN },
  'GET /movimientos': {
    status: 200,
    body: {
      items: [MOV],
      total: 1,
      limite: 20,
      desplazamiento: 0,
      totales: [{ moneda: 'ARS', ingresos: '0.00', gastos: '300.00', neto: '-300.00' }],
      mensaje: null,
    },
  },
}

export const SESION = {
  mensaje: 'Sesión iniciada exitosamente. Bienvenido.',
  access_token: 'token-de-prueba',
  token_type: 'bearer',
  expira_en: 900,
  usuario: { id: 'u1', nombre: 'Ana', email: 'ana@example.com', rol: 'USUARIO', ultimo_login: null },
}
CON_SESION['POST /auth/refresh'].body = SESION
