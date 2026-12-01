import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, screen, within } from '@testing-library/react'
import { CON_SESION, MOV, mockApi, renderApp } from '../test/utils.tsx'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  localStorage.clear()
})

const SIN_SESION = { 'POST /auth/refresh': { status: 401, body: {} } }

describe('Recuperar contraseña (CU-16)', () => {
  it('pide el enlace y muestra el mensaje genérico', async () => {
    const msg = 'Si el correo está registrado, te enviamos un enlace.'
    const fetchMock = mockApi({ ...SIN_SESION, 'POST /auth/recuperar': { status: 202, body: { mensaje: msg } } })
    renderApp('/recuperar')
    fireEvent.change(await screen.findByLabelText('Correo electrónico'), { target: { value: 'ana@example.com' } })
    fireEvent.click(screen.getByRole('button', { name: 'Enviar enlace' }))
    expect(await screen.findByText(msg)).toBeInTheDocument()
    expect(fetchMock.mock.calls.some(([u]) => u === '/api/auth/recuperar')).toBe(true)
  })

  it('restablece y vuelve al login con el mensaje', async () => {
    const msg = 'Tu contraseña fue actualizada. Ya podés iniciar sesión.'
    const fetchMock = mockApi({ ...SIN_SESION, 'POST /auth/recuperar/confirmar': { status: 200, body: { mensaje: msg } } })
    renderApp('/restablecer?token=abc')
    fireEvent.change(await screen.findByLabelText('Nueva contraseña'), { target: { value: 'NuevaClave9' } })
    fireEvent.change(screen.getByLabelText('Confirmación de contraseña'), { target: { value: 'NuevaClave9' } })
    fireEvent.click(screen.getByRole('button', { name: 'Guardar contraseña' }))
    expect(await screen.findByText(msg)).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Gestioná tu salud financiera' })).toBeInTheDocument()
    const llamada = fetchMock.mock.calls.find(([u]) => u === '/api/auth/recuperar/confirmar')
    expect(JSON.parse(String(llamada?.[1]?.body))).toMatchObject({ token: 'abc', password: 'NuevaClave9' })
  })

  it('valida la política sin llamar a la API', async () => {
    const fetchMock = mockApi(SIN_SESION)
    renderApp('/restablecer?token=abc')
    fireEvent.change(await screen.findByLabelText('Nueva contraseña'), { target: { value: 'debil' } })
    fireEvent.change(screen.getByLabelText('Confirmación de contraseña'), { target: { value: 'debil' } })
    fireEvent.click(screen.getByRole('button', { name: 'Guardar contraseña' }))
    expect(await screen.findByText(/al menos 8 caracteres/)).toBeInTheDocument()
    expect(fetchMock.mock.calls.some(([u]) => u === '/api/auth/recuperar/confirmar')).toBe(false)
  })
})

describe('Estructura de la app (prototipo)', () => {
  it('barra lateral con Simulador y Alertas marcados como próximos', async () => {
    mockApi(CON_SESION)
    renderApp('/')
    const nav = await screen.findByRole('complementary', { name: 'Navegación principal' })
    expect(within(nav).getByRole('link', { name: /Dashboard/ })).toBeInTheDocument()
    expect(within(nav).getByRole('link', { name: /Movimientos/ })).toBeInTheDocument()
    expect(within(nav).getByText('Simulador').closest('[aria-disabled]')).toHaveAttribute('aria-disabled', 'true')
    expect(within(nav).getByText('Alertas').closest('[aria-disabled]')).toHaveAttribute('aria-disabled', 'true')
  })

  it('el selector de moneda cambia el resumen pedido', async () => {
    const fetchMock = mockApi(CON_SESION)
    renderApp('/')
    fireEvent.change(await screen.findByLabelText('Moneda'), { target: { value: 'USD' } })
    await screen.findByText(/USD disponibles/)
    expect(fetchMock.mock.calls.some(([u]) => u === '/api/resumen?moneda=USD')).toBe(true)
  })

  it('el buscador de la barra lleva a Movimientos con la búsqueda', async () => {
    const fetchMock = mockApi(CON_SESION)
    renderApp('/')
    const buscador = await screen.findByLabelText('Buscar movimiento')
    fireEvent.change(buscador, { target: { value: 'super' } })
    fireEvent.submit(buscador)
    expect(await screen.findByRole('heading', { name: 'Movimientos financieros' })).toBeInTheDocument()
    await screen.findByText(/Búsqueda: super/)
    expect(fetchMock.mock.calls.some(([u]) => String(u).includes('q=super'))).toBe(true)
  })
})

describe('Dashboard (CU-10 / CU-08)', () => {
  it('muestra KPIs, gráficos, cuentas y movimientos recientes', async () => {
    mockApi(CON_SESION)
    renderApp('/')
    const saldo = await screen.findByRole('article', { name: 'Saldo actual' })
    expect(await within(saldo).findByText(/1\.901\.408,00/)).toBeInTheDocument()
    expect(screen.getByRole('img', { name: 'Evolución del saldo' })).toBeInTheDocument()
    expect(screen.getByRole('img', { name: 'Gastos por categoría' })).toBeInTheDocument()
    expect(screen.getByRole('region', { name: 'Saldo por cuenta' })).toHaveTextContent('Visa')
    expect(screen.getByRole('region', { name: 'Movimientos recientes' })).toHaveTextContent('Supermercado')
  })

  it('aviso parcial: si falla el resumen, las cuentas igual se muestran', async () => {
    mockApi({ ...CON_SESION, 'GET /resumen': { status: 500, body: {} } })
    renderApp('/')
    expect((await screen.findAllByText(/No fue posible obtener la información de balance/)).length).toBeGreaterThan(0)
    expect(await screen.findByText('Visa')).toBeInTheDocument()
  })

  it('registrar un movimiento desde el panel lateral muestra la advertencia (CU-03 A2)', async () => {
    mockApi({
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
    renderApp('/')
    fireEvent.click(await screen.findByRole('button', { name: 'Registrar movimiento' }))
    const panel = await screen.findByRole('dialog', { name: 'Registrar movimiento' })
    fireEvent.change(within(panel).getByLabelText('Monto'), { target: { value: '1010' } })
    fireEvent.click(within(panel).getByRole('button', { name: 'Registrar gasto' }))
    expect(await screen.findByText('El gasto fue registrado exitosamente.')).toBeInTheDocument()
    expect(screen.getByText(/saldo insuficiente/)).toBeInTheDocument()
  })
})

describe('Movimientos (CU-11 / CU-14)', () => {
  it('lista con KPIs del filtro y chip de categoría', async () => {
    mockApi(CON_SESION)
    renderApp('/movimientos')
    const fila = (await screen.findByText('Supermercado')).closest('tr')!
    expect(within(fila).getByText('Alimentación')).toBeInTheDocument()
    expect(within(fila).getByText(/300,00/)).toBeInTheDocument()
    expect(screen.getByRole('article', { name: 'Gastos' })).toHaveTextContent('300,00')
  })

  it('A1: sin resultados permite limpiar los filtros', async () => {
    const msg = 'No se encontraron movimientos que coincidan con los criterios de búsqueda seleccionados.'
    const fetchMock = mockApi({
      ...CON_SESION,
      'GET /movimientos': {
        status: 200,
        body: { items: [], total: 0, limite: 20, desplazamiento: 0, totales: [], mensaje: msg },
      },
    })
    renderApp('/movimientos')
    fireEvent.change(await screen.findByLabelText('Tipo'), { target: { value: 'INGRESO' } })
    expect(await screen.findByText(msg)).toBeInTheDocument()
    expect(fetchMock.mock.calls.some(([u]) => String(u).includes('tipo=INGRESO'))).toBe(true)
    fireEvent.click(screen.getByRole('button', { name: 'Limpiar filtros' }))
    expect(screen.getByLabelText('Tipo')).toHaveValue('')
  })

  it('editar envía solo los campos cambiados', async () => {
    const fetchMock = mockApi({
      ...CON_SESION,
      'PATCH /movimientos/m1': {
        status: 200,
        body: { mensaje: 'El movimiento fue actualizado exitosamente.', movimiento: { ...MOV, monto: '350.00' } },
      },
    })
    renderApp('/movimientos')
    fireEvent.click(await screen.findByRole('button', { name: 'Editar' }))
    const panel = await screen.findByRole('dialog', { name: 'Editar movimiento' })
    fireEvent.change(within(panel).getByLabelText('Monto'), { target: { value: '350' } })
    fireEvent.click(within(panel).getByRole('button', { name: 'Guardar cambios' }))
    expect(await screen.findByText('El movimiento fue actualizado exitosamente.')).toBeInTheDocument()
    const llamada = fetchMock.mock.calls.find(([, i]) => i?.method === 'PATCH')
    expect(JSON.parse(String(llamada?.[1]?.body))).toEqual({ monto: '350' })
  })

  it('alta: monto inválido se valida sin llamar a la API', async () => {
    const fetchMock = mockApi(CON_SESION)
    renderApp('/movimientos')
    fireEvent.click(await screen.findByRole('button', { name: 'Nuevo movimiento' }))
    const panel = await screen.findByRole('dialog', { name: 'Nuevo movimiento' })
    fireEvent.change(within(panel).getByLabelText('Monto'), { target: { value: '0' } })
    fireEvent.click(within(panel).getByRole('button', { name: 'Registrar gasto' }))
    expect(await within(panel).findByText(/El monto ingresado no es válido/)).toBeInTheDocument()
    expect(fetchMock.mock.calls.some(([u, i]) => u === '/api/movimientos' && i?.method === 'POST')).toBe(false)
  })

  it('alta con fecha anterior a hoy pide confirmación', async () => {
    mockApi(CON_SESION)
    renderApp('/movimientos')
    fireEvent.click(await screen.findByRole('button', { name: 'Nuevo movimiento' }))
    const panel = await screen.findByRole('dialog', { name: 'Nuevo movimiento' })
    fireEvent.change(within(panel).getByLabelText('Fecha'), { target: { value: '2020-01-01' } })
    expect(within(panel).getByLabelText(/Confirmo que quiero registrar/)).toBeInTheDocument()
  })
})

describe('Configuración (CU-17 / CU-18 / cuentas)', () => {
  it('actualiza el nombre del perfil', async () => {
    mockApi({
      ...CON_SESION,
      'PATCH /me': {
        status: 200,
        body: { mensaje: 'Tus datos fueron actualizados.', usuario: { id: 'u1', nombre: 'Ana María', email: 'ana@example.com', rol: 'USUARIO', ultimo_login: null } },
      },
    })
    renderApp('/configuracion')
    fireEvent.change(await screen.findByLabelText('Nombre'), { target: { value: 'Ana María' } })
    fireEvent.click(screen.getByRole('button', { name: 'Guardar cambios' }))
    expect(await screen.findByText('Tus datos fueron actualizados.')).toBeInTheDocument()
  })

  it('cambia la contraseña', async () => {
    const fetchMock = mockApi({
      ...CON_SESION,
      'POST /auth/password': { status: 200, body: { mensaje: 'Tu contraseña fue actualizada.' } },
    })
    renderApp('/configuracion?tab=seguridad')
    fireEvent.change(await screen.findByLabelText('Contraseña actual'), { target: { value: 'Segura123' } })
    fireEvent.change(screen.getByLabelText('Nueva contraseña'), { target: { value: 'NuevaClave9' } })
    fireEvent.change(screen.getByLabelText('Confirmación de la nueva contraseña'), { target: { value: 'NuevaClave9' } })
    fireEvent.click(screen.getByRole('button', { name: 'Actualizar contraseña' }))
    expect(await screen.findByText('Tu contraseña fue actualizada.')).toBeInTheDocument()
    const llamada = fetchMock.mock.calls.find(([u]) => u === '/api/auth/password')
    expect(JSON.parse(String(llamada?.[1]?.body))).toEqual({ actual: 'Segura123', nueva: 'NuevaClave9', confirmacion: 'NuevaClave9' })
  })

  it('crea una cuenta desde el panel lateral', async () => {
    const fetchMock = mockApi({
      ...CON_SESION,
      'POST /cuentas': { status: 201, body: { mensaje: 'La cuenta fue creada exitosamente.', cuenta: {} } },
    })
    renderApp('/configuracion?tab=cuentas')
    expect(await screen.findByText('Visa')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Nueva cuenta' }))
    const panel = await screen.findByRole('dialog', { name: 'Nueva cuenta' })
    fireEvent.change(within(panel).getByLabelText('Alias'), { target: { value: 'Ahorro' } })
    fireEvent.change(within(panel).getByLabelText('Moneda'), { target: { value: 'USD' } })
    fireEvent.click(within(panel).getByRole('button', { name: 'Crear cuenta' }))
    expect(await screen.findByText('La cuenta fue creada exitosamente.')).toBeInTheDocument()
    const llamada = fetchMock.mock.calls.find(([u, i]) => u === '/api/cuentas' && i?.method === 'POST')
    expect(JSON.parse(String(llamada?.[1]?.body))).toMatchObject({ alias: 'Ahorro', moneda: 'USD', tipo: 'CAJA_AHORRO' })
  })
})

describe('Importar movimientos (CU-19)', () => {
  const VISTA = {
    columnas: { fecha: 'Fecha', descripcion: 'Descripción', monto: 'Monto' },
    total: 3,
    validas: 1,
    con_error: 1,
    duplicadas: 1,
    filas: [
      { numero: 2, estado: 'VALIDA', fecha: '2026-11-05', tipo: 'GASTO', monto: '1234.56', moneda: 'ARS', descripcion: 'Supermercado', cuenta_alias: 'Caja', categoria_nombre: 'Otros', errores: [], avisos: [] },
      { numero: 3, estado: 'DUPLICADO', fecha: '2026-11-06', tipo: 'INGRESO', monto: '100.00', moneda: 'ARS', descripcion: 'Sueldo', cuenta_alias: 'Caja', categoria_nombre: null, errores: [], avisos: ['Ya existe un movimiento igual en la cuenta.'] },
      { numero: 4, estado: 'ERROR', fecha: null, tipo: null, monto: null, moneda: 'ARS', descripcion: 'Mala', cuenta_alias: 'Caja', categoria_nombre: null, errores: ['Fecha inválida: «32/13/2026».'], avisos: [] },
    ],
  }

  it('vista previa, selección por defecto e importación con opción de deshacer', async () => {
    const fetchMock = mockApi({
      ...CON_SESION,
      'POST /movimientos/importar/previsualizar': { status: 200, body: VISTA },
      'POST /movimientos/importar': {
        status: 201,
        body: { mensaje: 'Se importaron 2 movimientos. Los saldos ya están actualizados.', lote: 'L1', cantidad: 2 },
      },
      'DELETE /importaciones/L1': { status: 200, body: { mensaje: 'Se deshizo la importación.' } },
    })
    renderApp('/movimientos')
    fireEvent.click(await screen.findByRole('button', { name: 'Importar' }))
    const panel = await screen.findByRole('dialog', { name: 'Importar movimientos' })
    const archivo = new File(['Fecha;Monto\n05/11/2026;-1\n'], 'extracto.csv', { type: 'text/csv' })
    fireEvent.change(within(panel).getByLabelText('Archivo a importar'), { target: { files: [archivo] } })
    expect(within(panel).getByText('extracto.csv')).toBeInTheDocument()
    fireEvent.click(within(panel).getByRole('button', { name: 'Ver vista previa' }))

    // Válidas tildadas; duplicados destildados; errores deshabilitados.
    expect(await within(panel).findByText('Supermercado')).toBeInTheDocument()
    expect(within(panel).getByLabelText('Elegir fila 2')).toBeChecked()
    expect(within(panel).getByLabelText('Elegir fila 3')).not.toBeChecked()
    expect(within(panel).getByLabelText('Elegir fila 4')).toBeDisabled()
    expect(within(panel).getByText('Fecha inválida: «32/13/2026».')).toBeInTheDocument()

    fireEvent.click(within(panel).getByLabelText('Elegir fila 3'))
    fireEvent.click(within(panel).getByRole('button', { name: 'Importar 2 movimientos' }))
    expect(await within(panel).findByText(/Se importaron 2 movimientos/)).toBeInTheDocument()

    const llamada = fetchMock.mock.calls.find(([u]) => u === '/api/movimientos/importar')
    const form = llamada?.[1]?.body as FormData
    expect(form.get('filas')).toBe('2,3')
    expect(form.get('cuenta_id')).toBe('c1')
    expect((form.get('archivo') as File).name).toBe('extracto.csv')

    fireEvent.click(within(panel).getByRole('button', { name: 'Deshacer importación' }))
    expect(await within(panel).findByText('Se deshizo la importación.')).toBeInTheDocument()
  })

  it('muestra el error del archivo (columnas faltantes)', async () => {
    const msg = 'No encontramos las columnas obligatorias: Fecha y Monto (o Débito/Crédito).'
    mockApi({ ...CON_SESION, 'POST /movimientos/importar/previsualizar': { status: 422, body: { mensaje: msg } } })
    renderApp('/movimientos')
    fireEvent.click(await screen.findByRole('button', { name: 'Importar' }))
    const panel = await screen.findByRole('dialog', { name: 'Importar movimientos' })
    fireEvent.change(within(panel).getByLabelText('Archivo a importar'), {
      target: { files: [new File(['x'], 'malo.csv')] },
    })
    fireEvent.click(within(panel).getByRole('button', { name: 'Ver vista previa' }))
    expect(await within(panel).findByText(msg)).toBeInTheDocument()
  })
})

describe('Categorización automática (CU-05)', () => {
  it('la tabla muestra cómo se categorizó cada gasto y el KPI de automáticas', async () => {
    mockApi(CON_SESION)
    renderApp('/movimientos')
    const fila = (await screen.findByText('Supermercado')).closest('tr')!
    expect(within(fila).getByText('Automática 87%')).toBeInTheDocument()
    expect(await screen.findByRole('article', { name: 'Categorías automáticas' })).toHaveTextContent('60%')
  })

  it('el alta usa "Automática" por defecto y muestra la sugerencia en vivo', async () => {
    const fetchMock = mockApi({
      ...CON_SESION,
      'POST /movimientos': {
        status: 201,
        body: { mensaje: 'El gasto fue registrado exitosamente.', advertencia: null, saldo_resultante: '0', movimiento: MOV },
      },
    })
    renderApp('/movimientos')
    fireEvent.click(await screen.findByRole('button', { name: 'Nuevo movimiento' }))
    const panel = await screen.findByRole('dialog', { name: 'Nuevo movimiento' })
    expect(within(panel).getByLabelText(/Tipo de gasto/)).toHaveValue('__auto')
    fireEvent.change(within(panel).getByLabelText('Descripción'), { target: { value: 'COMPRA COTO' } })
    expect(await within(panel).findByText('Alimentación', { selector: 'strong' })).toBeInTheDocument()
    fireEvent.change(within(panel).getByLabelText('Monto'), { target: { value: '100' } })
    fireEvent.click(within(panel).getByRole('button', { name: 'Registrar gasto' }))
    await screen.findByText('El gasto fue registrado exitosamente.')
    const alta = fetchMock.mock.calls.find(([u, i]) => u === '/api/movimientos' && i?.method === 'POST')
    expect(JSON.parse(String(alta?.[1]?.body)).categoria_id).toBeUndefined()
  })

  it('al corregir una categoría automática ofrece crear una regla', async () => {
    const fetchMock = mockApi({
      ...CON_SESION,
      'PATCH /movimientos/m1': {
        status: 200,
        body: { mensaje: 'El movimiento fue actualizado exitosamente.', movimiento: MOV },
      },
      'POST /reglas': { status: 201, body: { mensaje: 'La regla fue creada.', regla: {} } },
    })
    renderApp('/movimientos')
    fireEvent.click(await screen.findByRole('button', { name: 'Editar' }))
    const panel = await screen.findByRole('dialog', { name: 'Editar movimiento' })
    fireEvent.change(within(panel).getByLabelText(/Tipo de gasto/), { target: { value: 'k7' } })
    fireEvent.click(within(panel).getByLabelText(/Crear una regla/))
    fireEvent.click(within(panel).getByRole('button', { name: 'Guardar cambios' }))
    expect(await screen.findByText(/La regla fue creada/)).toBeInTheDocument()
    const regla = fetchMock.mock.calls.find(([u]) => u === '/api/reglas')
    expect(JSON.parse(String(regla?.[1]?.body))).toMatchObject({
      categoria_id: 'k7',
      condiciones: { palabras: ['supermercado'], coincidir: 'alguna' },
    })
  })

  it('configuración muestra métricas, crea reglas y recategoriza', async () => {
    const fetchMock = mockApi({
      ...CON_SESION,
      'POST /reglas': { status: 201, body: { mensaje: 'La regla fue creada. Se aplica a los próximos gastos.', regla: {} } },
      'POST /categorizacion/recategorizar': { status: 200, body: { mensaje: 'Se recategorizaron 3 gastos.' } },
    })
    renderApp('/configuracion?tab=categorizacion')
    expect(await screen.findByRole('article', { name: 'Precisión del modelo' })).toHaveTextContent('98,8%')
    expect(screen.getByRole('article', { name: 'Precisión observada' })).toHaveTextContent('83,3%')

    fireEvent.click(screen.getByRole('button', { name: 'Nueva regla' }))
    const panel = await screen.findByRole('dialog', { name: 'Nueva regla' })
    fireEvent.change(within(panel).getByLabelText('Nombre'), { target: { value: 'Apps de viaje' } })
    fireEvent.change(within(panel).getByLabelText(/Si la descripción contiene/), { target: { value: 'uber, cabify' } })
    await within(panel).findByRole('option', { name: 'Otros' })
    fireEvent.change(within(panel).getByLabelText('Categoría'), { target: { value: 'k7' } })
    fireEvent.click(within(panel).getByRole('button', { name: 'Crear regla' }))
    expect(await screen.findByText(/La regla fue creada/)).toBeInTheDocument()
    const regla = fetchMock.mock.calls.find(([u, i]) => u === '/api/reglas' && i?.method === 'POST')
    expect(JSON.parse(String(regla?.[1]?.body))).toMatchObject({
      nombre: 'Apps de viaje',
      categoria_id: 'k7',
      condiciones: { palabras: ['uber', 'cabify'] },
    })

    fireEvent.click(screen.getByRole('button', { name: 'Recategorizar' }))
    expect(await screen.findByText('Se recategorizaron 3 gastos.')).toBeInTheDocument()
  })
})
