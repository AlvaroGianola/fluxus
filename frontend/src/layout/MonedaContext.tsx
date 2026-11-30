import { createContext, useContext, useState, type ReactNode } from 'react'
import type { Moneda } from '../api/client.ts'

/** Moneda elegida en la barra superior (los saldos no se convierten: se ve una a la vez). */
const Ctx = createContext<{ moneda: Moneda; setMoneda: (m: Moneda) => void } | null>(null)
const CLAVE = 'fluxus.moneda'

function inicial(): Moneda {
  try {
    const v = localStorage.getItem(CLAVE)
    if (v === 'ARS' || v === 'USD' || v === 'EUR') return v
  } catch {
    /* almacenamiento no disponible */
  }
  return 'ARS'
}

export function MonedaProvider({ children }: { children: ReactNode }) {
  const [moneda, setEstado] = useState<Moneda>(inicial)
  const setMoneda = (m: Moneda) => {
    setEstado(m)
    try {
      localStorage.setItem(CLAVE, m)
    } catch {
      /* sin persistencia: no pasa nada */
    }
  }
  return <Ctx.Provider value={{ moneda, setMoneda }}>{children}</Ctx.Provider>
}

// eslint-disable-next-line react-refresh/only-export-components
export function useMoneda() {
  const ctx = useContext(Ctx)
  if (!ctx) throw new Error('useMoneda debe usarse dentro de <MonedaProvider>')
  return ctx
}
