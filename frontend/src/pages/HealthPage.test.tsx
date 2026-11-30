import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, render, screen } from '@testing-library/react'
import HealthPage from './HealthPage.tsx'

function mockFetch(status: number, body: unknown) {
  vi.stubGlobal(
    'fetch',
    vi.fn().mockResolvedValue(new Response(JSON.stringify(body), { status })),
  )
}

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

describe('HealthPage', () => {
  it('muestra API ok y DB ok cuando todo responde', async () => {
    mockFetch(200, { status: 'ok', db: 'ok', version: '0.1.0' })
    render(<HealthPage />)
    expect(await screen.findByText('API ok')).toBeInTheDocument()
    expect(screen.getByText('DB ok')).toBeInTheDocument()
    expect(screen.getByText('Versión 0.1.0')).toBeInTheDocument()
  })

  it('muestra DB error si la API responde 503', async () => {
    mockFetch(503, { status: 'degraded', db: 'error', version: '0.1.0' })
    render(<HealthPage />)
    expect(await screen.findByText('API ok')).toBeInTheDocument()
    expect(screen.getByText('DB error')).toBeInTheDocument()
  })

  it('muestra API error si no hay conexión', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('network')))
    render(<HealthPage />)
    expect(await screen.findByText('API error')).toBeInTheDocument()
    expect(screen.getByText('DB error')).toBeInTheDocument()
  })
})
