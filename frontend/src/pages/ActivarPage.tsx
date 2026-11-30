import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { ApiError, auth, mensajeDeError } from '../api/client.ts'
import Aviso from '../components/Aviso.tsx'
import { Campo, Esqueleto } from '../components/ui.tsx'
import AuthLayout from '../layout/AuthLayout.tsx'

type Estado =
  | { kind: 'cargando' }
  | { kind: 'ok'; mensaje: string }
  | { kind: 'error'; mensaje: string; reenviable: boolean }

/** CU-12 pasos 9 a 11: el usuario abre el enlace del correo. */
export default function ActivarPage() {
  const [params] = useSearchParams()
  const token = params.get('token')
  const [estado, setEstado] = useState<Estado>(
    token ? { kind: 'cargando' } : { kind: 'error', mensaje: 'Falta el enlace de activación.', reenviable: true },
  )
  const enviado = useRef(false) // el enlace es de un solo uso: evita el doble POST de StrictMode

  useEffect(() => {
    if (!token || enviado.current) return
    enviado.current = true
    auth
      .activar(token)
      .then((r) => setEstado({ kind: 'ok', mensaje: r.mensaje }))
      .catch((e) =>
        setEstado({
          kind: 'error',
          mensaje: mensajeDeError(e),
          reenviable: e instanceof ApiError && (e.status === 410 || e.status === 400),
        }),
      )
  }, [token])

  return (
    <AuthLayout titulo="Activación de cuenta">
      {estado.kind === 'cargando' && (
        <div className="pila">
          <Esqueleto alto={44} />
          <p className="muted">Activando tu cuenta…</p>
        </div>
      )}
      {estado.kind === 'ok' && (
        <>
          <Aviso tipo="ok">{estado.mensaje}</Aviso>
          <Link to="/login" className="btn btn-primario btn-bloque">
            Iniciar sesión
          </Link>
        </>
      )}
      {estado.kind === 'error' && (
        <>
          <Aviso tipo="error">{estado.mensaje}</Aviso>
          {estado.reenviable && <Reenviar />}
        </>
      )}
    </AuthLayout>
  )
}

function Reenviar() {
  const [email, setEmail] = useState('')
  const [mensaje, setMensaje] = useState<string | null>(null)

  async function onSubmit(e: FormEvent) {
    e.preventDefault()
    try {
      setMensaje((await auth.reenviar(email)).mensaje)
    } catch (err) {
      setMensaje(mensajeDeError(err))
    }
  }

  return (
    <form onSubmit={onSubmit} className="pila">
      <Campo label="Correo electrónico">
        <input className="input" type="email" value={email} onChange={(e) => setEmail(e.target.value)} />
      </Campo>
      <button type="submit" className="btn btn-primario btn-bloque">
        Solicitar un nuevo enlace
      </button>
      {mensaje && <Aviso tipo="info">{mensaje}</Aviso>}
    </form>
  )
}
