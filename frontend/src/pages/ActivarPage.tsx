import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { ApiError, auth, mensajeDeError } from '../api/client.ts'
import Aviso from '../components/Aviso.tsx'

type Estado =
  | { kind: 'cargando' }
  | { kind: 'ok'; mensaje: string }
  | { kind: 'error'; mensaje: string; reenviable: boolean }

export default function ActivarPage() {
  const [params] = useSearchParams()
  const token = params.get('token')
  const [estado, setEstado] = useState<Estado>(
    token
      ? { kind: 'cargando' }
      : { kind: 'error', mensaje: 'Falta el enlace de activación.', reenviable: true },
  )
  // El enlace es de un solo uso: evitar el doble POST de StrictMode.
  const enviado = useRef(false)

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
    <main className="tarjeta">
      <h1>Activación de cuenta</h1>
      {estado.kind === 'cargando' && <p>Activando tu cuenta…</p>}
      {estado.kind === 'ok' && (
        <>
          <Aviso tipo="ok">{estado.mensaje}</Aviso>
          <p>
            <Link to="/login">Iniciar sesión</Link>
          </p>
        </>
      )}
      {estado.kind === 'error' && (
        <>
          <Aviso tipo="error">{estado.mensaje}</Aviso>
          {estado.reenviable && <Reenviar />}
        </>
      )}
    </main>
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
    <form onSubmit={onSubmit}>
      <label>
        Correo electrónico
        <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} />
      </label>
      <button type="submit">Solicitar un nuevo enlace</button>
      {mensaje && <Aviso tipo="info">{mensaje}</Aviso>}
    </form>
  )
}
