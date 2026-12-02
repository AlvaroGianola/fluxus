import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, screen, waitFor, within } from '@testing-library/react'
import { CON_SESION, SESION, mockApi, renderApp } from '../test/utils.tsx'
import { AVISO_BAJA } from './Privacidad.tsx'

const BAJA_OK = 'Su cuenta ha sido eliminada exitosamente. Lamentamos que se vaya.'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

async function abrirPrivacidad() {
  renderApp('/configuracion?tab=privacidad')
  return screen.findByRole('button', { name: 'Eliminar cuenta' })
}

async function hastaElCodigo() {
  fireEvent.click(await abrirPrivacidad())
  const dialogo = await screen.findByRole('alertdialog')
  fireEvent.click(within(dialogo).getByRole('button', { name: 'Continuar' }))
  fireEvent.change(await screen.findByLabelText('Contraseña actual'), { target: { value: 'Segura123' } })
  fireEvent.click(screen.getByRole('button', { name: 'Continuar' }))
  return screen.findByLabelText('Código de confirmación')
}

describe('CU-15: eliminar cuenta', () => {
  it('A1: el aviso del TP y cancelar no llama a la API', async () => {
    const fetchMock = mockApi(CON_SESION)
    fireEvent.click(await abrirPrivacidad())
    const dialogo = await screen.findByRole('alertdialog')
    expect(within(dialogo).getByText(AVISO_BAJA)).toBeInTheDocument()
    fireEvent.click(within(dialogo).getByRole('button', { name: 'Cancelar' }))
    await waitFor(() => expect(screen.queryByRole('alertdialog')).toBeNull())
    expect(screen.queryByLabelText('Contraseña actual')).toBeNull()
    expect(fetchMock.mock.calls.some(([u]) => String(u).startsWith('/api/me/baja'))).toBe(false)
  })

  it('curso normal: contraseña, código, cierre de sesión y mensaje final', async () => {
    const fetchMock = mockApi({
      ...CON_SESION,
      'POST /me/baja': { status: 200, body: { mensaje: 'Te enviamos un código', desafio_id: 'd1' } },
      'POST /me/baja/confirmar': { status: 200, body: { mensaje: BAJA_OK } },
      'POST /auth/logout': { status: 204 },
    })
    const campo = await hastaElCodigo()
    expect(screen.getByText('Te enviamos un código')).toBeInTheDocument()
    fireEvent.change(campo, { target: { value: '12a3456' } })
    expect(campo).toHaveValue('123456')
    fireEvent.click(screen.getByRole('button', { name: 'Eliminar definitivamente' }))
    expect(await screen.findByText(BAJA_OK)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Ingresar' })).toBeInTheDocument()
    const confirmar = fetchMock.mock.calls.find(([u]) => u === '/api/me/baja/confirmar')
    expect(JSON.parse(String(confirmar?.[1]?.body))).toEqual({ desafio_id: 'd1', codigo: '123456' })
  })

  it('A2: contraseña incorrecta', async () => {
    const msg = 'La contraseña ingresada es incorrecta. Por favor verifique e intente nuevamente.'
    mockApi({ ...CON_SESION, 'POST /me/baja': { status: 400, body: { mensaje: msg } } })
    fireEvent.click(await abrirPrivacidad())
    fireEvent.click(within(await screen.findByRole('alertdialog')).getByRole('button', { name: 'Continuar' }))
    fireEvent.change(await screen.findByLabelText('Contraseña actual'), { target: { value: 'Mala12345' } })
    fireEvent.click(screen.getByRole('button', { name: 'Continuar' }))
    expect(await screen.findByText(msg)).toBeInTheDocument()
    expect(screen.getByLabelText('Contraseña actual')).toBeInTheDocument()
  })

  it('A4: código vencido, se queda en el paso del código con el aviso', async () => {
    const msg = 'El código ha expirado. Se enviará un nuevo código a su correo electrónico.'
    mockApi({
      ...CON_SESION,
      'POST /me/baja': { status: 200, body: { mensaje: 'Te enviamos un código', desafio_id: 'd1' } },
      'POST /me/baja/confirmar': { status: 410, body: { mensaje: msg, desafio_id: 'd1' } },
    })
    fireEvent.change(await hastaElCodigo(), { target: { value: '123456' } })
    fireEvent.click(screen.getByRole('button', { name: 'Eliminar definitivamente' }))
    expect(await screen.findByText(msg)).toBeInTheDocument()
    expect(screen.getByLabelText('Código de confirmación')).toHaveValue('')
  })

  it('A6: si el correo falla, igual permite pedir el reenvío', async () => {
    const msg = 'No fue posible enviar el código de confirmación. Por favor verifique su correo o solicite el reenvío.'
    const fetchMock = mockApi({
      ...CON_SESION,
      'POST /me/baja': { status: 503, body: { mensaje: msg, desafio_id: 'd9' } },
      'POST /me/baja/reenviar': { status: 200, body: { mensaje: 'Te enviamos un nuevo código de confirmación.' } },
    })
    await hastaElCodigo()
    expect(screen.getByText(msg)).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Reenviar código' }))
    expect(await screen.findByText('Te enviamos un nuevo código de confirmación.')).toBeInTheDocument()
    const reenvio = fetchMock.mock.calls.find(([u]) => u === '/api/me/baja/reenviar')
    expect(JSON.parse(String(reenvio?.[1]?.body))).toEqual({ desafio_id: 'd9' })
  })
})

describe('Privacidad', () => {
  it('descarga todos los datos', async () => {
    const fetchMock = mockApi({ ...CON_SESION, 'GET /me/exportar': { status: 200, body: { formato: 'x' } } })
    URL.createObjectURL = vi.fn(() => 'blob:x')
    URL.revokeObjectURL = vi.fn()
    renderApp('/configuracion?tab=privacidad')
    fireEvent.click(await screen.findByRole('button', { name: /Descargar mis datos/ }))
    expect(await screen.findByText(/Descargamos un archivo JSON/)).toBeInTheDocument()
    expect(fetchMock.mock.calls.some(([u]) => u === '/api/me/exportar')).toBe(true)
  })

  it('pide aceptar los términos vigentes a una cuenta anterior', async () => {
    const pendiente = { ...SESION, usuario: { ...SESION.usuario, terminos_pendientes: true } }
    const fetchMock = mockApi({
      ...CON_SESION,
      'POST /auth/refresh': { status: 200, body: pendiente },
      'POST /me/terminos': { status: 200, body: { mensaje: 'Gracias', usuario: SESION.usuario } },
    })
    renderApp('/')
    const dialogo = await screen.findByRole('dialog', { name: 'Términos y privacidad' })
    fireEvent.click(within(dialogo).getByRole('button', { name: 'Acepto' }))
    await waitFor(() => expect(screen.queryByRole('dialog', { name: 'Términos y privacidad' })).toBeNull())
    const llamada = fetchMock.mock.calls.find(([u]) => u === '/api/me/terminos')
    expect(JSON.parse(String(llamada?.[1]?.body))).toHaveProperty('version')
  })

  it('las páginas legales son públicas', async () => {
    mockApi({})
    renderApp('/privacidad')
    expect(await screen.findByRole('heading', { name: 'Política de privacidad' })).toBeInTheDocument()
    expect(screen.getAllByText(/Ley 25.326/).length).toBeGreaterThan(0)
  })
})
