import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, screen, waitFor, within } from '@testing-library/react'
import { ALERTA, CON_SESION, PROYECCION, mockApi, renderApp } from '../test/utils.tsx'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  localStorage.clear()
})

const CON_ALERTA = {
  ...CON_SESION,
  'GET /alertas': { status: 200, body: { items: [ALERTA], vigentes: 1, no_leidas: 1, nivel_riesgo: 'ALTO' } },
  'GET /notificaciones': {
    status: 200,
    body: {
      items: [
        {
          id: 'n1',
          tipo: 'QUIEBRE_CAJA',
          titulo: ALERTA.titulo,
          mensaje: ALERTA.mensaje,
          data: { alerta_id: 'a1', severidad: 'ALTA', correo: 'ENVIADO' },
          fecha_creacion: ALERTA.fecha_creacion,
          leida: false,
        },
      ],
      no_leidas: 1,
    },
  },
}

describe('Dashboard prospectivo (CU-08 / CU-09)', () => {
  it('muestra el saldo proyectado, el riesgo y las alertas activas', async () => {
    mockApi(CON_ALERTA)
    renderApp('/')
    const proyectado = await screen.findByRole('article', { name: 'Saldo proyectado fin de mes' })
    expect(await within(proyectado).findByText(/2\.100\.000,00/)).toBeInTheDocument()
    const riesgo = screen.getByRole('article', { name: 'Riesgo financiero' })
    expect(await within(riesgo).findByText('ALTO')).toBeInTheDocument()
    const alertas = screen.getByRole('region', { name: 'Alertas inteligentes' })
    expect(await within(alertas).findByText(ALERTA.titulo)).toBeInTheDocument()
    expect(screen.getByRole('img', { name: 'Evolución y proyección del saldo' })).toBeInTheDocument()
    expect(screen.getByTestId('banda-proyeccion')).toBeInTheDocument()
    const proy = screen.getByRole('region', { name: 'Proyección' })
    expect(within(proy).getByText(/Días al descubierto/)).toBeInTheDocument()
    expect(within(proy).getByText(/84%/)).toBeInTheDocument()
    expect(screen.getByRole('region', { name: 'Compromisos recurrentes' })).toHaveTextContent('sueldo')
  })

  it('proyección parcial (CU-09 A1) muestra el aviso de baja precisión', async () => {
    const msg = 'Proyección parcial: hay menos de 3 meses de historial, así que la precisión es baja.'
    mockApi({
      ...CON_SESION,
      'GET /proyeccion': { status: 200, body: { ...PROYECCION, parcial: true, meses_historial: 1, mensaje: msg } },
    })
    renderApp('/')
    expect(await screen.findByText(msg)).toBeInTheDocument()
    expect(screen.getByRole('article', { name: 'Saldo proyectado fin de mes' })).toHaveTextContent('Proyección parcial')
  })

  it('aviso parcial (CU-08): si falla la proyección, el resto del dashboard sigue', async () => {
    mockApi({ ...CON_SESION, 'GET /proyeccion': { status: 500, body: {} } })
    renderApp('/')
    expect((await screen.findAllByText(/No fue posible calcular la proyección/)).length).toBeGreaterThan(0)
    expect(await screen.findByText('Visa')).toBeInTheDocument()
  })
})

describe('Notificaciones (H0013)', () => {
  it('la campana muestra las no leídas y lleva al centro de alertas', async () => {
    const fetchMock = mockApi({ ...CON_ALERTA, 'POST /notificaciones/n1/leer': { status: 200, body: { mensaje: 'ok' } } })
    renderApp('/')
    const campana = await screen.findByRole('button', { name: 'Notificaciones: 1 sin leer' })
    fireEvent.click(campana)
    fireEvent.click(await screen.findByRole('menuitem', { name: new RegExp(ALERTA.titulo.replace(/[()]/g, '.')) }))
    expect(await screen.findByRole('heading', { name: /Tus alertas/, level: 2 })).toBeInTheDocument()
    expect(fetchMock.mock.calls.some(([u, i]) => u === '/api/notificaciones/n1/leer' && i?.method === 'POST')).toBe(true)
  })
})

describe('Centro de alertas (CU-06)', () => {
  it('lista las alertas vigentes y permite marcarlas como leídas', async () => {
    const fetchMock = mockApi({
      ...CON_ALERTA,
      'POST /alertas/a1/leer': { status: 200, body: { ...ALERTA, estado: 'LEIDA' } },
    })
    renderApp('/alertas')
    expect(await screen.findByText('Tenés 1 alerta sin leer')).toBeInTheDocument()
    const tarjeta = (await screen.findByRole('heading', { name: ALERTA.titulo, level: 3 })).closest('article')!
    expect(within(tarjeta).getByText(ALERTA.mensaje)).toBeInTheDocument()
    expect(within(tarjeta).getByText('Alta')).toBeInTheDocument()
    fireEvent.click(within(tarjeta).getByRole('button', { name: 'Marcar leída' }))
    await waitFor(() =>
      expect(fetchMock.mock.calls.some(([u, i]) => u === '/api/alertas/a1/leer' && i?.method === 'POST')).toBe(true),
    )
  })

  it('filtra por severidad y por estado', async () => {
    const fetchMock = mockApi(CON_ALERTA)
    renderApp('/alertas')
    fireEvent.click(await screen.findByRole('button', { name: 'Crítica' }))
    await waitFor(() =>
      expect(fetchMock.mock.calls.some(([u]) => u === '/api/alertas?estado=VIGENTES&severidad=CRITICA')).toBe(true),
    )
    fireEvent.click(screen.getByRole('tab', { name: 'Resueltas' }))
    await waitFor(() =>
      expect(fetchMock.mock.calls.some(([u]) => String(u).startsWith('/api/alertas?estado=RESUELTA'))).toBe(true),
    )
  })

  it('muestra la precisión de la proyección con los meses evaluados (H0011)', async () => {
    mockApi({
      ...CON_SESION,
      'GET /proyeccion/precision': {
        status: 200,
        body: {
          moneda: 'ARS',
          meses_evaluados: 1,
          mae: '15000.00',
          mape: '3.20',
          wape: '3.20',
          umbral_mape: '100000.00',
          detalle: [{ mes: '2026-11', proyectado: '480000.00', real: '465000.00', error: '15000.00', meses_historial: 4 }],
          mensaje: null,
        },
      },
    })
    renderApp('/alertas')
    const card = await screen.findByRole('region', { name: 'Precisión de la proyección' })
    expect(await within(card).findByText('3,20 %')).toBeInTheDocument()
    expect(within(card).getByText('2026-11')).toBeInTheDocument()
  })
})

describe('Preferencia de alertas por correo', () => {
  it('se puede desactivar desde Configuración > Seguridad', async () => {
    const fetchMock = mockApi({
      ...CON_SESION,
      'PATCH /me': (body) => ({
        status: 200,
        body: {
          mensaje: 'ok',
          usuario: { id: 'u1', nombre: 'Ana', email: 'ana@example.com', rol: 'USUARIO', ultimo_login: null, ...(body as object) },
        },
      }),
    })
    renderApp('/configuracion?tab=seguridad')
    const check = await screen.findByRole('checkbox', { name: /alertas de severidad alta y crítica/ })
    expect(check).toBeChecked()
    fireEvent.click(check)
    expect(await screen.findByText(/Dejaste de recibir alertas por correo/)).toBeInTheDocument()
    const patch = fetchMock.mock.calls.find(([u, i]) => u === '/api/me' && i?.method === 'PATCH')
    expect(JSON.parse(String(patch?.[1]?.body))).toEqual({ alertas_correo: false })
  })
})
