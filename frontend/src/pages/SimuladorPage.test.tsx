import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, screen, waitFor, within } from '@testing-library/react'
import { ALERTA, CON_SESION, mockApi, renderApp } from '../test/utils.tsx'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  localStorage.clear()
})

const MESES = ['2026-12', '2027-01', '2027-02', '2027-03', '2027-04', '2027-05', '2027-06']

const RESULTADO = {
  moneda: 'ARS',
  saldo_actual: '1250000.00',
  mes_referencia: '2027-01',
  saldo_base_referencia: '1250000.00',
  saldo_proyectado: '1178900.00',
  variacion: '-71100.00',
  variacion_pct: '-5.69',
  total: '-71100.00',
  riesgo: 'BAJO',
  mensaje_riesgo: 'Esta compra es segura. Tu flujo de caja permanecerá saludable.',
  escenario: { saldo_minimo: '1178900.00', fecha_minimo: '2027-01-15', saldo_final: '1300000.00', fecha_quiebre: null, riesgo: 'BAJO' },
  base: { saldo_minimo: '1250000.00', fecha_minimo: '2026-12-01', saldo_final: '1371100.00', fecha_quiebre: null, riesgo: 'BAJO' },
  meses: MESES.map((mes, i) => ({
    mes,
    saldo_base: String(1250000 + i * 20000),
    saldo_escenario: String(1250000 + i * 20000 - (i ? 71100 : 0)),
    diferencia: i ? '-71100.00' : '0.00',
    movimientos: i === 1 ? '-71100.00' : '0.00',
  })),
  serie: Array.from({ length: 60 }, (_, i) => {
    const d = new Date(Date.UTC(2026, 11, 2 + i))
    const v = 1250000 + i * 1000
    return {
      fecha: d.toISOString().slice(0, 10),
      base: String(v),
      escenario: String(i > 44 ? v - 71100 : v),
      inferior: String(v - 9000),
      superior: String(v + 9000),
    }
  }),
  considerados: 1,
  fuera_de_horizonte: 0,
  horizonte_hasta: '2027-06-30',
  parcial: false,
  mensaje: null,
  avisos: [],
  aviso: 'La simulación no registra movimientos reales ni modifica tus saldos.',
}

const ESCENARIO = {
  id: 'e1',
  nombre: 'MacBook Pro',
  descripcion: null,
  moneda: 'ARS',
  estado: 'EJECUTADO',
  fecha_creacion: '2026-12-01T12:00:00-03:00',
  fecha_ejecucion: '2026-12-01T12:00:00-03:00',
  resultado: {
    saldo_proyectado: '1178900.00',
    variacion: '-71100.00',
    variacion_pct: '-5.69',
    saldo_minimo: '1178900.00',
    fecha_minimo: '2027-01-15',
    fecha_quiebre: null,
    riesgo: 'BAJO',
    total: '-71100.00',
    mes_referencia: '2027-01',
  },
  movimientos: [
    { id: 'm1', fecha: '2027-01-15', descripcion: 'MacBook Pro', monto: '71100.00', tipo: 'EGRESO', es_modificacion: false, categoria_id: null },
  ],
}

function llenar(campo: string, valor: string) {
  fireEvent.change(screen.getByLabelText(campo), { target: { value: valor } })
}

describe('Simulador de gastos (CU-07 · H0014)', () => {
  it('simula un gasto y muestra saldo, variación, riesgo e impacto mensual', async () => {
    const fetchMock = mockApi({
      ...CON_SESION,
      'POST /simulaciones': { status: 201, body: { escenario: ESCENARIO, resultado: RESULTADO } },
    })
    renderApp('/simulador')
    expect(await screen.findByRole('heading', { name: /Simulador de gastos/, level: 2 })).toBeInTheDocument()
    await screen.findByRole('option', { name: 'Alimentación' })
    llenar('Nombre del gasto', 'MacBook Pro')
    llenar('Monto', '71100')
    fireEvent.change(screen.getByLabelText(/Categoría/), { target: { value: 'k1' } })
    llenar('Fecha estimada', '2099-01-15')
    fireEvent.click(screen.getByRole('button', { name: 'Simular gasto' }))

    const resultado = await screen.findByRole('region', { name: 'Resultado de la simulación' })
    expect(within(resultado).getByRole('article', { name: 'Saldo proyectado' })).toHaveTextContent(/1\.178\.900/)
    expect(within(resultado).getByRole('article', { name: 'Variación' })).toHaveTextContent('-5,7%')
    expect(within(resultado).getByRole('article', { name: 'Evaluación de riesgo' })).toHaveTextContent(
      'Esta compra es segura. Tu flujo de caja permanecerá saludable.',
    )
    expect(screen.getByRole('img', { name: 'Proyección base y escenario simulado' })).toBeInTheDocument()
    expect(screen.getByRole('region', { name: 'Impacto mensual' })).toHaveTextContent('2027-06')
    expect(screen.getByText(RESULTADO.aviso)).toBeInTheDocument()

    const post = fetchMock.mock.calls.find(([u, i]) => u === '/api/simulaciones' && i?.method === 'POST')
    expect(JSON.parse(String(post?.[1]?.body))).toEqual({
      nombre: 'MacBook Pro',
      monto: '71100',
      moneda: 'ARS',
      fecha: '2099-01-15',
      tipo: 'EGRESO',
      categoria_id: 'k1',
      cuotas: 1,
    })
  })

  it('CU-07 A1: valida monto y fecha antes de enviar', async () => {
    const fetchMock = mockApi(CON_SESION)
    renderApp('/simulador')
    await screen.findByRole('button', { name: 'Simular gasto' })
    llenar('Monto', '0')
    fireEvent.click(screen.getByRole('button', { name: 'Simular gasto' }))
    expect(
      await screen.findByText('Los datos ingresados no son válidos. Verifique el monto y la fecha estimada.'),
    ).toBeInTheDocument()
    llenar('Monto', '100')
    llenar('Fecha estimada', '2020-01-01')
    fireEvent.click(screen.getByRole('button', { name: 'Simular gasto' }))
    expect(fetchMock.mock.calls.some(([u]) => u === '/api/simulaciones')).toBe(false)
  })

  it('CU-07 A2: muestra el mensaje de error de procesamiento', async () => {
    const msg = 'No fue posible procesar la simulación en este momento. Por favor intente nuevamente.'
    mockApi({ ...CON_SESION, 'POST /simulaciones': { status: 503, body: { codigo: 'SIMULACION_NO_DISPONIBLE', mensaje: msg } } })
    renderApp('/simulador')
    await screen.findByRole('button', { name: 'Simular gasto' })
    llenar('Monto', '100')
    llenar('Fecha estimada', '2099-01-15')
    fireEvent.click(screen.getByRole('button', { name: 'Simular gasto' }))
    expect(await screen.findByText(msg)).toBeInTheDocument()
  })

  it('sin cuentas (solo tarjeta) pide agregar una cuenta', async () => {
    mockApi({
      ...CON_SESION,
      'GET /cuentas': { status: 200, body: CON_SESION['GET /cuentas'].body.filter((c) => c.tipo === 'TARJETA_CREDITO') },
    })
    renderApp('/simulador')
    expect(await screen.findByText(/Para simular necesitás al menos una cuenta/)).toBeInTheDocument()
  })

  it('cambiar un compromiso recurrente crea y ejecuta un escenario', async () => {
    const fetchMock = mockApi({
      ...CON_SESION,
      'POST /escenarios': (body) => ({ status: 201, body: { ...ESCENARIO, id: 'e2', ...(body as object), estado: 'BORRADOR' } }),
      'POST /escenarios/e2/ejecutar': {
        status: 200,
        body: { ...ESCENARIO, id: 'e2', nombre: 'Sin alquiler', calculo: { ...RESULTADO, variacion: '280000.00' } },
      },
    })
    renderApp('/simulador')
    const card = await screen.findByRole('region', { name: 'Compromiso recurrente' })
    fireEvent.change(within(card).getByLabelText('Compromiso'), { target: { value: 'alquiler' } })
    fireEvent.change(within(card).getByLabelText(/Nuevo monto mensual/), { target: { value: '0' } })
    fireEvent.click(within(card).getByRole('button', { name: 'Simular cambio' }))
    await screen.findByRole('region', { name: 'Resultado de la simulación' })
    const post = fetchMock.mock.calls.find(([u, i]) => u === '/api/escenarios' && i?.method === 'POST')
    expect(JSON.parse(String(post?.[1]?.body))).toMatchObject({
      moneda: 'ARS',
      movimientos: [],
      modificaciones: [{ recurrente: 'alquiler', nuevo_monto: '0' }],
      nombre: 'Sin alquiler',
    })
  })
})

describe('Comparación de escenarios (H0015)', () => {
  it('compara contra la base y marca el recomendado', async () => {
    const fetchMock = mockApi({
      ...CON_SESION,
      'GET /escenarios': { status: 200, body: { items: [ESCENARIO, { ...ESCENARIO, id: 'e2', nombre: 'Heladera' }] } },
      'GET /escenarios/comparacion': {
        status: 200,
        body: {
          moneda: 'ARS',
          base: RESULTADO.base,
          base_meses: [],
          escenarios: [
            { id: 'e1', nombre: 'MacBook Pro', estado: 'EJECUTADO', metricas: RESULTADO.escenario, diferencia_minimo: '-71100.00', diferencia_final: '-71100.00', total: '-71100.00', meses: [], recomendado: true },
            { id: 'e2', nombre: 'Heladera', estado: 'EJECUTADO', metricas: { ...RESULTADO.escenario, saldo_minimo: '-5000.00', riesgo: 'ALTO' }, diferencia_minimo: '-1255000.00', diferencia_final: '-1255000.00', total: '-1255000.00', meses: [], recomendado: false },
          ],
          recomendado_id: 'e1',
          mensaje: 'Te recomendamos «MacBook Pro»: es el escenario con mayor saldo mínimo proyectado ($ 1.178.900,00).',
          aviso: RESULTADO.aviso,
        },
      },
    })
    renderApp('/simulador')
    fireEvent.click(await screen.findByRole('checkbox', { name: 'Seleccionar MacBook Pro' }))
    fireEvent.click(screen.getByRole('checkbox', { name: 'Seleccionar Heladera' }))
    fireEvent.click(screen.getByRole('button', { name: 'Comparar (2)' }))
    const tabla = await screen.findByRole('region', { name: 'Comparación de escenarios' })
    expect(within(tabla).getByText(/Te recomendamos «MacBook Pro»/)).toBeInTheDocument()
    const fila = within(tabla).getByText('Recomendado').closest('tr')!
    expect(fila).toHaveTextContent('MacBook Pro')
    expect(within(tabla).getByText('Proyección base')).toBeInTheDocument()
    expect(within(tabla).getByText('Riesgo alto')).toBeInTheDocument()
    expect(
      fetchMock.mock.calls.some(([u]) => u === '/api/escenarios/comparacion?moneda=ARS&ids=e1&ids=e2'),
    ).toBe(true)
  })

  it('eliminar pide confirmación en el mismo botón', async () => {
    const fetchMock = mockApi({
      ...CON_SESION,
      'GET /escenarios': { status: 200, body: { items: [ESCENARIO] } },
      'DELETE /escenarios/e1': { status: 200, body: { mensaje: 'El escenario fue eliminado.' } },
    })
    renderApp('/simulador')
    fireEvent.click(await screen.findByRole('button', { name: 'Eliminar MacBook Pro' }))
    expect(fetchMock.mock.calls.some(([, i]) => i?.method === 'DELETE')).toBe(false)
    fireEvent.click(screen.getByRole('button', { name: 'Confirmar eliminar MacBook Pro' }))
    await waitFor(() =>
      expect(fetchMock.mock.calls.some(([u, i]) => u === '/api/escenarios/e1' && i?.method === 'DELETE')).toBe(true),
    )
  })
})

describe('Accesos al simulador', () => {
  it('el dashboard y el centro de alertas llevan al simulador', async () => {
    mockApi({
      ...CON_SESION,
      'GET /alertas': { status: 200, body: { items: [ALERTA], vigentes: 1, no_leidas: 1, nivel_riesgo: 'ALTO' } },
    })
    renderApp('/')
    const dash = await screen.findByRole('link', { name: /Simular gasto futuro/ })
    expect(dash).toHaveAttribute('href', '/simulador')
    cleanup()
    renderApp('/alertas')
    const ver = await screen.findByRole('link', { name: /Ver simulador/ })
    expect(ver).toHaveAttribute('href', '/simulador')
  })
})
