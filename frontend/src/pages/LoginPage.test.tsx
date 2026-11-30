import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, screen } from '@testing-library/react'
import { SESION, mockApi, renderApp } from '../test/utils.tsx'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

async function ingresarCredenciales() {
  fireEvent.change(await screen.findByLabelText('Usuario (correo)'), {
    target: { value: 'ana@example.com' },
  })
  fireEvent.change(screen.getByLabelText('Contraseña'), { target: { value: 'Segura123' } })
  fireEvent.click(screen.getByRole('button', { name: 'Continuar' }))
}

function ingresarCodigo(codigo = '123456') {
  fireEvent.change(screen.getByLabelText('Código de verificación'), { target: { value: codigo } })
  fireEvent.click(screen.getByRole('button', { name: 'Ingresar' }))
}

const LOGIN_OK = {
  status: 200,
  body: { mensaje: 'Te enviamos un código', desafio_id: 'd1' },
}

describe('LoginPage (CU-13)', () => {
  it('flujo completo: credenciales, código e inicio', async () => {
    mockApi({ 'POST /auth/login': LOGIN_OK, 'POST /auth/login/verificar': { status: 200, body: SESION } })
    renderApp('/login')
    await ingresarCredenciales()
    expect(await screen.findByText('Te enviamos un código')).toBeInTheDocument()
    ingresarCodigo()
    expect(await screen.findByText('Hola, Ana')).toBeInTheDocument()
    expect(screen.getByText(SESION.mensaje)).toBeInTheDocument()
  })

  it('A1: credenciales incorrectas', async () => {
    const msg = 'Usuario o contraseña incorrectos. Verifique sus datos.'
    mockApi({ 'POST /auth/login': { status: 401, body: { mensaje: msg } } })
    renderApp('/login')
    await ingresarCredenciales()
    expect(await screen.findByText(msg)).toBeInTheDocument()
  })

  it('A2: código inválido permite reintentar', async () => {
    const msg = 'El código ingresado no es válido. Verifique e intente de nuevo.'
    let intentos = 0
    mockApi({
      'POST /auth/login': LOGIN_OK,
      'POST /auth/login/verificar': () =>
        ++intentos === 1 ? { status: 401, body: { mensaje: msg } } : { status: 200, body: SESION },
    })
    renderApp('/login')
    await ingresarCredenciales()
    await screen.findByLabelText('Código de verificación')
    ingresarCodigo('000000')
    expect(await screen.findByText(msg)).toBeInTheDocument()
    ingresarCodigo('123456')
    expect(await screen.findByText('Hola, Ana')).toBeInTheDocument()
  })

  it('A3: código expirado avisa y sigue en el paso del código', async () => {
    const msg = 'El código ha expirado. Se generará un nuevo código.'
    mockApi({
      'POST /auth/login': LOGIN_OK,
      'POST /auth/login/verificar': { status: 410, body: { mensaje: msg, desafio_id: 'd1' } },
    })
    renderApp('/login')
    await ingresarCredenciales()
    await screen.findByLabelText('Código de verificación')
    ingresarCodigo()
    expect(await screen.findByText(msg)).toBeInTheDocument()
    expect(screen.getByLabelText('Código de verificación')).toBeInTheDocument()
  })

  it('bloqueo: vuelve al paso de credenciales con el mensaje', async () => {
    const msg = 'Su cuenta ha sido bloqueada temporalmente por exceso de intentos fallidos.'
    mockApi({
      'POST /auth/login': LOGIN_OK,
      'POST /auth/login/verificar': { status: 423, body: { mensaje: msg } },
    })
    renderApp('/login')
    await ingresarCredenciales()
    await screen.findByLabelText('Código de verificación')
    ingresarCodigo()
    expect(await screen.findByText(msg)).toBeInTheDocument()
    expect(screen.getByLabelText('Usuario (correo)')).toBeInTheDocument()
  })

  it('ruta protegida sin sesión redirige al login', async () => {
    mockApi({})
    renderApp('/')
    expect(await screen.findByRole('heading', { name: 'Iniciar sesión' })).toBeInTheDocument()
  })

  it('recupera la sesión con la cookie de refresh (una sola llamada)', async () => {
    const fetchMock = mockApi({
      'POST /auth/refresh': { status: 200, body: SESION },
      'GET /balances': { status: 200, body: { por_moneda: [], por_cuenta: [] } },
    })
    renderApp('/')
    expect(await screen.findByText('Hola, Ana')).toBeInTheDocument()
    const refreshes = fetchMock.mock.calls.filter(([u]) => u === '/api/auth/refresh')
    expect(refreshes).toHaveLength(1)
  })

  it('cerrar sesión vuelve al login', async () => {
    mockApi({
      'POST /auth/refresh': { status: 200, body: SESION },
      'POST /auth/logout': { status: 204 },
    })
    renderApp('/')
    fireEvent.click(await screen.findByRole('button', { name: 'Cerrar sesión' }))
    expect(await screen.findByRole('heading', { name: 'Iniciar sesión' })).toBeInTheDocument()
  })
})
