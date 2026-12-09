import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, screen } from '@testing-library/react'
import { mockApi, renderApp } from '../test/utils.tsx'

const A1 =
  'Los datos ingresados no son válidos. Verifique el formato del correo y los requisitos de la contraseña.'

function completar(datos: Partial<Record<string, string>> = {}, terminos = true) {
  const d = {
    nombre: 'Ana',
    email: 'ana@example.com',
    password: 'Segura123',
    confirmacion: 'Segura123',
    ...datos,
  }
  fireEvent.change(screen.getByLabelText('Nombre de usuario'), { target: { value: d.nombre } })
  fireEvent.change(screen.getByLabelText('Correo electrónico'), { target: { value: d.email } })
  fireEvent.change(screen.getByLabelText('Contraseña'), { target: { value: d.password } })
  fireEvent.change(screen.getByLabelText('Confirmación de contraseña'), {
    target: { value: d.confirmacion },
  })
  if (terminos) fireEvent.click(screen.getByRole('checkbox', { name: /Acepto los términos/ }))
  fireEvent.click(screen.getByRole('button', { name: 'Crear cuenta' }))
}

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

describe('RegistroPage (CU-12)', () => {
  it('registra y pide revisar el correo', async () => {
    const fetchMock = mockApi({
      'POST /auth/registro': { status: 201, body: { mensaje: 'Te enviamos un correo', correo_enviado: true } },
    })
    renderApp('/registro')
    completar()
    expect(await screen.findByText('Te enviamos un correo')).toBeInTheDocument()
    const llamada = fetchMock.mock.calls.find(([u]) => u === '/api/auth/registro')
    expect(JSON.parse(String(llamada?.[1]?.body))).toMatchObject({ email: 'ana@example.com', acepta_terminos: true })
  })

  it('A1: valida localmente sin llamar a la API', async () => {
    const fetchMock = mockApi({})
    renderApp('/registro')
    completar({ password: 'debil', confirmacion: 'debil' })
    expect(await screen.findByText(A1)).toBeInTheDocument()
    expect(fetchMock.mock.calls.some(([u]) => u === '/api/auth/registro')).toBe(false)
  })

  it('Fase 8: sin aceptar los términos no llama a la API', async () => {
    const fetchMock = mockApi({})
    renderApp('/registro')
    completar({}, false)
    expect(await screen.findByText(/tenés que aceptar los términos/)).toBeInTheDocument()
    expect(fetchMock.mock.calls.some(([u]) => u === '/api/auth/registro')).toBe(false)
    expect(screen.getByRole('link', { name: 'política de privacidad' })).toHaveAttribute('href', '/privacidad')
  })

  it('A1: contraseñas que no coinciden', async () => {
    mockApi({})
    renderApp('/registro')
    completar({ confirmacion: 'Otra12345' })
    expect(await screen.findByText(A1)).toBeInTheDocument()
  })

  it('A2: muestra el mensaje de correo existente', async () => {
    const msg = 'El correo electrónico ingresado ya se encuentra registrado.'
    mockApi({ 'POST /auth/registro': { status: 409, body: { mensaje: msg } } })
    renderApp('/registro')
    completar()
    expect(await screen.findByText(msg)).toBeInTheDocument()
  })

  it('A3: ofrece reenviar el correo', async () => {
    mockApi({
      'POST /auth/registro': {
        status: 201,
        body: { mensaje: 'No fue posible enviar el correo', correo_enviado: false },
      },
      'POST /auth/registro/reenviar': { status: 202, body: { mensaje: 'Te enviamos un nuevo enlace' } },
    })
    renderApp('/registro')
    completar()
    fireEvent.click(await screen.findByRole('button', { name: 'Reenviar correo de confirmación' }))
    expect(await screen.findByText('Te enviamos un nuevo enlace')).toBeInTheDocument()
  })
})

describe('Registro cerrado (Fase 9)', () => {
  it('Registro avisa que está cerrado y no muestra el formulario', async () => {
    mockApi({ 'GET /config': { status: 200, body: { registro_abierto: false, terminos_version: '2026-12-01' } } })
    renderApp('/registro')
    expect(await screen.findByText('El registro de nuevas cuentas está cerrado por el momento.')).toBeInTheDocument()
    expect(screen.queryByLabelText('Nombre de usuario')).not.toBeInTheDocument()
  })

  it('Login oculta "Crear cuenta" con el registro cerrado', async () => {
    mockApi({ 'GET /config': { status: 200, body: { registro_abierto: false, terminos_version: '2026-12-01' } } })
    renderApp('/login')
    await screen.findByRole('button', { name: 'Ingresar' })
    await vi.waitFor(() => expect(screen.queryByRole('link', { name: 'Crear cuenta' })).not.toBeInTheDocument())
  })

  it('Login muestra "Crear cuenta" con el registro abierto', async () => {
    mockApi({ 'GET /config': { status: 200, body: { registro_abierto: true, terminos_version: '2026-12-01' } } })
    renderApp('/login')
    expect(await screen.findByRole('link', { name: 'Crear cuenta' })).toBeInTheDocument()
  })
})
