import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, screen, within } from '@testing-library/react'
import { CON_SESION, SESION, mockApi, renderApp } from '../test/utils.tsx'

const SESION_ADMIN = { ...SESION, usuario: { ...SESION.usuario, id: 'u0', nombre: 'Carla', rol: 'ADMIN' } }

const METRICAS = {
  usuarios: {
    total: 3,
    por_estado: { ACTIVO: 2, SUSPENDIDO: 1 },
    registros_7d: 3,
    registros_30d: 3,
    activos_7d: 2,
    activos_30d: 2,
    cerca_de_cuota: 1,
  },
  totales: { cuentas: 4, movimientos: 120, reglas: 0, escenarios: 1 },
  cuotas: { cuentas: 20, movimientos: 50000, reglas: 200, escenarios: 50 },
  base_bytes: 12 * 1024 * 1024,
  registro_abierto: true,
}

const fila = (id: string, email: string, estado: string, rol = 'USUARIO') => ({
  id,
  nombre: email.split('@')[0],
  email,
  rol,
  estado,
  fecha_registro: '2026-12-01T12:00:00Z',
  ultimo_login: null,
  cuentas: 2,
  movimientos: 60,
  reglas: 0,
  escenarios: 0,
})

const USUARIOS = {
  items: [
    fila('u0', 'carla@example.com', 'ACTIVO', 'ADMIN'),
    fila('u1', 'ana@example.com', 'ACTIVO'),
    fila('u2', 'beto@example.com', 'SUSPENDIDO'),
  ],
  total: 3,
  limite: 20,
  desplazamiento: 0,
}

function rutasAdmin(extra: Record<string, unknown> = {}) {
  return {
    ...CON_SESION,
    'POST /auth/refresh': { status: 200, body: SESION_ADMIN },
    'GET /admin/metricas': { status: 200, body: METRICAS },
    'GET /admin/usuarios': { status: 200, body: USUARIOS },
    ...extra,
  }
}

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

describe('AdminPage (Fase 9)', () => {
  it('muestra métricas y usuarios; solo ofrece suspender a usuarios comunes activos', async () => {
    mockApi(rutasAdmin())
    renderApp('/admin')
    expect(await screen.findByText('ana@example.com')).toBeInTheDocument()
    expect(screen.getByText('12.0 MB')).toBeInTheDocument()
    expect(screen.getByText('1 cerca de una cuota')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Suspender a ana@example.com' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Suspender a carla@example.com' })).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Reactivar a beto@example.com' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /Administración/ })).toBeInTheDocument()
  })

  it('suspende con confirmación y muestra el mensaje de la API', async () => {
    const fetchMock = mockApi(
      rutasAdmin({
        'POST /admin/usuarios/u1/suspender': {
          status: 200,
          body: { mensaje: 'El usuario fue suspendido y se cerraron sus sesiones.', estado: 'SUSPENDIDO' },
        },
      }),
    )
    renderApp('/admin')
    fireEvent.click(await screen.findByRole('button', { name: 'Suspender a ana@example.com' }))
    const dialogo = await screen.findByRole('alertdialog')
    fireEvent.click(within(dialogo).getByRole('button', { name: 'Suspender' }))
    expect(await screen.findByText('El usuario fue suspendido y se cerraron sus sesiones.')).toBeInTheDocument()
    expect(fetchMock.mock.calls.some(([u, i]) => u === '/api/admin/usuarios/u1/suspender' && i?.method === 'POST')).toBe(
      true,
    )
  })

  it('busca por email', async () => {
    const fetchMock = mockApi(rutasAdmin())
    renderApp('/admin')
    await screen.findByText('ana@example.com')
    fireEvent.change(screen.getByLabelText('Buscar usuarios'), { target: { value: 'ana' } })
    fireEvent.click(screen.getByRole('button', { name: 'Buscar' }))
    await vi.waitFor(() =>
      expect(fetchMock.mock.calls.some(([u]) => String(u).startsWith('/api/admin/usuarios?q=ana'))).toBe(true),
    )
  })

  it('un usuario común no ve el menú ni entra a /admin', async () => {
    const fetchMock = mockApi(CON_SESION)
    renderApp('/admin')
    expect(await screen.findByRole('link', { name: /Configuración/ })).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: /Administración/ })).not.toBeInTheDocument()
    expect(fetchMock.mock.calls.some(([u]) => String(u).startsWith('/api/admin'))).toBe(false)
  })
})
