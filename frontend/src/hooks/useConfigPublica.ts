import { useEffect, useState } from 'react'
import { configPublica, type ConfigPublica } from '../api/client.ts'

/** Fase 9: configuración pública de la instancia (p. ej. si el registro está abierto).
 * Devuelve null mientras carga. */
export function useConfigPublica(): ConfigPublica | null {
  const [config, setConfig] = useState<ConfigPublica | null>(null)
  useEffect(() => {
    let vigente = true
    void configPublica().then((c) => vigente && setConfig(c))
    return () => {
      vigente = false
    }
  }, [])
  return config
}
