import { useEffect, useState, type FormEvent } from 'react'
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom'
import { ArrowLeft, Lock, Mail } from 'lucide-react'
import { ApiError, auth, mensajeDeError } from '../api/client.ts'
import { useAuth } from '../auth/useAuth.ts'
import { useConfigPublica } from '../hooks/useConfigPublica.ts'
import Aviso, { type TipoAviso } from '../components/Aviso.tsx'
import { Campo } from '../components/ui.tsx'
import AuthLayout from '../layout/AuthLayout.tsx'

type Paso = { kind: 'credenciales' } | { kind: 'codigo'; desafioId: string }
type Msg = { tipo: TipoAviso; texto: string } | null

/** CU-13: credenciales → código de 6 dígitos por correo → sesión. */
export default function LoginPage() {
  const { usuario, iniciarSesion, aviso, consumirAviso } = useAuth()
  const config = useConfigPublica()
  const navigate = useNavigate()
  const location = useLocation()
  const estado = location.state as { desde?: string; mensaje?: string } | null
  const destino = estado?.desde ?? '/'

  const [paso, setPaso] = useState<Paso>({ kind: 'credenciales' })
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [codigo, setCodigo] = useState('')
  const [msg, setMsg] = useState<Msg>(estado?.mensaje ? { tipo: 'ok', texto: estado.mensaje } : null)
  const [enviando, setEnviando] = useState(false)

  // Mensaje de una sesión terminada (p. ej. tras eliminar la cuenta, CU-15 paso 12).
  useEffect(() => {
    if (!aviso) return
    setMsg({ tipo: 'ok', texto: aviso })
    consumirAviso()
  }, [aviso, consumirAviso])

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
        setMsg({ tipo: 'info', texto: mensajeDeError(err) }) // A3: llegó un código nuevo
      } else if (err instanceof ApiError && (err.status === 423 || err.status === 429)) {
        setPaso({ kind: 'credenciales' })
        setMsg({ tipo: 'error', texto: mensajeDeError(err) })
      } else {
        setMsg({ tipo: 'error', texto: mensajeDeError(err) })
      }
    } finally {
      setEnviando(false)
    }
  }

  async function reenviar() {
    if (paso.kind !== 'codigo') return
    try {
      setMsg({ tipo: 'info', texto: (await auth.reenviarCodigo(paso.desafioId)).mensaje })
    } catch (err) {
      if (err instanceof ApiError && err.status === 429) setPaso({ kind: 'credenciales' })
      setMsg({ tipo: 'error', texto: mensajeDeError(err) })
    }
  }

  if (paso.kind === 'codigo') {
    return (
      <AuthLayout
        titulo="Verificá que sos vos"
        bajada={`Ingresá el código de 6 dígitos que enviamos a ${email}.`}
      >
        <form onSubmit={enviarCodigo} className="pila">
          <Campo label="Código de verificación">
            <input
              className="input input-codigo"
              inputMode="numeric"
              autoComplete="one-time-code"
              maxLength={6}
              value={codigo}
              onChange={(e) => setCodigo(e.target.value.replace(/\D/g, ''))}
              autoFocus
            />
          </Campo>
          {msg && <Aviso tipo={msg.tipo}>{msg.texto}</Aviso>}
          <button type="submit" className="btn btn-primario btn-bloque" disabled={enviando || codigo.length !== 6}>
            {enviando ? 'Verificando…' : 'Verificar'}
          </button>
          <div className="acciones-pie">
            <button
              type="button"
              className="link-boton fila"
              style={{ gap: '0.3rem' }}
              onClick={() => {
                setPaso({ kind: 'credenciales' })
                setMsg(null)
              }}
            >
              <ArrowLeft size={15} /> Volver
            </button>
            <button type="button" className="link-boton" onClick={() => void reenviar()}>
              Reenviar código
            </button>
          </div>
        </form>
      </AuthLayout>
    )
  }

  return (
    <AuthLayout
      titulo="Gestioná tu salud financiera"
      bajada="Accedé a una experiencia simple, clara y segura para controlar tus ingresos y gastos."
    >
      <form onSubmit={enviarCredenciales} className="pila">
        <Campo label="Correo electrónico">
          <div className="input-con-icono">
            <Mail size={16} />
            <input
              className="input"
              type="email"
              autoComplete="username"
              placeholder="email@ejemplo.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
            />
          </div>
        </Campo>
        <Campo label="Contraseña">
          <div className="input-con-icono">
            <Lock size={16} />
            <input
              className="input"
              type="password"
              autoComplete="current-password"
              placeholder="••••••••"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />
          </div>
        </Campo>
        <div style={{ textAlign: 'right', marginTop: '-0.4rem' }}>
          <Link to="/recuperar" style={{ fontSize: '0.85rem' }}>
            Olvidé mi contraseña
          </Link>
        </div>
        {msg && <Aviso tipo={msg.tipo}>{msg.texto}</Aviso>}
        <button type="submit" className="btn btn-primario btn-bloque" disabled={enviando}>
          {enviando ? 'Verificando…' : 'Ingresar'}
        </button>
        {/* Fase 9: con el registro cerrado no se ofrece crear cuenta */}
        {config?.registro_abierto !== false && (
          <Link to="/registro" className="btn btn-secundario btn-bloque">
            Crear cuenta
          </Link>
        )}
      </form>
    </AuthLayout>
  )
}
