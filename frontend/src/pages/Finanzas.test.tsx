import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, screen, within } from '@testing-library/react'
import { CON_SESION, mockApi, renderApp } from '../test/utils.tsx'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

const MOV = {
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
  origen: 'MANUAL',
  estado: 'CATEGORIZADA',
}

describe('Registrar movimiento (CU-01/02/03)', () => {
  it('ofrece ingreso y gasto, y registra un gasto con advertencia', async () => {
    const fetchMock = mockApi({
      ...CON_SESION,
      'POST /movimientos': {
        status: 201,
        body: {
          mensaje: 'El gasto fue registrado exitosamente.',
          advertencia: 'Advertencia: esta operación dejará su cuenta con saldo insuficiente.',
          saldo_resultante: '-10.00',
          movimiento: MOV,
        },
      },
    })
    renderApp('/movimientos/nuevo')
    fireEvent.click(await screen.findByRole('button', { name: 'Registrar gasto' }))
    fireEvent.change(screen.getByLabelText('Monto'), { target: { value: '1010,00' } })
    fireEvent.change(screen.getByLabelText('Tipo de gasto'), { target: { value: 'k1' } })
    fireEvent.click(screen.getAllByRole('button', { name: 'Registrar gasto' })[1])

    expect(await screen.findByText(/El gasto fue registrado exitosamente/)).toBeInTheDocument()
    expect(screen.getByText(/saldo insuficiente/)).toBeInTheDocument()
    const llamada = fetchMock.mock.calls.find(([u, i]) => u === '/api/movimientos' && i?.method === 'POST')
    expect(JSON.parse(String(llamada?.[1]?.body))).toMatchObject({
      tipo: 'GASTO',
      cuenta_id: 'c1',
      monto: '1010.00',
      categoria_id: 'k1',
    })
  })

  it('A1: monto inválido se valida sin llamar a la API', async () => {
    const fetchMock = mockApi(CON_SESION)
    renderApp('/movimientos/nuevo')
    fireEvent.click(await screen.findByRole('button', { name: 'Registrar ingreso' }))
    fireEvent.change(screen.getByLabelText('Monto'), { target: { value: '0' } })
    fireEvent.click(screen.getAllByRole('button', { name: 'Registrar ingreso' })[1])
    expect(await screen.findByText(/El monto ingresado no es válido/)).toBeInTheDocument()
    expect(fetchMock.mock.calls.some(([u, i]) => u === '/api/movimientos' && i?.method === 'POST')).toBe(false)
  })

  it('fecha anterior a hoy pide confirmación explícita', async () => {
    mockApi(CON_SESION)
    renderApp('/movimientos/nuevo')
    fireEvent.click(await screen.findByRole('button', { name: 'Registrar ingreso' }))
    fireEvent.change(screen.getByLabelText('Fecha'), { target: { value: '2020-01-01' } })
    expect(screen.getByLabelText(/Confirmo que quiero registrar/)).toBeInTheDocument()
  })

  it('sin cuentas invita a crear una', async () => {
    mockApi({ ...CON_SESION, 'GET /cuentas': { status: 200, body: [] } })
    renderApp('/movimientos/nuevo')
    expect(await screen.findByRole('link', { name: 'Crear una cuenta' })).toBeInTheDocument()
  })
})

describe('Histórico (CU-11) y edición (CU-14)', () => {
  it('muestra los movimientos', async () => {
    mockApi({
      ...CON_SESION,
      'GET /movimientos': { status: 200, body: { items: [MOV], total: 1, limite: 25, desplazamiento: 0, mensaje: null } },
    })
    renderApp('/historico')
    const fila = (await screen.findByText('Supermercado')).closest('tr')!
    expect(within(fila).getByText('Alimentación')).toBeInTheDocument()
    expect(within(fila).getByText(/300,00/)).toBeInTheDocument()
  })

  it('A1: sin resultados muestra el mensaje y permite limpiar filtros', async () => {
    const msg = 'No se encontraron movimientos que coincidan con los criterios de búsqueda seleccionados.'
    const fetchMock = mockApi({
      ...CON_SESION,
      'GET /movimientos': { status: 200, body: { items: [], total: 0, limite: 25, desplazamiento: 0, mensaje: msg } },
    })
    renderApp('/historico')
    fireEvent.change(await screen.findByLabelText('Tipo'), { target: { value: 'INGRESO' } })
    fireEvent.click(screen.getByRole('button', { name: 'Buscar' }))
    expect(await screen.findByText(msg)).toBeInTheDocument()
    expect(fetchMock.mock.calls.some(([u]) => String(u).includes('tipo=INGRESO'))).toBe(true)
    fireEvent.click(screen.getByRole('button', { name: 'Limpiar filtros' }))
    expect(screen.getByLabelText('Tipo')).toHaveValue('')
  })

  it('editar envía solo los campos cambiados', async () => {
    const fetchMock = mockApi({
      ...CON_SESION,
      'GET /movimientos': { status: 200, body: { items: [MOV], total: 1, limite: 25, desplazamiento: 0, mensaje: null } },
      'PATCH /movimientos/m1': {
        status: 200,
        body: { mensaje: 'El movimiento fue actualizado exitosamente.', movimiento: { ...MOV, monto: '350.00' } },
      },
    })
    renderApp('/historico')
    fireEvent.click(await screen.findByRole('button', { name: 'Editar' }))
    const form = screen.getByRole('form', { name: 'Editar movimiento' })
    fireEvent.change(within(form).getByLabelText('Monto'), { target: { value: '350' } })
    fireEvent.click(within(form).getByRole('button', { name: 'Guardar cambios' }))
    expect(await screen.findByText('El movimiento fue actualizado exitosamente.')).toBeInTheDocument()
    const llamada = fetchMock.mock.calls.find(([, i]) => i?.method === 'PATCH')
    expect(JSON.parse(String(llamada?.[1]?.body))).toEqual({ monto: '350' })
  })
})

describe('Balances (CU-10)', () => {
  it('muestra totales por moneda y por cuenta', async () => {
    mockApi({
      ...CON_SESION,
      'GET /balances': {
        status: 200,
        body: {
          por_moneda: [
            { moneda: 'ARS', saldo: '500.00' },
            { moneda: 'USD', saldo: '-12.99' },
          ],
          por_cuenta: [
            { cuenta_id: 'c1', alias: 'Caja', tipo: 'CAJA_AHORRO', es_principal: true, saldos: [{ moneda: 'ARS', saldo: '1000.00' }] },
          ],
        },
      },
    })
    renderApp('/balances')
    const total = await screen.findByRole('region', { name: 'Balance total consolidado' })
    expect(within(total).getByText(/500,00/)).toBeInTheDocument()
    expect(within(total).getByText(/12,99/)).toBeInTheDocument()
    expect(screen.getByRole('region', { name: 'Balance por cuenta' })).toHaveTextContent('Caja')
  })

  it('sin cuentas muestra balance en cero', async () => {
    mockApi({ ...CON_SESION, 'GET /balances': { status: 200, body: { por_moneda: [], por_cuenta: [] } } })
    renderApp('/balances')
    expect(await screen.findByText(/Todavía no tenés cuentas/)).toBeInTheDocument()
    expect(screen.getByText(/0,00/)).toBeInTheDocument()
  })

  it('A1: error de consulta', async () => {
    mockApi({ ...CON_SESION, 'GET /balances': { status: 500, body: {} } })
    renderApp('/balances')
    expect(await screen.findByText(/No fue posible obtener la información de balance/)).toBeInTheDocument()
  })
})

describe('Cuentas', () => {
  it('lista y crea cuentas', async () => {
    const fetchMock = mockApi({
      ...CON_SESION,
      'POST /cuentas': { status: 201, body: { mensaje: 'La cuenta fue creada exitosamente.', cuenta: {} } },
    })
    renderApp('/cuentas')
    expect(await screen.findByText('Visa')).toBeInTheDocument()
    fireEvent.change(screen.getByLabelText('Alias'), { target: { value: 'Ahorro' } })
    fireEvent.change(screen.getByLabelText('Moneda'), { target: { value: 'USD' } })
    fireEvent.click(screen.getByRole('button', { name: 'Crear cuenta' }))
    expect(await screen.findByText('La cuenta fue creada exitosamente.')).toBeInTheDocument()
    const llamada = fetchMock.mock.calls.find(([u, i]) => u === '/api/cuentas' && i?.method === 'POST')
    expect(JSON.parse(String(llamada?.[1]?.body))).toMatchObject({ alias: 'Ahorro', moneda: 'USD', tipo: 'CAJA_AHORRO' })
  })
})
