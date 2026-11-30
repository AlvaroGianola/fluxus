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
  method?: 'GET' | 'POST'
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

export function refreshSession(): Promise<Sesion | null> {
  refreshEnCurso ??= rawRequest<Sesion>('/auth/refresh', { method: 'POST' })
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

/** Request autenticado: si el access token venció, renueva la sesión y reintenta una vez. */
export async function apiAuth<T>(path: string, opciones: Omit<Opciones, 'auth'> = {}): Promise<T> {
  try {
    return await rawRequest<T>(path, { ...opciones, auth: true })
  } catch (e) {
    if (e instanceof ApiError && e.status === 401 && (await refreshSession())) {
      return rawRequest<T>(path, { ...opciones, auth: true })
    }
    throw e
  }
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
  }) => apiPost<{ mensaje: string; correo_enviado: boolean }>('/auth/registro', datos),
  reenviar: (email: string) => apiPost<{ mensaje: string }>('/auth/registro/reenviar', { email }),
  activar: (token: string) => apiPost<{ mensaje: string }>('/auth/activar', { token }),
  login: (email: string, password: string) =>
    apiPost<{ mensaje: string; desafio_id: string }>('/auth/login', { email, password }),
  verificar: (desafio_id: string, codigo: string) =>
    apiPost<Sesion>('/auth/login/verificar', { desafio_id, codigo }),
  logout: () => apiPost<null>('/auth/logout'),
  me: () => apiAuth<Usuario>('/me'),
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

export function mensajeDeError(e: unknown): string {
  if (e instanceof ApiError && e.body?.mensaje) return e.body.mensaje
  return 'No se pudo conectar con el servidor. Intentá de nuevo.'
}
