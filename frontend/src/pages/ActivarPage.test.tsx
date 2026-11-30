import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, screen } from '@testing-library/react'
import { mockApi, renderApp } from '../test/utils.tsx'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

describe('ActivarPage (CU-12 pasos 9-11)', () => {
  it('activa la cuenta con el token del enlace', async () => {
    const msg = 'Su cuenta ha sido activada exitosamente. Ya puede iniciar sesión.'
    const fetchMock = mockApi({ 'POST /auth/activar': { status: 200, body: { mensaje: msg } } })
    renderApp('/activar?token=abc')
    expect(await screen.findByText(msg)).toBeInTheDocument()
    const activaciones = fetchMock.mock.calls.filter(([u]) => u === '/api/auth/activar')
    expect(activaciones).toHaveLength(1)
    expect(JSON.parse(String(activaciones[0][1]?.body))).toEqual({ token: 'abc' })
  })

  it('enlace vencido: ofrece pedir uno nuevo', async () => {
    const msg = 'El enlace de activación venció.'
    mockApi({ 'POST /auth/activar': { status: 410, body: { mensaje: msg } } })
    renderApp('/activar?token=viejo')
    expect(await screen.findByText(msg)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Solicitar un nuevo enlace' })).toBeInTheDocument()
  })

  it('sin token en la URL', async () => {
    mockApi({})
    renderApp('/activar')
    expect(await screen.findByText('Falta el enlace de activación.')).toBeInTheDocument()
  })
})
