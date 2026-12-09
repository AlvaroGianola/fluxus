// Cliente de la API. Todas las rutas van bajo /api (proxy de Vite o nginx).
//
// El access token vive solo en memoria (nunca en localStorage). El refresh token está
// en una cookie httpOnly que el navegador manda sola a /api/auth.

export interface ApiErrorBody {
  codigo?: string
  mensaje?: string
  desafio_id?: string
  campos?: string[]
}

export class ApiError extends Error {
  readonly status: number
  readonly body: ApiErrorBody | null

  constructor(status: number, body: ApiErrorBody | null) {
    super(body?.mensaje ?? `La API respondió ${status}`)
    this.status = status
    this.body = body
  }
}

export interface Usuario {
  id: string
  nombre: string
  email: string
  rol: string
  ultimo_login: string | null
  alertas_correo?: boolean
  /** Fase 8: falta aceptar la versión vigente de términos y privacidad */
  terminos_pendientes?: boolean
}

export interface Sesion {
  mensaje: string
  access_token: string
  token_type: string
  expira_en: number
  usuario: Usuario
}

let accessToken: string | null = null

export function setAccessToken(token: string | null): void {
  accessToken = token
}

interface Opciones {
  method?: 'GET' | 'POST' | 'PATCH' | 'DELETE'
  body?: unknown
  auth?: boolean
}

async function rawRequest<T>(path: string, { method = 'GET', body, auth }: Opciones): Promise<T> {
  const headers: Record<string, string> = {
    Accept: 'application/json',
    // Cabecera propia: la API la exige en refresh/logout (defensa CSRF).
    'X-Requested-With': 'fluxus',
  }
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  if (auth && accessToken) headers.Authorization = `Bearer ${accessToken}`

  const res = await fetch(`/api${path}`, {
    method,
    headers,
    credentials: 'same-origin',
    body: body === undefined ? undefined : JSON.stringify(body),
  })
  const data: unknown = res.status === 204 ? null : await res.json().catch(() => null)
  if (!res.ok) throw new ApiError(res.status, data as ApiErrorBody | null)
  return data as T
}

// Un solo refresh a la vez: si se piden dos juntos (p. ej. StrictMode), el segundo
// reusaría el token ya rotado y la API cerraría la sesión por detección de reúso.
let refreshEnCurso: Promise<Sesion | null> | null = null

/** La cookie de refresh es la misma en todas las pestañas: si dos renuevan a la vez,
 * la segunda manda el token que la primera acaba de rotar y la API lo toma como reúso.
 * Con Web Locks, la renovación se serializa entre pestañas y la segunda ya sale con la
 * cookie nueva. Sin la API (navegadores viejos) queda solo la serialización por pestaña. */
export const CANDADO_REFRESH = 'fluxus-refresh'

function conCandadoEntrePestanas<T>(fn: () => Promise<T>): Promise<T> {
  const locks = typeof navigator === 'undefined' ? undefined : navigator.locks
  return locks?.request ? locks.request(CANDADO_REFRESH, fn) : fn()
}

export function refreshSession(): Promise<Sesion | null> {
  refreshEnCurso ??= conCandadoEntrePestanas(() => rawRequest<Sesion>('/auth/refresh', { method: 'POST' }))
    .then((s) => {
      setAccessToken(s.access_token)
      return s
    })
    .catch(() => {
      setAccessToken(null)
      return null
    })
    .finally(() => {
      refreshEnCurso = null
    })
  return refreshEnCurso
}

/** Evento global: un cambio en movimientos o cuentas puede crear o resolver alertas
 * (CU-06 en tiempo real). La barra superior y el dashboard lo escuchan para recargar. */
export const EVENTO_DATOS = 'fluxus:datos-cambiados'
const RUTAS_QUE_CAMBIAN_DATOS = /^\/(movimientos|cuentas|importaciones)/

function avisarCambio(path: string, method: Opciones['method']): void {
  if (method && method !== 'GET' && RUTAS_QUE_CAMBIAN_DATOS.test(path)) {
    window.dispatchEvent(new Event(EVENTO_DATOS))
  }
}

/** Request autenticado: si el access token venció, renueva la sesión y reintenta una vez. */
export async function apiAuth<T>(path: string, opciones: Omit<Opciones, 'auth'> = {}): Promise<T> {
  let r: T
  try {
    r = await rawRequest<T>(path, { ...opciones, auth: true })
  } catch (e) {
    if (e instanceof ApiError && e.status === 401 && (await refreshSession())) {
      r = await rawRequest<T>(path, { ...opciones, auth: true })
    } else {
      throw e
    }
  }
  avisarCambio(path, opciones.method)
  return r
}

export function apiPost<T>(path: string, body?: unknown): Promise<T> {
  return rawRequest<T>(path, { method: 'POST', body })
}

// ---- Endpoints
export const auth = {
  registro: (datos: {
    nombre: string
    email: string
    password: string
    password_confirmacion: string
    acepta_terminos: boolean
  }) => apiPost<{ mensaje: string; correo_enviado: boolean }>('/auth/registro', datos),
  reenviar: (email: string) => apiPost<{ mensaje: string }>('/auth/registro/reenviar', { email }),
  activar: (token: string) => apiPost<{ mensaje: string }>('/auth/activar', { token }),
  login: (email: string, password: string) =>
    apiPost<{ mensaje: string; desafio_id: string }>('/auth/login', { email, password }),
  verificar: (desafio_id: string, codigo: string) =>
    apiPost<Sesion>('/auth/login/verificar', { desafio_id, codigo }),
  logout: () => apiPost<null>('/auth/logout'),
  me: () => apiAuth<Usuario>('/me'),
  reenviarCodigo: (desafio_id: string) =>
    apiPost<{ mensaje: string }>('/auth/login/reenviar', { desafio_id }),
  recuperar: (email: string) => apiPost<{ mensaje: string }>('/auth/recuperar', { email }),
  restablecer: (token: string, password: string, password_confirmacion: string) =>
    apiPost<{ mensaje: string }>('/auth/recuperar/confirmar', { token, password, password_confirmacion }),
  cambiarPassword: (actual: string, nueva: string, confirmacion: string) =>
    apiAuth<{ mensaje: string }>('/auth/password', {
      method: 'POST',
      body: { actual, nueva, confirmacion },
    }),
  actualizarPerfil: (cambios: { nombre?: string; alertas_correo?: boolean }) =>
    apiAuth<{ mensaje: string; usuario: Usuario }>('/me', { method: 'PATCH', body: cambios }),
  aceptarTerminos: (version: string) =>
    apiAuth<{ mensaje: string; usuario: Usuario }>('/me/terminos', { method: 'POST', body: { version } }),
  exportarDatos: () => descargar('/me/exportar', 'fluxus-datos.json'),
  // CU-15: eliminar la cuenta (contraseña + código por correo)
  solicitarBaja: (password: string) =>
    apiAuth<{ mensaje: string; desafio_id: string }>('/me/baja', { method: 'POST', body: { password } }),
  reenviarCodigoBaja: (desafio_id: string) =>
    apiAuth<{ mensaje: string }>('/me/baja/reenviar', { method: 'POST', body: { desafio_id } }),
  confirmarBaja: (desafio_id: string, codigo: string) =>
    apiAuth<{ mensaje: string }>('/me/baja/confirmar', { method: 'POST', body: { desafio_id, codigo } }),
}

// ---- Salud
export interface Health {
  status: 'ok' | 'degraded'
  db: 'ok' | 'error'
  version: string
}

export async function getHealth(): Promise<Health> {
  try {
    return await rawRequest<Health>('/health', {})
  } catch (e) {
    // 503: la API responde pero la base no.
    if (e instanceof ApiError && e.status === 503 && e.body) return e.body as unknown as Health
    throw e
  }
}

// ---- Finanzas (Fase 3)
export type Moneda = 'ARS' | 'USD' | 'EUR'
export type TipoCuenta =
  | 'CAJA_AHORRO'
  | 'CUENTA_CORRIENTE'
  | 'TARJETA_CREDITO'
  | 'TARJETA_DEBITO'
  | 'OTRA'
export type TipoMovimiento = 'INGRESO' | 'GASTO' | 'AJUSTE'

export interface Saldo {
  moneda: Moneda
  saldo: string
}

export interface Cuenta {
  id: string
  alias: string
  tipo: TipoCuenta
  moneda: Moneda
  es_principal: boolean
  activa: boolean
  saldos: Saldo[]
}

export interface Categoria {
  id: string
  nombre: string
  descripcion: string | null
  color: string | null
  es_sistema: boolean
}

export interface Movimiento {
  id: string
  tipo: TipoMovimiento
  monto: string
  moneda: Moneda
  fecha: string
  descripcion: string | null
  cuenta_id: string
  cuenta_alias: string
  categoria_id: string | null
  categoria_nombre: string | null
  categoria_origen?: OrigenCategoria | null
  categoria_confianza?: string | null
  origen: string
  estado: string
}

export type OrigenCategoria = 'MANUAL' | 'REGLA' | 'HISTORIAL' | 'MODELO' | 'OTROS'

export interface NuevoMovimiento {
  tipo: 'INGRESO' | 'GASTO'
  cuenta_id: string
  monto: string
  moneda?: Moneda
  descripcion?: string
  categoria_id?: string
  fecha?: string
  confirmar_retroactivo?: boolean
}

export interface Totales {
  moneda: Moneda
  ingresos: string
  gastos: string
  neto: string
}

export interface Historico {
  items: Movimiento[]
  total: number
  limite: number
  desplazamiento: number
  totales: Totales[]
  mensaje: string | null
}

export interface Resumen {
  moneda: Moneda
  monedas: Moneda[]
  saldo_actual: string
  ingresos_mes: string
  gastos_mes: string
  neto_mes: string
  gastos_por_categoria: {
    categoria_id: string | null
    nombre: string
    color: string | null
    total: string
    porcentaje: string
  }[]
  evolucion: { fecha: string; saldo: string }[]
  recientes: Movimiento[]
}

export interface Balance {
  por_moneda: Saldo[]
  por_cuenta: { cuenta_id: string; alias: string; tipo: TipoCuenta; es_principal: boolean; saldos: Saldo[] }[]
}

export type FiltrosHistorico = Partial<{
  q: string
  moneda: string
  desde: string
  hasta: string
  tipo: string
  cuenta_id: string
  categoria_id: string
  limite: number
  desplazamiento: number
}>

function query(filtros: Record<string, unknown>): string {
  const p = new URLSearchParams()
  for (const [k, v] of Object.entries(filtros)) if (v !== undefined && v !== '') p.set(k, String(v))
  const s = p.toString()
  return s ? `?${s}` : ''
}

export const finanzas = {
  cuentas: () => apiAuth<Cuenta[]>('/cuentas'),
  crearCuenta: (datos: {
    alias: string
    tipo: TipoCuenta
    moneda: Moneda
    es_principal?: boolean
    saldo_inicial?: string
  }) => apiAuth<{ mensaje: string; cuenta: Cuenta }>('/cuentas', { method: 'POST', body: datos }),
  actualizarCuenta: (id: string, datos: { alias?: string; es_principal?: boolean }) =>
    apiAuth<{ mensaje: string; cuenta: Cuenta }>(`/cuentas/${id}`, { method: 'PATCH', body: datos }),
  eliminarCuenta: (id: string) =>
    apiAuth<{ mensaje: string }>(`/cuentas/${id}`, { method: 'DELETE' }),
  categorias: () => apiAuth<Categoria[]>('/categorias'),
  registrar: (datos: NuevoMovimiento) =>
    apiAuth<{ mensaje: string; advertencia: string | null; saldo_resultante: string; movimiento: Movimiento }>(
      '/movimientos',
      { method: 'POST', body: datos },
    ),
  historico: (filtros: FiltrosHistorico = {}) => apiAuth<Historico>(`/movimientos${query(filtros)}`),
  modificar: (
    id: string,
    cambios: Partial<Omit<NuevoMovimiento, 'confirmar_retroactivo' | 'categoria_id'>> & {
      categoria_id?: string | null
    },
  ) =>
    apiAuth<{ mensaje: string; movimiento: Movimiento }>(`/movimientos/${id}`, {
      method: 'PATCH',
      body: cambios,
    }),
  eliminar: (id: string) =>
    apiAuth<{ mensaje: string }>(`/movimientos/${id}`, { method: 'DELETE' }),
  balances: () => apiAuth<Balance>('/balances'),
  resumen: (moneda: Moneda) => apiAuth<Resumen>(`/resumen?moneda=${moneda}`),
  exportar: (filtros: FiltrosHistorico) => descargar(`/movimientos/exportar${query(filtros)}`),
}

// ---- Importación (CU-19)
export interface FilaImport {
  numero: number
  estado: 'VALIDA' | 'DUPLICADO' | 'ERROR'
  fecha: string | null
  tipo: TipoMovimiento | null
  monto: string | null
  moneda: Moneda | null
  descripcion: string | null
  cuenta_alias: string | null
  categoria_nombre: string | null
  categoria_metodo?: OrigenCategoria | null
  errores: string[]
  avisos: string[]
}

export interface VistaImport {
  columnas: Record<string, string>
  total: number
  validas: number
  con_error: number
  duplicadas: number
  filas: FilaImport[]
}

/** POST multipart autenticado (con un reintento si el access token venció). */
async function subirArchivo<T>(path: string, form: () => FormData): Promise<T> {
  const enviar = () =>
    fetch(`/api${path}`, {
      method: 'POST',
      headers: accessToken ? { Authorization: `Bearer ${accessToken}` } : {},
      credentials: 'same-origin',
      body: form(),
    })
  let res = await enviar()
  if (res.status === 401 && (await refreshSession())) res = await enviar()
  const data: unknown = await res.json().catch(() => null)
  if (!res.ok) throw new ApiError(res.status, data as ApiErrorBody | null)
  return data as T
}

function formImport(archivo: File, cuentaId?: string, filas?: number[]): FormData {
  const f = new FormData()
  f.append('archivo', archivo)
  if (cuentaId) f.append('cuenta_id', cuentaId)
  if (filas) f.append('filas', filas.join(','))
  return f
}

export const importacion = {
  previsualizar: (archivo: File, cuentaId?: string) =>
    subirArchivo<VistaImport>('/movimientos/importar/previsualizar', () => formImport(archivo, cuentaId)),
  importar: (archivo: File, filas: number[], cuentaId?: string) =>
    subirArchivo<{ mensaje: string; lote: string; cantidad: number }>('/movimientos/importar', () =>
      formImport(archivo, cuentaId, filas),
    ),
  deshacer: (lote: string) => apiAuth<{ mensaje: string }>(`/importaciones/${lote}`, { method: 'DELETE' }),
  plantilla: () => descargar('/movimientos/plantilla'),
}

// ---- Categorización (CU-05)
export interface Condiciones {
  palabras: string[]
  coincidir: 'alguna' | 'todas'
  monto_min?: string | null
  monto_max?: string | null
}

export interface Regla {
  id: string
  nombre: string
  descripcion: string | null
  condiciones: Condiciones
  categoria_id: string
  categoria_nombre: string
  prioridad: number
  activa: boolean
}

export type ReglaIn = Omit<Regla, 'id' | 'categoria_nombre' | 'descripcion'> & { descripcion?: string }

export interface MetricasCategorizacion {
  modelo: {
    estado: 'ok' | 'sin_modelo'
    version: string | null
    entrenado: string | null
    umbral: number
    precision_no_vistos: number | null
    precision_vistos: number | null
  }
  uso: {
    gastos: number
    por_origen: Record<OrigenCategoria, number>
    automaticos: number
    sugerencias_evaluadas: number
    sugerencias_corregidas: number
    precision_observada: number | null
  }
}

export const categorizacion = {
  reglas: () => apiAuth<Regla[]>('/reglas'),
  crearRegla: (datos: ReglaIn) =>
    apiAuth<{ mensaje: string; regla: Regla }>('/reglas', { method: 'POST', body: datos }),
  actualizarRegla: (id: string, cambios: Partial<ReglaIn>) =>
    apiAuth<{ mensaje: string; regla: Regla }>(`/reglas/${id}`, { method: 'PATCH', body: cambios }),
  eliminarRegla: (id: string) => apiAuth<{ mensaje: string }>(`/reglas/${id}`, { method: 'DELETE' }),
  recategorizar: () => apiAuth<{ mensaje: string }>('/categorizacion/recategorizar', { method: 'POST' }),
  sugerir: (descripcion: string, monto?: string) =>
    apiAuth<{ categoria_id: string; categoria_nombre: string; metodo: OrigenCategoria; confianza: string }>(
      '/categorizacion/sugerir',
      { method: 'POST', body: { descripcion, monto: monto || undefined } },
    ),
  metricas: () => apiAuth<MetricasCategorizacion>('/categorizacion/metricas'),
}

// ---- Proyección (CU-09), alertas (CU-06) y notificaciones (H0013)
export interface MesProyectado {
  mes: string
  saldo_inicial: string
  saldo_final: string
  inferior: string
  superior: string
}

export interface PuntoProyectado {
  fecha: string
  saldo: string
  inferior: string
  superior: string
}

export interface Proyeccion {
  moneda: Moneda
  saldo_actual: string
  cierre_mes: MesProyectado | null
  meses: MesProyectado[]
  serie: PuntoProyectado[]
  recurrentes: { descripcion: string; tipo: 'INGRESO' | 'GASTO'; monto: string; dia: number }[]
  neto_recurrente_mensual: string
  neto_variable_mensual: string
  meses_historial: number
  parcial: boolean
  confianza: string
  fecha_quiebre: string | null
  dias_hasta_quiebre: number | null
  sin_datos: boolean
  mensaje: string | null
  aviso: string
  modelo: string
}

export interface Precision {
  moneda: Moneda
  meses_evaluados: number
  mae: string | null
  mape: string | null
  wape: string | null
  umbral_mape: string
  detalle: { mes: string; proyectado: string; real: string; error: string; meses_historial: number }[]
  mensaje: string | null
}

export type Severidad = 'INFO' | 'BAJA' | 'MEDIA' | 'ALTA' | 'CRITICA'
export type EstadoAlerta = 'ACTIVA' | 'LEIDA' | 'RESUELTA'
export type NivelRiesgo = 'BAJO' | 'MEDIO' | 'ALTO'

export interface Alerta {
  id: string
  tipo: 'QUIEBRE_CAJA' | 'SALDO_BAJO' | 'GASTO_ALTO' | 'SUSCRIPCION' | 'OTRA'
  severidad: Severidad
  titulo: string
  mensaje: string
  estado: EstadoAlerta
  moneda: Moneda | null
  datos: Record<string, unknown> | null
  fecha_creacion: string
  fecha_lectura: string | null
  fecha_resolucion: string | null
}

export interface Alertas {
  items: Alerta[]
  vigentes: number
  no_leidas: number
  nivel_riesgo: NivelRiesgo
}

export interface Notificacion {
  id: string
  tipo: string
  titulo: string
  mensaje: string
  data: { alerta_id?: string; severidad?: Severidad; correo?: string } | null
  fecha_creacion: string
  leida: boolean
}

export const prospectiva = {
  proyeccion: (moneda: Moneda) => apiAuth<Proyeccion>(`/proyeccion?moneda=${moneda}`),
  precision: (moneda: Moneda) => apiAuth<Precision>(`/proyeccion/precision?moneda=${moneda}`),
  alertas: (filtros: { estado?: 'VIGENTES' | EstadoAlerta | 'TODAS'; severidad?: Severidad } = {}) =>
    apiAuth<Alertas>(`/alertas${query(filtros)}`),
  leerAlerta: (id: string) => apiAuth<Alerta>(`/alertas/${id}/leer`, { method: 'POST' }),
  leerTodasAlertas: () => apiAuth<{ mensaje: string }>('/alertas/leer-todas', { method: 'POST' }),
  notificaciones: () => apiAuth<{ items: Notificacion[]; no_leidas: number }>('/notificaciones'),
  leerNotificacion: (id: string) => apiAuth<{ mensaje: string }>(`/notificaciones/${id}/leer`, { method: 'POST' }),
  leerTodasNotificaciones: () => apiAuth<{ mensaje: string }>('/notificaciones/leer-todas', { method: 'POST' }),
}

// ---- Simulador what-if (CU-07 · H0014, H0015)
export type TipoSimulado = 'EGRESO' | 'INGRESO'

export interface Metricas {
  saldo_minimo: string
  fecha_minimo: string
  saldo_final: string
  fecha_quiebre: string | null
  riesgo: NivelRiesgo
}

export interface ResultadoSimulacion {
  moneda: Moneda
  saldo_actual: string
  mes_referencia: string
  saldo_base_referencia: string
  saldo_proyectado: string
  variacion: string
  variacion_pct: string | null
  total: string
  riesgo: NivelRiesgo
  mensaje_riesgo: string
  escenario: Metricas
  base: Metricas
  meses: { mes: string; saldo_base: string; saldo_escenario: string; diferencia: string; movimientos: string }[]
  serie: { fecha: string; base: string; escenario: string; inferior: string; superior: string }[]
  considerados: number
  fuera_de_horizonte: number
  horizonte_hasta: string
  parcial: boolean
  mensaje: string | null
  avisos: string[]
  aviso: string
}

export interface MovimientoSimulado {
  id: string
  fecha: string
  descripcion: string | null
  monto: string
  tipo: TipoSimulado
  es_modificacion: boolean
  categoria_id: string | null
}

export type EstadoEscenario = 'BORRADOR' | 'EJECUTADO' | 'ARCHIVADO' | 'ELIMINADO'

export interface Escenario {
  id: string
  nombre: string
  descripcion: string | null
  moneda: Moneda
  estado: EstadoEscenario
  fecha_creacion: string
  fecha_ejecucion: string | null
  resultado: {
    saldo_proyectado: string
    variacion: string
    variacion_pct: string | null
    saldo_minimo: string
    fecha_minimo: string
    fecha_quiebre: string | null
    riesgo: NivelRiesgo
    total: string
    mes_referencia: string
  } | null
  movimientos: MovimientoSimulado[]
}

export interface NuevaSimulacion {
  nombre?: string
  monto: string
  moneda: Moneda
  fecha: string
  tipo: TipoSimulado
  categoria_id?: string
  cuotas: number
}

export interface NuevoEscenario {
  nombre: string
  descripcion?: string
  moneda: Moneda
  movimientos: { fecha: string; monto: string; tipo: TipoSimulado; descripcion?: string; cuotas?: number }[]
  modificaciones: { recurrente: string; nuevo_monto: string }[]
}

export interface Comparacion {
  moneda: Moneda
  base: Metricas
  base_meses: { mes: string; saldo: string }[]
  escenarios: {
    id: string
    nombre: string
    estado: EstadoEscenario
    metricas: Metricas
    diferencia_minimo: string
    diferencia_final: string
    total: string
    meses: { mes: string; saldo: string }[]
    recomendado: boolean
  }[]
  recomendado_id: string | null
  mensaje: string
  aviso: string
}

export const simulador = {
  simular: (datos: NuevaSimulacion) =>
    apiAuth<{ escenario: Escenario; resultado: ResultadoSimulacion }>('/simulaciones', {
      method: 'POST',
      body: datos,
    }),
  escenarios: (estado?: 'BORRADOR' | 'EJECUTADO' | 'ARCHIVADO' | 'TODOS') =>
    apiAuth<{ items: Escenario[] }>(`/escenarios${query({ estado })}`),
  crear: (datos: NuevoEscenario) => apiAuth<Escenario>('/escenarios', { method: 'POST', body: datos }),
  detalle: (id: string) => apiAuth<Escenario & { calculo: ResultadoSimulacion }>(`/escenarios/${id}`),
  ejecutar: (id: string) =>
    apiAuth<Escenario & { calculo: ResultadoSimulacion }>(`/escenarios/${id}/ejecutar`, { method: 'POST' }),
  archivar: (id: string) => apiAuth<Escenario>(`/escenarios/${id}/archivar`, { method: 'POST' }),
  eliminar: (id: string) => apiAuth<{ mensaje: string }>(`/escenarios/${id}`, { method: 'DELETE' }),
  comparar: (moneda: Moneda, ids: string[] = []) => {
    const p = new URLSearchParams({ moneda })
    for (const id of ids) p.append('ids', id)
    return apiAuth<Comparacion>(`/escenarios/comparacion?${p.toString()}`)
  },
}

/** Descarga autenticada (CSV o JSON): baja el archivo con el token y lo entrega al navegador. */
async function descargar(path: string, porDefecto = 'movimientos.csv'): Promise<void> {
  const pedir = () =>
    fetch(`/api${path}`, {
      headers: accessToken ? { Authorization: `Bearer ${accessToken}` } : {},
      credentials: 'same-origin',
    })
  let res = await pedir()
  if (res.status === 401 && (await refreshSession())) res = await pedir()
  if (!res.ok) throw new ApiError(res.status, await res.json().catch(() => null))
  const nombre =
    /filename="([^"]+)"/.exec(res.headers.get('Content-Disposition') ?? '')?.[1] ?? porDefecto
  const url = URL.createObjectURL(await res.blob())
  const a = document.createElement('a')
  a.href = url
  a.download = nombre
  a.click()
  URL.revokeObjectURL(url)
}

export function mensajeDeError(e: unknown): string {
  if (e instanceof ApiError && e.body?.mensaje) return e.body.mensaje
  return 'No se pudo conectar con el servidor. Intentá de nuevo.'
}

// ---- Configuración pública (Fase 9)
export interface ConfigPublica {
  registro_abierto: boolean
  terminos_version: string
}

let configEnCurso: Promise<ConfigPublica> | null = null

/** Una sola consulta por carga de la página. Si falla, se asume registro abierto: la API
 * igual rechaza el registro cuando está cerrado. */
export function configPublica(): Promise<ConfigPublica> {
  configEnCurso ??= rawRequest<ConfigPublica>('/config', {}).catch(() => {
    configEnCurso = null
    return { registro_abierto: true, terminos_version: '' }
  })
  return configEnCurso
}

/** Solo para tests: olvida la configuración ya pedida. */
export function olvidarConfigPublica(): void {
  configEnCurso = null
}

// ---- Administración (Fase 9). Sin datos financieros.
export type EstadoUsuario = 'PENDIENTE_VALIDACION' | 'ACTIVO' | 'INACTIVO' | 'SUSPENDIDO' | 'ELIMINADO'

export interface MetricasAdmin {
  usuarios: {
    total: number
    por_estado: Record<string, number>
    registros_7d: number
    registros_30d: number
    activos_7d: number
    activos_30d: number
    cerca_de_cuota: number
  }
  totales: Record<string, number>
  cuotas: Record<string, number>
  base_bytes: number | null
  registro_abierto: boolean
}

export interface UsuarioAdmin {
  id: string
  nombre: string
  email: string
  rol: string
  estado: EstadoUsuario
  fecha_registro: string
  ultimo_login: string | null
  cuentas: number
  movimientos: number
  reglas: number
  escenarios: number
}

export interface PaginaUsuarios {
  items: UsuarioAdmin[]
  total: number
  limite: number
  desplazamiento: number
}

export const admin = {
  metricas: () => apiAuth<MetricasAdmin>('/admin/metricas'),
  usuarios: (filtros: { q?: string; estado?: string; limite?: number; desplazamiento?: number }) =>
    apiAuth<PaginaUsuarios>(`/admin/usuarios${query(filtros)}`),
  suspender: (id: string) =>
    apiAuth<{ mensaje: string; estado: EstadoUsuario }>(`/admin/usuarios/${id}/suspender`, { method: 'POST' }),
  reactivar: (id: string) =>
    apiAuth<{ mensaje: string; estado: EstadoUsuario }>(`/admin/usuarios/${id}/reactivar`, { method: 'POST' }),
}
