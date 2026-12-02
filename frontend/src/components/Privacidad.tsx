import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { Download, Trash2 } from 'lucide-react'
import { ApiError, auth, mensajeDeError } from '../api/client.ts'
import { useAuth } from '../auth/useAuth.ts'
import Aviso, { type TipoAviso } from './Aviso.tsx'
import { Campo, Card } from './ui.tsx'
import { useConfirmar } from '../hooks/useConfirmar.ts'

type Msg = { tipo: TipoAviso; texto: string } | null

// CU-15 paso 3 (texto del TP)
export const AVISO_BAJA =
  'Esta acción eliminará permanentemente su cuenta y todos sus datos financieros. Esta operación es irreversible. ¿Desea continuar?'

/** Fase 8: derecho de acceso (Ley 25.326). Descarga todos los datos en JSON. */
export function ExportarDatos() {
  const [msg, setMsg] = useState<Msg>(null)
  const [bajando, setBajando] = useState(false)

  async function exportar() {
    setBajando(true)
    setMsg(null)
    try {
      await auth.exportarDatos()
      setMsg({ tipo: 'ok', texto: 'Descargamos un archivo JSON con todos tus datos.' })
    } catch (err) {
      setMsg({ tipo: 'error', texto: mensajeDeError(err) })
    } finally {
      setBajando(false)
    }
  }

  return (
    <Card eyebrow="Privacidad" titulo="Descargar tus datos" etiqueta="Descargar tus datos">
      <div className="pila" style={{ maxWidth: 560 }}>
        <p className="muted">
          Un archivo JSON con tu perfil, cuentas, movimientos, reglas, escenarios, proyecciones y alertas. Para un listado
          de movimientos para Excel, usá «Exportar» en Movimientos.
        </p>
        {msg && <Aviso tipo={msg.tipo}>{msg.texto}</Aviso>}
        <div>
          <button type="button" className="btn btn-secundario" onClick={() => void exportar()} disabled={bajando}>
            <Download size={16} /> {bajando ? 'Preparando…' : 'Descargar mis datos'}
          </button>
        </div>
        <p className="muted">
          Cómo tratamos tus datos: <Link to="/privacidad">política de privacidad</Link> ·{' '}
          <Link to="/terminos">términos y condiciones</Link>
        </p>
      </div>
    </Card>
  )
}

type Paso = { kind: 'inicio' } | { kind: 'password' } | { kind: 'codigo'; desafio: string }

/** CU-15: eliminar la cuenta con doble confirmación (contraseña y código por correo). */
export function EliminarCuenta() {
  const confirmar = useConfirmar()
  const { usuario, terminarSesion } = useAuth()
  const [paso, setPaso] = useState<Paso>({ kind: 'inicio' })
  const [password, setPassword] = useState('')
  const [codigo, setCodigo] = useState('')
  const [msg, setMsg] = useState<Msg>(null)
  const [enviando, setEnviando] = useState(false)

  if (usuario?.rol === 'DEMO') return null

  function cancelar() {
    // A1: se descarta el proceso y la cuenta queda igual.
    setPaso({ kind: 'inicio' })
    setPassword('')
    setCodigo('')
    setMsg(null)
  }

  async function empezar() {
    const ok = await confirmar({ titulo: 'Eliminar cuenta', mensaje: AVISO_BAJA, confirmar: 'Continuar' })
    if (ok) {
      setMsg(null)
      setPaso({ kind: 'password' })
    }
  }

  async function enviarPassword(e: FormEvent) {
    e.preventDefault()
    setEnviando(true)
    setMsg(null)
    try {
      const r = await auth.solicitarBaja(password)
      setPassword('')
      setPaso({ kind: 'codigo', desafio: r.desafio_id })
      setMsg({ tipo: 'info', texto: r.mensaje })
    } catch (err) {
      // A6: el desafío existe aunque el correo no haya salido; se puede pedir el reenvío.
      const desafio = err instanceof ApiError ? err.body?.desafio_id : undefined
      if (desafio) {
        setPassword('')
        setPaso({ kind: 'codigo', desafio })
      }
      setMsg({ tipo: 'error', texto: mensajeDeError(err) })
    } finally {
      setEnviando(false)
    }
  }

  async function enviarCodigo(e: FormEvent, desafio: string) {
    e.preventDefault()
    setEnviando(true)
    setMsg(null)
    try {
      const r = await auth.confirmarBaja(desafio, codigo.trim())
      // Pasos 11 y 12: las sesiones ya se borraron con la cuenta; la ruta protegida lleva al
      // login, que muestra el mensaje final.
      terminarSesion(r.mensaje)
    } catch (err) {
      setCodigo('')
      // A4: el código venció y ya se envió otro; A3: inválido.
      setMsg({ tipo: err instanceof ApiError && err.status === 410 ? 'info' : 'error', texto: mensajeDeError(err) })
      if (err instanceof ApiError && err.status === 429) setPaso({ kind: 'inicio' })
    } finally {
      setEnviando(false)
    }
  }

  async function reenviar(desafio: string) {
    setMsg(null)
    try {
      setMsg({ tipo: 'info', texto: (await auth.reenviarCodigoBaja(desafio)).mensaje })
    } catch (err) {
      setMsg({ tipo: 'error', texto: mensajeDeError(err) })
    }
  }

  return (
    <Card eyebrow="Zona de peligro" titulo="Eliminar cuenta" etiqueta="Eliminar cuenta">
      <div className="pila" style={{ maxWidth: 560 }}>
        {paso.kind === 'inicio' && (
          <>
            <p className="muted">
              Borra tu cuenta y todos tus datos financieros de forma definitiva. Antes podés descargar tus datos.
            </p>
            {msg && <Aviso tipo={msg.tipo}>{msg.texto}</Aviso>}
            <div>
              <button type="button" className="btn btn-peligro" onClick={() => void empezar()}>
                <Trash2 size={16} /> Eliminar cuenta
              </button>
            </div>
          </>
        )}

        {paso.kind === 'password' && (
          <form className="pila" onSubmit={(e) => void enviarPassword(e)} noValidate>
            <p>Para continuar, ingresá tu contraseña actual. Te vamos a enviar un código de confirmación por correo.</p>
            <Campo label="Contraseña actual">
              <input
                className="input"
                type="password"
                autoComplete="current-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                autoFocus
              />
            </Campo>
            {msg && <Aviso tipo={msg.tipo}>{msg.texto}</Aviso>}
            <div className="fila envolver">
              <button type="submit" className="btn btn-peligro-lleno" disabled={enviando || !password}>
                {enviando ? 'Verificando…' : 'Continuar'}
              </button>
              <button type="button" className="btn btn-secundario" onClick={cancelar}>
                Cancelar
              </button>
            </div>
          </form>
        )}

        {paso.kind === 'codigo' && (
          <form className="pila" onSubmit={(e) => void enviarCodigo(e, paso.desafio)} noValidate>
            {msg && <Aviso tipo={msg.tipo}>{msg.texto}</Aviso>}
            <Campo label="Código de confirmación">
              <input
                className="input"
                inputMode="numeric"
                autoComplete="one-time-code"
                maxLength={6}
                value={codigo}
                onChange={(e) => setCodigo(e.target.value.replace(/\D/g, ''))}
                autoFocus
              />
            </Campo>
            <div className="fila envolver">
              <button type="submit" className="btn btn-peligro-lleno" disabled={enviando || codigo.length !== 6}>
                {enviando ? 'Eliminando…' : 'Eliminar definitivamente'}
              </button>
              <button type="button" className="btn btn-secundario" onClick={() => void reenviar(paso.desafio)}>
                Reenviar código
              </button>
              <button type="button" className="btn btn-fantasma" onClick={cancelar}>
                Cancelar
              </button>
            </div>
          </form>
        )}
      </div>
    </Card>
  )
}
