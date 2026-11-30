// Cliente mínimo de la API. Todas las rutas van bajo /api (proxy de Vite o nginx).

export class ApiError extends Error {
  readonly status: number
  readonly body: unknown

  constructor(status: number, body: unknown) {
    super(`API respondió ${status}`)
    this.status = status
    this.body = body
  }
}

export async function apiGet<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`/api${path}`, {
    ...init,
    headers: { Accept: 'application/json', ...init?.headers },
  })
  const body: unknown = await res.json().catch(() => null)
  if (!res.ok) throw new ApiError(res.status, body)
  return body as T
}

export interface Health {
  status: 'ok' | 'degraded'
  db: 'ok' | 'error'
  version: string
}

export async function getHealth(): Promise<Health> {
  try {
    return await apiGet<Health>('/health')
  } catch (e) {
    // 503: la API responde pero la base no.
    if (e instanceof ApiError && e.status === 503 && e.body) return e.body as Health
    throw e
  }
}
