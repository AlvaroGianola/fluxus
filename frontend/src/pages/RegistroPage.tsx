import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { auth, mensajeDeError } from '../api/client.ts'
import { chequearPassword, emailConFormato, passwordValida } from '../auth/politica.ts'
import Aviso from '../components/Aviso.tsx'

const MSG_A1 =
  'Los datos ingresados no son válidos. Verifique el formato del correo y los requisitos de la contraseña.'

export default function RegistroPage() {
  const [nombre, setNombre] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirmacion, setConfirmacion] = useState('')
  const [enviando, setEnviando] = useState(false)
  const [resultado, setResultado] = useState<{ ok: boolean; mensaje: string } | null>(null)
  const [puedeReenviar, setPuedeReenviar] = useState(false)

  const chequeo = chequearPassword(password)

  async function onSubmit(e: FormEvent) {
    e.preventDefault()
    setResultado(null)
    // Validación local (paso 4 del CU-12); la API vuelve a validar todo.
    if (
      !nombre.trim() ||
      !emailConFormato(email) ||
      !passwordValida(password) ||
      password !== confirmacion
    ) {
      setResultado({ ok: false, mensaje: MSG_A1 })
      return
    }
    setEnviando(true)
    try {
      const r = await auth.registro({
        nombre,
        email,
        password,
        password_confirmacion: confirmacion,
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
      const r = await auth.reenviar(email)
      setResultado({ ok: true, mensaje: r.mensaje })
      setPuedeReenviar(false)
    } catch (err) {
      setResultado({ ok: false, mensaje: mensajeDeError(err) })
    }
  }

  if (resultado?.ok) {
    return (
      <main className="tarjeta">
        <h1>Revisá tu correo</h1>
        <Aviso tipo="ok">{resultado.mensaje}</Aviso>
        <p>
          <Link to="/login">Ir a iniciar sesión</Link>
        </p>
      </main>
    )
  }

  return (
    <main className="tarjeta">
      <h1>Crear cuenta</h1>
      <form onSubmit={onSubmit} noValidate>
        <label>
          Nombre de usuario
          <input value={nombre} onChange={(e) => setNombre(e.target.value)} maxLength={100} />
        </label>
        <label>
          Correo electrónico
          <input
            type="email"
            autoComplete="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
        </label>
        <label>
          Contraseña
          <input
            type="password"
            autoComplete="new-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
        </label>
        <ul className="requisitos" aria-label="Requisitos de la contraseña">
          <li className={chequeo.largo ? 'cumple' : ''}>Al menos 8 caracteres</li>
          <li className={chequeo.mayuscula ? 'cumple' : ''}>Una mayúscula</li>
          <li className={chequeo.minuscula ? 'cumple' : ''}>Una minúscula</li>
          <li className={chequeo.numero ? 'cumple' : ''}>Un número</li>
        </ul>
        <label>
          Confirmación de contraseña
          <input
            type="password"
            autoComplete="new-password"
            value={confirmacion}
            onChange={(e) => setConfirmacion(e.target.value)}
          />
        </label>
        {resultado && <Aviso tipo="error">{resultado.mensaje}</Aviso>}
        {puedeReenviar && (
          <button type="button" className="secundario" onClick={reenviar}>
            Reenviar correo de confirmación
          </button>
        )}
        <button type="submit" disabled={enviando}>
          {enviando ? 'Creando…' : 'Crear cuenta'}
        </button>
      </form>
      <p>
        ¿Ya tenés cuenta? <Link to="/login">Iniciá sesión</Link>
      </p>
    </main>
  )
}
