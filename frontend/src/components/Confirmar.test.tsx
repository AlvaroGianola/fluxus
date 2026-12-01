import { afterEach, describe, expect, it } from 'vitest'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { useState } from 'react'
import { useConfirmar } from '../hooks/useConfirmar.ts'
import { ConfirmarProvider } from './Confirmar.tsx'

afterEach(cleanup)

function Prueba() {
  const confirmar = useConfirmar()
  const [r, setR] = useState('sin respuesta')
  return (
    <>
      <button type="button" onClick={() => void confirmar({ mensaje: '¿Borrar X?' }).then((ok) => setR(ok ? 'sí' : 'no'))}>
        Borrar
      </button>
      <output>{r}</output>
    </>
  )
}

function montar() {
  render(
    <ConfirmarProvider>
      <Prueba />
    </ConfirmarProvider>,
  )
}

describe('Confirmar', () => {
  it('abre un alertdialog accesible con el foco en Cancelar', async () => {
    montar()
    fireEvent.click(screen.getByRole('button', { name: 'Borrar' }))
    const dialogo = screen.getByRole('alertdialog', { name: 'Confirmar' })
    expect(dialogo).toHaveAccessibleDescription('¿Borrar X?')
    expect(screen.getByRole('button', { name: 'Cancelar' })).toHaveFocus()
  })

  it('confirmar resuelve true y cierra', async () => {
    montar()
    fireEvent.click(screen.getByRole('button', { name: 'Borrar' }))
    fireEvent.click(screen.getByRole('button', { name: 'Eliminar' }))
    expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument()
    expect(await screen.findByText('sí')).toBeInTheDocument()
  })

  it('Esc cancela y devuelve el foco al botón que lo abrió', async () => {
    montar()
    const boton = screen.getByRole('button', { name: 'Borrar' })
    boton.focus() // fireEvent.click no mueve el foco, el navegador sí
    fireEvent.click(boton)
    fireEvent.keyDown(screen.getByRole('alertdialog'), { key: 'Escape' })
    expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument()
    expect(await screen.findByText('no')).toBeInTheDocument()
    await new Promise((r) => setTimeout(r, 10))
    expect(boton).toHaveFocus()
  })

  it('Tab queda atrapado dentro del diálogo', async () => {
    montar()
    fireEvent.click(screen.getByRole('button', { name: 'Borrar' }))
    const dialogo = screen.getByRole('alertdialog')
    // desde el último, Tab vuelve al primero; desde el primero, Shift+Tab va al último
    screen.getByRole('button', { name: 'Eliminar' }).focus()
    fireEvent.keyDown(dialogo, { key: 'Tab' })
    expect(screen.getByRole('button', { name: 'Cancelar' })).toHaveFocus()
    fireEvent.keyDown(dialogo, { key: 'Tab', shiftKey: true })
    expect(screen.getByRole('button', { name: 'Eliminar' })).toHaveFocus()
  })
})
