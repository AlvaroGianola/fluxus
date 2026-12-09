// Prueba de carga de Fluxus (Fase 9, ADR-0019). Corre con k6 dentro del stack aislado de
// compose.carga.yml (scripts/carga.sh). Usuarios y datos 100 % sintéticos (seed_carga).
//
// Cada usuario virtual (VU) inicia sesión una vez con su usuario carga-NNN (el código de
// 6 dígitos se lee de mailpit) y después repite: abrir el dashboard, registrar un gasto,
// consultar el historial y simular una compra.
import http from 'k6/http'
import { check, fail, sleep } from 'k6'
import { Trend } from 'k6/metrics'

const BASE = __ENV.BASE_URL || 'http://localhost:8080'
const MAILPIT = __ENV.MAILPIT_URL || 'http://mailpit:8025'
const PASSWORD = __ENV.CARGA_PASSWORD
const VUS = Number(__ENV.VUS || 50)

const dashboard = new Trend('t_dashboard', true)
const movimiento = new Trend('t_movimiento', true)
const historial = new Trend('t_historial', true)
const simular = new Trend('t_simular', true)

export const options = {
  scenarios: {
    usuarios: {
      executor: 'ramping-vus',
      startVUs: 0,
      stages: [
        { duration: '1m', target: VUS }, // rampa: los logins no llegan todos juntos
        { duration: __ENV.DURACION || '4m', target: VUS },
        { duration: '20s', target: 0 },
      ],
      gracefulRampDown: '30s',
    },
  },
  thresholds: {
    t_dashboard: ['p(95)<5000'],
    t_movimiento: ['p(95)<3000'],
    t_simular: ['p(95)<3000'],
    http_req_failed: ['rate<0.01'],
  },
}

const JSON_H = { 'Content-Type': 'application/json', 'X-Requested-With': 'fluxus' }
const email = (vu) => `carga-${String(((vu - 1) % VUS) + 1).padStart(3, '0')}@example.com`

function codigoDeMailpit(para, desde) {
  for (let i = 0; i < 40; i++) {
    const r = http.get(`${MAILPIT}/api/v1/search?query=${encodeURIComponent(`to:"${para}"`)}`, {
      tags: { name: 'mailpit' },
      responseCallback: http.expectedStatuses(200),
    })
    const correo = (r.json('messages') || []).find(
      (m) => m.Subject.includes('código de verificación') && Date.parse(m.Created) >= desde,
    )
    if (correo) {
      const texto = http.get(`${MAILPIT}/api/v1/message/${correo.ID}`, { tags: { name: 'mailpit' } }).json('Text')
      const m = /\b(\d{6})\b/.exec(texto)
      if (m) return m[1]
    }
    sleep(0.5)
  }
  fail(`no llegó el código para ${para}`)
}

function iniciarSesion() {
  const u = email(__VU)
  const desde = Date.now() - 2000
  const r = http.post(`${BASE}/api/auth/login`, JSON.stringify({ email: u, password: PASSWORD }), {
    headers: JSON_H,
    tags: { name: 'login' },
  })
  if (!check(r, { 'login 200': (x) => x.status === 200 })) fail(`login ${r.status}: ${r.body}`)
  const codigo = codigoDeMailpit(u, desde)
  const v = http.post(
    `${BASE}/api/auth/login/verificar`,
    JSON.stringify({ desafio_id: r.json('desafio_id'), codigo }),
    { headers: JSON_H, tags: { name: 'verificar' } },
  )
  if (!check(v, { 'verificar 200': (x) => x.status === 200 })) fail(`verificar ${v.status}`)
  return v.json('access_token')
}

let token = null
let cuentaId = null

function fechaSimulada() {
  const d = new Date(Date.now() + 20 * 86400000)
  return d.toISOString().slice(0, 10)
}

export default function () {
  if (!token) token = iniciarSesion()
  const H = { ...JSON_H, Authorization: `Bearer ${token}` }
  const get = (path, name) => ['GET', `${BASE}/api${path}`, null, { headers: H, tags: { name } }]

  // 1) Dashboard: las mismas consultas en paralelo que hace DashboardPage.
  let t0 = Date.now()
  const rs = http.batch([
    get('/resumen?moneda=ARS', 'resumen'),
    get('/cuentas', 'cuentas'),
    get('/categorias', 'categorias'),
    get('/proyeccion?moneda=ARS', 'proyeccion'),
    get('/alertas', 'alertas'),
  ])
  dashboard.add(Date.now() - t0)
  check(rs, { 'dashboard 200': (x) => x.every((r) => r.status === 200) })
  if (!cuentaId && rs[1].status === 200) cuentaId = rs[1].json('0.id')
  sleep(1 + Math.random() * 2)

  // 2) Registrar un gasto (lo categoriza CU-05 y reevalúa alertas).
  const r = http.post(
    `${BASE}/api/movimientos`,
    JSON.stringify({
      tipo: 'GASTO',
      cuenta_id: cuentaId,
      monto: String(500 + Math.floor(Math.random() * 20000)),
      descripcion: ['Supermercado', 'Uber', 'Farmacia', 'Delivery pizza'][Math.floor(Math.random() * 4)],
    }),
    { headers: H, tags: { name: 'movimiento' } },
  )
  movimiento.add(r.timings.duration)
  check(r, { 'movimiento 201': (x) => x.status === 201 })
  sleep(1 + Math.random() * 2)

  // 3) Historial con filtros y paginado.
  t0 = Date.now()
  const h = http.get(`${BASE}/api/movimientos?limite=50&desplazamiento=0`, { headers: H, tags: { name: 'historial' } })
  historial.add(h.timings.duration)
  check(h, { 'historial 200': (x) => x.status === 200 })
  sleep(1 + Math.random() * 2)

  // 4) Simular una compra (CU-07). Se borra después para no llegar a la cuota de escenarios.
  const s = http.post(
    `${BASE}/api/simulaciones`,
    JSON.stringify({ nombre: 'Notebook', monto: '150000', moneda: 'ARS', fecha: fechaSimulada() }),
    { headers: H, tags: { name: 'simular' } },
  )
  simular.add(s.timings.duration)
  if (check(s, { 'simular 201': (x) => x.status === 201 })) {
    http.del(`${BASE}/api/escenarios/${s.json('escenario.id')}`, null, { headers: H, tags: { name: 'borrar_escenario' } })
  }
  sleep(2 + Math.random() * 3)
}
