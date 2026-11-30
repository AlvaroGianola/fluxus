import { useState, type FormEvent } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { ArrowLeft, Mail } from 'lucide-react'
import { auth, mensajeDeError } from '../api/client.ts'
import { passwordValida } from '../auth/politica.ts'
import Aviso from '../components/Aviso.tsx'
import RequisitosPassword from '../components/RequisitosPassword.tsx'
import { Campo } from '../components/ui.tsx'
import AuthLayout from '../layout/AuthLayout.tsx'

/** CU-16 (agregado), paso 1: pedir el enlace de recuperación. */
export function RecuperarPage() {
  const [email, setEmail] = useState('')
  const [mensaje, setMensaje] = useState<{ ok: boolean; texto: string } | null>(null)
  const [enviando, setEnviando] = useState(false)

  async function onSubmit(e: FormEvent) {
    e.preventDefault()
    setEnviando(true)
    try {
      setMensaje({ ok: true, texto: (await auth.recuperar(email)).mensaje })
    } catch (err) {
      setMensaje({ ok: false, texto: mensajeDeError(err) })
    } finally {
      setEnviando(false)
    }
  }

  return (
    <AuthLayout
      titulo="Recuperá tu contraseña"
      bajada="Ingresá tu correo y te enviamos un enlace para elegir una nueva."
      pie={
        <Link to="/login" className="fila" style={{ gap: '0.3rem', fontSize: '0.88rem' }}>
          <ArrowLeft size={15} /> Volver a iniciar sesión
        </Link>
      }
    >
      {mensaje?.ok ? (
        <Aviso tipo="ok">{mensaje.texto}</Aviso>
      ) : (
        <form onSubmit={onSubmit} className="pila">
          <Campo label="Correo electrónico">
            <div className="input-con-icono">
              <Mail size={16} />
              <input
                className="input"
                type="email"
                autoComplete="email"
                placeholder="email@ejemplo.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
              />
            </div>
          </Campo>
          {mensaje && <Aviso tipo="error">{mensaje.texto}</Aviso>}
          <button type="submit" className="btn btn-primario btn-bloque" disabled={enviando}>
            {enviando ? 'Enviando…' : 'Enviar enlace'}
          </button>
        </form>
      )}
    </AuthLayout>
  )
}

/** CU-16 (agregado), paso 2: elegir la nueva contraseña desde el enlace. */
export function RestablecerPage() {
  const [params] = useSearchParams()
  const token = params.get('token') ?? ''
  const navigate = useNavigate()
  const [password, setPassword] = useState('')
  const [confirmacion, setConfirmacion] = useState('')
  const [error, setError] = useState<string | null>(token ? null : 'Falta el enlace para restablecer la contraseña.')
  const [enviando, setEnviando] = useState(false)

  async function onSubmit(e: FormEvent) {
    e.preventDefault()
    if (!passwordValida(password) || password !== confirmacion) {
      setError(
        'La contraseña debe tener al menos 8 caracteres, con mayúsculas, minúsculas y al menos un número, y coincidir con la confirmación.',
      )
      return
    }
    setEnviando(true)
    setError(null)
    try {
      const r = await auth.restablecer(token, password, confirmacion)
      navigate('/login', { replace: true, state: { mensaje: r.mensaje } })
    } catch (err) {
      setError(mensajeDeError(err))
    } finally {
      setEnviando(false)
    }
  }

  return (
    <AuthLayout titulo="Elegí una nueva contraseña" bajada="Por seguridad, vamos a cerrar las sesiones abiertas.">
      <form onSubmit={onSubmit} className="pila" noValidate>
        <Campo label="Nueva contraseña">
          <input className="input" type="password" autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} />
        </Campo>
        <RequisitosPassword password={password} />
        <Campo label="Confirmación de contraseña">
          <input className="input" type="password" autoComplete="new-password" value={confirmacion} onChange={(e) => setConfirmacion(e.target.value)} />
        </Campo>
        {error && <Aviso tipo="error">{error}</Aviso>}
        <button type="submit" className="btn btn-primario btn-bloque" disabled={enviando || !token}>
          {enviando ? 'Guardando…' : 'Guardar contraseña'}
        </button>
        <Link to="/recuperar" style={{ fontSize: '0.88rem', textAlign: 'center' }}>
          Pedir un enlace nuevo
        </Link>
      </form>
    </AuthLayout>
  )
}
