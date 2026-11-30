import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, screen } from '@testing-library/react'
import { CON_SESION, SESION, mockApi, renderApp } from '../test/utils.tsx'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

async function ingresarCredenciales() {
  fireEvent.change(await screen.findByLabelText('Correo electrónico'), {
    target: { value: 'ana@example.com' },
  })
  fireEvent.change(screen.getByLabelText('Contraseña'), { target: { value: 'Segura123' } })
  fireEvent.click(screen.getByRole('button', { name: 'Ingresar' }))
}

function ingresarCodigo(codigo = '123456') {
  fireEvent.change(screen.getByLabelText('Código de verificación'), { target: { value: codigo } })
  fireEvent.click(screen.getByRole('button', { name: 'Verificar' }))
}

const LOGIN_OK = { status: 200, body: { mensaje: 'Te enviamos un código', desafio_id: 'd1' } }
const SIN_SESION = { 'POST /auth/refresh': { status: 401, body: {} } }

describe('LoginPage (CU-13)', () => {
  it('flujo completo: credenciales, código y dashboard', async () => {
    mockApi({
      ...CON_SESION,
      ...SIN_SESION,
      'POST /auth/login': LOGIN_OK,
      'POST /auth/login/verificar': { status: 200, body: SESION },
    })
    renderApp('/login')
    await ingresarCredenciales()
    expect(await screen.findByText('Te enviamos un código')).toBeInTheDocument()
    ingresarCodigo()
    expect(await screen.findByText(SESION.mensaje)).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Dashboard financiero' })).toBeInTheDocument()
  })

  it('muestra el diseño del prototipo con "Olvidé mi contraseña" y "Crear cuenta"', async () => {
    mockApi(SIN_SESION)
    renderApp('/login')
    expect(await screen.findByRole('heading', { name: 'Gestioná tu salud financiera' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Olvidé mi contraseña' })).toHaveAttribute('href', '/recuperar')
    expect(screen.getByRole('link', { name: 'Crear cuenta' })).toHaveAttribute('href', '/registro')
  })

  it('A1: credenciales incorrectas', async () => {
    const msg = 'Usuario o contraseña incorrectos. Verifique sus datos.'
    mockApi({ ...SIN_SESION, 'POST /auth/login': { status: 401, body: { mensaje: msg } } })
    renderApp('/login')
    await ingresarCredenciales()
    expect(await screen.findByText(msg)).toBeInTheDocument()
  })

  it('A2: código inválido permite reintentar', async () => {
    const msg = 'El código ingresado no es válido. Verifique e intente de nuevo.'
    let intentos = 0
    mockApi({
      ...CON_SESION,
      ...SIN_SESION,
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
    expect(await screen.findByRole('heading', { name: 'Dashboard financiero' })).toBeInTheDocument()
  })

  it('A3: código expirado avisa y sigue en el paso del código', async () => {
    const msg = 'El código ha expirado. Se generará un nuevo código.'
    mockApi({
      ...SIN_SESION,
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

  it('reenviar código', async () => {
    const fetchMock = mockApi({
      ...SIN_SESION,
      'POST /auth/login': LOGIN_OK,
      'POST /auth/login/reenviar': { status: 200, body: { mensaje: 'Te enviamos un nuevo código' } },
    })
    renderApp('/login')
    await ingresarCredenciales()
    fireEvent.click(await screen.findByRole('button', { name: 'Reenviar código' }))
    expect(await screen.findByText('Te enviamos un nuevo código')).toBeInTheDocument()
    const llamada = fetchMock.mock.calls.find(([u]) => u === '/api/auth/login/reenviar')
    expect(JSON.parse(String(llamada?.[1]?.body))).toEqual({ desafio_id: 'd1' })
  })

  it('bloqueo: vuelve al paso de credenciales con el mensaje', async () => {
    const msg = 'Su cuenta ha sido bloqueada temporalmente por exceso de intentos fallidos.'
    mockApi({
      ...SIN_SESION,
      'POST /auth/login': LOGIN_OK,
      'POST /auth/login/verificar': { status: 423, body: { mensaje: msg } },
    })
    renderApp('/login')
    await ingresarCredenciales()
    await screen.findByLabelText('Código de verificación')
    ingresarCodigo()
    expect(await screen.findByText(msg)).toBeInTheDocument()
    expect(screen.getByLabelText('Correo electrónico')).toBeInTheDocument()
  })

  it('ruta protegida sin sesión redirige al login', async () => {
    mockApi(SIN_SESION)
    renderApp('/')
    expect(await screen.findByRole('heading', { name: 'Gestioná tu salud financiera' })).toBeInTheDocument()
  })

  it('recupera la sesión con la cookie de refresh (una sola llamada)', async () => {
    const fetchMock = mockApi(CON_SESION)
    renderApp('/')
    expect(await screen.findByRole('heading', { name: 'Dashboard financiero' })).toBeInTheDocument()
    const refreshes = fetchMock.mock.calls.filter(([u]) => u === '/api/auth/refresh')
    expect(refreshes).toHaveLength(1)
  })

  it('cerrar sesión desde el menú del usuario vuelve al login', async () => {
    mockApi({ ...CON_SESION, 'POST /auth/logout': { status: 204 } })
    renderApp('/')
    fireEvent.click(await screen.findByRole('button', { name: /Ana/ }))
    fireEvent.click(screen.getByRole('menuitem', { name: 'Cerrar sesión' }))
    expect(await screen.findByRole('heading', { name: 'Gestioná tu salud financiera' })).toBeInTheDocument()
  })
})
