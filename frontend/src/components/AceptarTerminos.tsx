import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { FileText } from 'lucide-react'
import { auth, mensajeDeError } from '../api/client.ts'
import { useAuth } from '../auth/useAuth.ts'
import { TERMINOS_VERSION } from '../legal/textos.ts'
import Aviso from './Aviso.tsx'

/** Fase 8: si la cuenta no aceptó la versión vigente de términos y privacidad (cuentas
 * anteriores o textos actualizados), la app queda bloqueada hasta aceptarla o salir. */
export default function AceptarTerminos() {
  const { usuario, actualizarUsuario, cerrarSesion } = useAuth()
  const [error, setError] = useState<string | null>(null)
  const [enviando, setEnviando] = useState(false)
  const boton = useRef<HTMLButtonElement>(null)
  const pendiente = Boolean(usuario?.terminos_pendientes)

  useEffect(() => {
    if (pendiente) boton.current?.focus()
  }, [pendiente])

  if (!pendiente) return null

  async function aceptar() {
    setEnviando(true)
    setError(null)
    try {
      actualizarUsuario((await auth.aceptarTerminos(TERMINOS_VERSION)).usuario)
    } catch (err) {
      setError(mensajeDeError(err))
    } finally {
      setEnviando(false)
    }
  }

  return (
    <div className="confirmar-fondo">
      <div className="confirmar" role="dialog" aria-modal="true" aria-labelledby="terminos-titulo" aria-describedby="terminos-texto">
        <span className="icon-box indigo" aria-hidden>
          <FileText size={18} />
        </span>
        <div className="confirmar-texto">
          <h2 id="terminos-titulo">Términos y privacidad</h2>
          <p id="terminos-texto">
            Para seguir usando Fluxus, leé y aceptá los{' '}
            <Link to="/terminos" target="_blank" rel="noopener">
              términos y condiciones
            </Link>{' '}
            y la{' '}
            <Link to="/privacidad" target="_blank" rel="noopener">
              política de privacidad
            </Link>
            .
          </p>
          {error && <Aviso tipo="error">{error}</Aviso>}
        </div>
        <div className="confirmar-acciones">
          <button type="button" className="btn btn-secundario" onClick={() => void cerrarSesion()}>
            Salir
          </button>
          <button ref={boton} type="button" className="btn btn-primario" onClick={() => void aceptar()} disabled={enviando}>
            Acepto
          </button>
        </div>
      </div>
    </div>
  )
}
