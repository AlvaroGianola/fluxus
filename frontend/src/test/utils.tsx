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

export const PROYECCION = {
  moneda: 'ARS',
  saldo_actual: '1901408.00',
  cierre_mes: { mes: '2026-12', saldo_inicial: '1800000.00', saldo_final: '2100000.00', inferior: '2000000.00', superior: '2200000.00' },
  meses: ['2026-12', '2027-01', '2027-02', '2027-03', '2027-04', '2027-05', '2027-06'].map((mes, i) => ({
    mes,
    saldo_inicial: String(1800000 + i * 300000),
    saldo_final: String(2100000 + i * 300000),
    inferior: String(2000000 + i * 250000),
    superior: String(2200000 + i * 350000),
  })),
  serie: Array.from({ length: 62 }, (_, i) => {
    const d = new Date(Date.UTC(2026, 11, 2 + i))
    const v = 1900000 + i * 6000
    return { fecha: d.toISOString().slice(0, 10), saldo: String(v), inferior: String(v - 50000), superior: String(v + 50000) }
  }),
  recurrentes: [
    { descripcion: 'sueldo', tipo: 'INGRESO', monto: '950000.00', dia: 1 },
    { descripcion: 'alquiler', tipo: 'GASTO', monto: '-280000.00', dia: 3 },
  ],
  neto_recurrente_mensual: '670000.00',
  neto_variable_mensual: '-370000.00',
  meses_historial: 5,
  parcial: false,
  confianza: '0.84',
  fecha_quiebre: null,
  dias_hasta_quiebre: null,
  sin_datos: false,
  mensaje: null,
  aviso: 'Las proyecciones son estimaciones y no constituyen asesoramiento financiero.',
  modelo: 'proyeccion-saldo-1.0.0',
}

export const ALERTA = {
  id: 'a1',
  tipo: 'QUIEBRE_CAJA',
  severidad: 'ALTA',
  titulo: 'Quiebre de caja proyectado (ARS)',
  mensaje: 'Alerta financiera: su saldo proyectado es insuficiente. Revise sus movimientos.',
  estado: 'ACTIVA',
  moneda: 'ARS',
  datos: { dias: 12 },
  fecha_creacion: '2026-12-01T12:00:00-03:00',
  fecha_lectura: null,
  fecha_resolucion: null,
}

export const SIN_ALERTAS = { items: [] as unknown[], vigentes: 0, no_leidas: 0, nivel_riesgo: 'BAJO' }

/** Rutas comunes de una sesión iniciada (refresh OK + cuentas + categorías + resumen). */
export const CON_SESION = {
  'GET /proyeccion': { status: 200, body: PROYECCION as unknown },
  'GET /proyeccion/precision': {
    status: 200,
    body: { moneda: 'ARS', meses_evaluados: 0, mae: null, mape: null, wape: null, umbral_mape: '0', detalle: [], mensaje: 'Todavía no hay meses cerrados suficientes.' } as unknown,
  },
  'GET /alertas': { status: 200, body: SIN_ALERTAS as unknown },
  'GET /escenarios': { status: 200, body: { items: [] } as unknown },
  'GET /notificaciones': { status: 200, body: { items: [], no_leidas: 0 } as unknown },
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
