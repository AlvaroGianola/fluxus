import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { MailCheck } from 'lucide-react'
import { auth, mensajeDeError } from '../api/client.ts'
import { emailConFormato, passwordValida } from '../auth/politica.ts'
import Aviso from '../components/Aviso.tsx'
import RequisitosPassword from '../components/RequisitosPassword.tsx'
import { Campo } from '../components/ui.tsx'
import { useConfigPublica } from '../hooks/useConfigPublica.ts'
import AuthLayout from '../layout/AuthLayout.tsx'

// CU-12 A1
const MSG_A1 =
  'Los datos ingresados no son válidos. Verifique el formato del correo y los requisitos de la contraseña.'
// Fase 8: sin aceptar términos y privacidad no se crea la cuenta (mismo texto que la API).
const MSG_TERMINOS =
  'Para crear la cuenta tenés que aceptar los términos y condiciones y la política de privacidad.'

// Fase 9: mismo texto que la API (REGISTRO_CERRADO)
const MSG_CERRADO = 'El registro de nuevas cuentas está cerrado por el momento.'

/** CU-12: registro con validación por correo. */
export default function RegistroPage() {
  const config = useConfigPublica()
  const [nombre, setNombre] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirmacion, setConfirmacion] = useState('')
  const [aceptaTerminos, setAceptaTerminos] = useState(false)
  const [enviando, setEnviando] = useState(false)
  const [resultado, setResultado] = useState<{ ok: boolean; mensaje: string } | null>(null)
  const [puedeReenviar, setPuedeReenviar] = useState(false)

  async function onSubmit(e: FormEvent) {
    e.preventDefault()
    setResultado(null)
    if (!nombre.trim() || !emailConFormato(email) || !passwordValida(password) || password !== confirmacion) {
      setResultado({ ok: false, mensaje: MSG_A1 })
      return
    }
    if (!aceptaTerminos) {
      setResultado({ ok: false, mensaje: MSG_TERMINOS })
      return
    }
    setEnviando(true)
    try {
      const r = await auth.registro({
        nombre,
        email,
        password,
        password_confirmacion: confirmacion,
        acepta_terminos: aceptaTerminos,
      })
      setResultado({ ok: r.correo_enviado, mensaje: r.mensaje })
      setPuedeReenviar(!r.correo_enviado)
    } catch (err) {
      setResultado({ ok: false, mensaje: mensajeDeError(err) })
    } finally {
      setEnviando(false)
    }
  }

  async function reenviar() {
    try {
      setResultado({ ok: true, mensaje: (await auth.reenviar(email)).mensaje })
      setPuedeReenviar(false)
    } catch (err) {
      setResultado({ ok: false, mensaje: mensajeDeError(err) })
    }
  }

  // Fase 9: la instancia no acepta registros nuevos (REGISTRO_ABIERTO=false).
  if (config?.registro_abierto === false) {
    return (
      <AuthLayout titulo="Registro cerrado" bajada="Por ahora no se pueden crear cuentas nuevas.">
        <Aviso tipo="info">{MSG_CERRADO}</Aviso>
        <Link to="/login" className="btn btn-primario btn-bloque">
          Ir a iniciar sesión
        </Link>
      </AuthLayout>
    )
  }

  if (resultado?.ok) {
    return (
      <AuthLayout titulo="Revisá tu correo" bajada={`Enviamos el enlace de activación a ${email}.`}>
        <div className="vacio" style={{ padding: '0.5rem 0' }}>
          <span className="icon-box indigo" style={{ width: 52, height: 52 }}>
            <MailCheck size={24} />
          </span>
        </div>
        <Aviso tipo="ok">{resultado.mensaje}</Aviso>
        <Link to="/login" className="btn btn-primario btn-bloque">
          Ir a iniciar sesión
        </Link>
      </AuthLayout>
    )
  }

  return (
    <AuthLayout titulo="Creá tu cuenta" bajada="Empezá a ordenar tus finanzas en minutos.">
      <form onSubmit={onSubmit} className="pila" noValidate>
        <Campo label="Nombre de usuario">
          <input className="input" value={nombre} onChange={(e) => setNombre(e.target.value)} maxLength={100} autoComplete="name" />
        </Campo>
        <Campo label="Correo electrónico">
          <input className="input" type="email" autoComplete="email" placeholder="email@ejemplo.com" value={email} onChange={(e) => setEmail(e.target.value)} />
        </Campo>
        <Campo label="Contraseña">
          <input className="input" type="password" autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} />
        </Campo>
        <RequisitosPassword password={password} />
        <Campo label="Confirmación de contraseña">
          <input className="input" type="password" autoComplete="new-password" value={confirmacion} onChange={(e) => setConfirmacion(e.target.value)} />
        </Campo>
        <label className="check">
          <input type="checkbox" checked={aceptaTerminos} onChange={(e) => setAceptaTerminos(e.target.checked)} />
          <span>
            Acepto los{' '}
            <Link to="/terminos" target="_blank" rel="noopener">
              términos y condiciones
            </Link>{' '}
            y la{' '}
            <Link to="/privacidad" target="_blank" rel="noopener">
              política de privacidad
            </Link>
          </span>
        </label>
        {resultado && <Aviso tipo="error">{resultado.mensaje}</Aviso>}
        {puedeReenviar && (
          <button type="button" className="btn btn-secundario btn-bloque" onClick={() => void reenviar()}>
            Reenviar correo de confirmación
          </button>
        )}
        <button type="submit" className="btn btn-primario btn-bloque" disabled={enviando}>
          {enviando ? 'Creando…' : 'Crear cuenta'}
        </button>
        <p className="muted" style={{ textAlign: 'center' }}>
          ¿Ya tenés cuenta? <Link to="/login">Iniciá sesión</Link>
        </p>
      </form>
    </AuthLayout>
  )
}
