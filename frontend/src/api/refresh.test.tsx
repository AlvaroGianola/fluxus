// Renovación de sesión entre pestañas: con Web Locks, dos pestañas que renuevan a la vez
// no mandan la misma cookie (la segunda espera a que la primera termine).
import { afterEach, describe, expect, it, vi } from 'vitest'

type ClienteModulo = typeof import('./client.ts')

/** LockManager mínimo: un candado exclusivo por nombre, en orden de llegada. */
function locksFalsos() {
  const colas = new Map<string, Promise<unknown>>()
  return {
    request: vi.fn((nombre: string, fn: () => Promise<unknown>) => {
      const previo = colas.get(nombre) ?? Promise.resolve()
      const actual = previo.then(fn, fn)
      colas.set(
        nombre,
        actual.catch(() => undefined),
      )
      return actual
    }),
  }
}

async function nuevaPestana(): Promise<ClienteModulo> {
  vi.resetModules()
  return import('./client.ts')
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('refreshSession entre pestañas', () => {
  it('serializa las renovaciones con navigator.locks', async () => {
    const locks = locksFalsos()
    vi.stubGlobal('navigator', { ...navigator, locks })
    let enVuelo = 0
    let maximo = 0
    let n = 0
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => {
        enVuelo += 1
        maximo = Math.max(maximo, enVuelo)
        await new Promise((r) => setTimeout(r, 20))
        enVuelo -= 1
        n += 1
        return new Response(JSON.stringify({ access_token: `t${n}`, usuario: {} }), { status: 200 })
      }),
    )
    const pestanaA = await nuevaPestana()
    const pestanaB = await nuevaPestana()
    const [a, b] = await Promise.all([pestanaA.refreshSession(), pestanaB.refreshSession()])

    expect(a?.access_token).toBe('t1')
    expect(b?.access_token).toBe('t2')
    expect(maximo).toBe(1) // nunca dos renovaciones al mismo tiempo
    expect(locks.request).toHaveBeenCalledTimes(2)
    expect(locks.request.mock.calls[0][0]).toBe(pestanaA.CANDADO_REFRESH)
  })

  it('sin Web Locks sigue funcionando (solo serializa dentro de la pestaña)', async () => {
    vi.stubGlobal('navigator', { ...navigator, locks: undefined })
    const fetchMock = vi.fn(async () => new Response(JSON.stringify({ access_token: 'x', usuario: {} }), { status: 200 }))
    vi.stubGlobal('fetch', fetchMock)
    const pestana = await nuevaPestana()
    const [a, b] = await Promise.all([pestana.refreshSession(), pestana.refreshSession()])
    expect(a?.access_token).toBe('x')
    expect(b).toBe(a)
    expect(fetchMock).toHaveBeenCalledTimes(1)
  })
})
