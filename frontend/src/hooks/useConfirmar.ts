import { createContext, useContext } from 'react'

export interface OpcionesConfirmar {
  titulo?: string
  mensaje: string
  /** texto del botón que confirma (por defecto, "Eliminar") */
  confirmar?: string
  cancelar?: string
  /** acción destructiva: el botón de confirmar se muestra en rojo (por defecto, sí) */
  peligro?: boolean
}

export type Confirmar = (opciones: OpcionesConfirmar) => Promise<boolean>

export const ContextoConfirmar = createContext<Confirmar | null>(null)

/** Devuelve `confirmar(opciones)`, que resuelve true si el usuario acepta
 * (diálogo de components/Confirmar.tsx, en lugar de window.confirm). */
export function useConfirmar(): Confirmar {
  const ctx = useContext(ContextoConfirmar)
  if (!ctx) throw new Error('useConfirmar necesita <ConfirmarProvider>')
  return ctx
}
