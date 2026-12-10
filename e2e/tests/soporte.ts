// Ayudas compartidas: usuarios sintéticos, correos de mailpit y datos de prueba por API.
// Todo es sintético (CLAUDE.md): cada prueba crea su propio usuario @example.com.
import { randomBytes } from 'node:crypto'
import { expect, test as base, type APIRequestContext, type BrowserContext, type Page } from '@playwright/test'

const MAILPIT = process.env.MAILPIT_URL ?? 'http://mailpit:8025'

export interface Usuario {
  nombre: string
  email: string
  password: string
}

export function nuevoUsuario(prefijo = 'e2e'): Usuario {
  const id = `${Date.now().toString(36)}${randomBytes(3).toString('hex')}`
  return { nombre: `Prueba ${id}`, email: `${prefijo}-${id}@example.com`, password: `Clave${id}9X` }
}

// ------------------------------------------------------------------ correo (mailpit)
interface Correo {
  ID: string
  Subject: string
  Created: string
}

/** Espera el correo más reciente para `para` cuyo asunto contiene `asunto` y devuelve el texto. */
export async function esperarCorreo(
  request: APIRequestContext,
  para: string,
  asunto: string,
  { despuesDe = 0, segundos = 20 }: { despuesDe?: number; segundos?: number } = {},
): Promise<string> {
  const limite = Date.now() + segundos * 1000
  while (Date.now() < limite) {
    const r = await request.get(`${MAILPIT}/api/v1/search`, { params: { query: `to:"${para}"` } })
    if (r.ok()) {
      const { messages } = (await r.json()) as { messages: Correo[] }
      const correo = messages.find((m) => m.Subject.includes(asunto) && Date.parse(m.Created) >= despuesDe)
      if (correo) {
        const detalle = await request.get(`${MAILPIT}/api/v1/message/${correo.ID}`)
        return ((await detalle.json()) as { Text: string }).Text
      }
    }
    await new Promise((res) => setTimeout(res, 300))
  }
  throw new Error(`No llegó el correo "${asunto}" para ${para}`)
}

export function enlaceDe(texto: string, ruta: string): string {
  const m = texto.match(new RegExp(`https?://[^\\s]+${ruta}\\?token=[\\w-]+`))
  if (!m) throw new Error(`El correo no tiene un enlace a ${ruta}`)
  return new URL(m[0]).pathname + new URL(m[0]).search
}

export function tokenDe(texto: string, ruta: string): string {
  return new URLSearchParams(enlaceDe(texto, ruta).split('?')[1]).get('token') ?? ''
}

export function codigoOtp(texto: string): string {
  const m = texto.match(/\b(\d{6})\b/)
  if (!m) throw new Error('El correo no tiene un código de 6 dígitos')
  return m[1]
}

// ------------------------------------------------------------------ API
const CSRF = { 'X-Requested-With': 'fluxus' }

/** Registra y activa un usuario por API (el flujo por UI se prueba en auth.spec.ts). */
export async function crearUsuarioActivo(request: APIRequestContext, u: Usuario = nuevoUsuario()): Promise<Usuario> {
  const desde = Date.now() - 1000
  const r = await request.post('/api/auth/registro', {
    data: {
      nombre: u.nombre,
      email: u.email,
      password: u.password,
      password_confirmacion: u.password,
      acepta_terminos: true,
    },
  })
  expect(r.status(), await r.text()).toBe(201)
  const token = tokenDe(await esperarCorreo(request, u.email, 'activá tu cuenta', { despuesDe: desde }), '/activar')
  const a = await request.post('/api/auth/activar', { data: { token } })
  expect(a.ok(), await a.text()).toBeTruthy()
  return u
}

export class Api {
  constructor(
    private readonly request: APIRequestContext,
    private readonly token: string,
  ) {}

  private headers() {
    return { Authorization: `Bearer ${this.token}`, ...CSRF }
  }

  async get<T>(path: string): Promise<T> {
    const r = await this.request.get(`/api${path}`, { headers: this.headers() })
    expect(r.ok(), `${path}: ${await r.text()}`).toBeTruthy()
    return (await r.json()) as T
  }

  async post<T>(path: string, data?: unknown): Promise<T> {
    const r = await this.request.post(`/api${path}`, { headers: this.headers(), data })
    expect(r.ok(), `${path}: ${await r.text()}`).toBeTruthy()
    return (await r.json()) as T
  }

  /** Código HTTP de un GET (sin exigir que salga bien). */
  async status(path: string): Promise<number> {
    return (await this.request.get(`/api${path}`, { headers: this.headers() })).status()
  }

  async delete<T>(path: string): Promise<T> {
    const r = await this.request.delete(`/api${path}`, { headers: this.headers() })
    expect(r.ok(), `${path}: ${await r.text()}`).toBeTruthy()
    return (await r.json()) as T
  }

  async importarCsv(nombre: string, csv: string, cuentaId: string): Promise<{ lote: string; cantidad: number }> {
    const archivo = { name: nombre, mimeType: 'text/csv', buffer: Buffer.from(csv, 'utf-8') }
    const vista = await this.request.post('/api/movimientos/importar/previsualizar', {
      headers: this.headers(),
      multipart: { archivo, cuenta_id: cuentaId },
    })
    expect(vista.ok(), await vista.text()).toBeTruthy()
    const { filas } = (await vista.json()) as { filas: { numero: number; estado: string }[] }
    const elegidas = filas.filter((f) => f.estado === 'VALIDA').map((f) => f.numero)
    const r = await this.request.post('/api/movimientos/importar', {
      headers: this.headers(),
      multipart: { archivo, cuenta_id: cuentaId, filas: elegidas.join(',') },
    })
    expect(r.ok(), await r.text()).toBeTruthy()
    return (await r.json()) as { lote: string; cantidad: number }
  }

  crearCuenta(alias: string, saldo?: string, moneda = 'ARS') {
    return this.post<{ cuenta: { id: string } }>('/cuentas', {
      alias,
      tipo: 'CAJA_AHORRO',
      moneda,
      es_principal: true,
      saldo_inicial: saldo && Number(saldo) !== 0 ? saldo : undefined,
    })
  }
}

/** Inicia sesión por API dentro del contexto del navegador: la cookie de refresh queda en
 * el contexto, así la página entra directo al dashboard. Devuelve un cliente de la API. */
export async function iniciarSesionApi(context: BrowserContext, u: Usuario): Promise<Api> {
  const request = context.request
  const desde = Date.now() - 1000
  const r = await request.post('/api/auth/login', { data: { email: u.email, password: u.password } })
  expect(r.ok(), await r.text()).toBeTruthy()
  const { desafio_id } = (await r.json()) as { desafio_id: string }
  const codigo = codigoOtp(await esperarCorreo(request, u.email, 'código de verificación', { despuesDe: desde }))
  const v = await request.post('/api/auth/login/verificar', { data: { desafio_id, codigo } })
  expect(v.ok(), await v.text()).toBeTruthy()
  const { access_token } = (await v.json()) as { access_token: string }
  return new Api(request, access_token)
}

// ------------------------------------------------------------------ datos sintéticos
const pad = (n: number) => String(n).padStart(2, '0')
const fechaCsv = (d: Date) => `${pad(d.getDate())}/${pad(d.getMonth() + 1)}/${d.getFullYear()}`

/** Historia sintética de `meses` meses cerrados (sueldo, alquiler y gastos chicos),
 * en el formato de la plantilla de importación (CU-19). */
export function historiaCsv(meses = 12, hoy = new Date()): string {
  const filas = ['Fecha;Tipo;Descripción;Categoría;Cuenta;Moneda;Monto']
  for (let k = meses; k >= 1; k--) {
    const año = hoy.getFullYear()
    const mes = hoy.getMonth() - k
    const dia = (d: number) => new Date(año, mes, d)
    filas.push(`${fechaCsv(dia(1))};Ingreso;Sueldo sintético;;;ARS;900000,00`)
    filas.push(`${fechaCsv(dia(5))};Gasto;Alquiler departamento;;;ARS;-320000,00`)
    filas.push(`${fechaCsv(dia(8))};Gasto;Supermercado semanal;;;ARS;-${85000 + k * 1000},00`)
    filas.push(`${fechaCsv(dia(12))};Gasto;Netflix suscripción;;;ARS;-9000,00`)
    filas.push(`${fechaCsv(dia(15))};Gasto;Carga de nafta;;;ARS;-45000,00`)
    filas.push(`${fechaCsv(dia(22))};Gasto;Supermercado semanal;;;ARS;-${70000 + k * 500},00`)
  }
  return filas.join('\r\n') + '\r\n'
}

// ------------------------------------------------------------------ fixtures
interface Fixtures {
  usuario: Usuario
  api: Api
  /** página con sesión iniciada (usuario sintético nuevo, sin cuentas) */
  conSesion: Page
}

export const test = base.extend<Fixtures>({
  // Fase 10: en TODAS las pruebas, la página no puede violar la Content-Security-Policy.
  page: async ({ page }, use) => {
    const violaciones: string[] = []
    page.on('console', (m) => {
      if (/Content Security Policy/i.test(m.text())) violaciones.push(m.text())
    })
    await use(page)
    expect(violaciones, 'violaciones de la CSP').toEqual([])
  },
  usuario: async ({ request }, use) => {
    await use(await crearUsuarioActivo(request))
  },
  api: async ({ context, usuario }, use) => {
    await use(await iniciarSesionApi(context, usuario))
  },
  conSesion: async ({ page, api }, use) => {
    void api // fuerza el inicio de sesión antes de abrir la página
    await page.goto('/')
    await expect(page.getByLabel('Saldo actual')).toBeVisible()
    await use(page)
  },
})

export { expect }
