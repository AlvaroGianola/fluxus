import { useState, type FormEvent } from 'react'
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom'
import { ApiError, auth, mensajeDeError } from '../api/client.ts'
import { useAuth } from '../auth/useAuth.ts'
import Aviso, { type TipoAviso } from '../components/Aviso.tsx'

type Paso = { kind: 'credenciales' } | { kind: 'codigo'; desafioId: string }
type Msg = { tipo: TipoAviso; texto: string } | null

export default function LoginPage() {
  const { usuario, iniciarSesion } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const destino = (location.state as { desde?: string } | null)?.desde ?? '/'

  const [paso, setPaso] = useState<Paso>({ kind: 'credenciales' })
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [codigo, setCodigo] = useState('')
  const [msg, setMsg] = useState<Msg>(null)
  const [enviando, setEnviando] = useState(false)

  if (usuario && paso.kind === 'credenciales') return <Navigate to={destino} replace />

  async function enviarCredenciales(e: FormEvent) {
    e.preventDefault()
    setMsg(null)
    setEnviando(true)
    try {
      const r = await auth.login(email, password)
      setPaso({ kind: 'codigo', desafioId: r.desafio_id })
      setPassword('')
      setMsg({ tipo: 'info', texto: r.mensaje })
    } catch (err) {
      setMsg({ tipo: 'error', texto: mensajeDeError(err) })
    } finally {
      setEnviando(false)
    }
  }

  async function enviarCodigo(e: FormEvent) {
    e.preventDefault()
    if (paso.kind !== 'codigo') return
    setMsg(null)
    setEnviando(true)
    try {
      const sesion = await auth.verificar(paso.desafioId, codigo)
      iniciarSesion(sesion)
      navigate(destino, { replace: true, state: { bienvenida: sesion.mensaje } })
    } catch (err) {
      setCodigo('')
      if (err instanceof ApiError && err.status === 410) {
        // A3: se envió un código nuevo, mismo desafío.
        setMsg({ tipo: 'info', texto: mensajeDeError(err) })
      } else if (err instanceof ApiError && err.status === 423) {
        setPaso({ kind: 'credenciales' })
        setMsg({ tipo: 'error', texto: mensajeDeError(err) })
      } else {
        setMsg({ tipo: 'error', texto: mensajeDeError(err) })
      }
    } finally {
      setEnviando(false)
    }
  }

  return (
    <main className="tarjeta">
      <h1>Iniciar sesión</h1>
      {paso.kind === 'credenciales' ? (
        <form onSubmit={enviarCredenciales}>
          <label>
            Usuario (correo)
            <input
              type="email"
              autoComplete="username"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
            />
          </label>
          <label>
            Contraseña
            <input
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />
          </label>
          {msg && <Aviso tipo={msg.tipo}>{msg.texto}</Aviso>}
          <button type="submit" disabled={enviando}>
            {enviando ? 'Verificando…' : 'Continuar'}
          </button>
        </form>
      ) : (
        <form onSubmit={enviarCodigo}>
          <label>
            Código de verificación
            <input
              inputMode="numeric"
              autoComplete="one-time-code"
              pattern="\d{6}"
              maxLength={6}
              value={codigo}
              onChange={(e) => setCodigo(e.target.value.replace(/\D/g, ''))}
              required
            />
          </label>
          {msg && <Aviso tipo={msg.tipo}>{msg.texto}</Aviso>}
          <button type="submit" disabled={enviando || codigo.length !== 6}>
            {enviando ? 'Validando…' : 'Ingresar'}
          </button>
          <button
            type="button"
            className="secundario"
            onClick={() => {
              setPaso({ kind: 'credenciales' })
              setMsg(null)
            }}
          >
            Volver
          </button>
        </form>
      )}
      <p>
        ¿No tenés cuenta? <Link to="/registro">Registrate</Link>
      </p>
    </main>
  )
}
