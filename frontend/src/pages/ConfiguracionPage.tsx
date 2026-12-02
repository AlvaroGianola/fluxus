import { useState, type FormEvent } from 'react'
import { useSearchParams } from 'react-router-dom'
import { CreditCard, Landmark, Plus, Star, Trash2 } from 'lucide-react'
import { auth, finanzas, mensajeDeError, type Moneda, type TipoCuenta } from '../api/client.ts'
import { passwordValida } from '../auth/politica.ts'
import { useAuth } from '../auth/useAuth.ts'
import Aviso, { type TipoAviso } from '../components/Aviso.tsx'
import { useConfirmar } from '../hooks/useConfirmar.ts'
import ConfigCategorizacion from '../components/ConfigCategorizacion.tsx'
import { EliminarCuenta, ExportarDatos } from '../components/Privacidad.tsx'
import RequisitosPassword from '../components/RequisitosPassword.tsx'
import { Campo, Card, Drawer, Esqueleto, Vacio } from '../components/ui.tsx'
import { useCarga } from '../hooks/useCarga.ts'
import { ETIQUETA_TIPO_CUENTA, MONEDAS, formatearMonto } from '../utils/formato.ts'

type Tab = 'perfil' | 'seguridad' | 'cuentas' | 'categorizacion' | 'privacidad'
type Msg = { tipo: TipoAviso; texto: string } | null
const TABS: [Tab, string][] = [
  ['perfil', 'Perfil'],
  ['seguridad', 'Seguridad'],
  ['cuentas', 'Cuentas'],
  ['categorizacion', 'Categorización'],
  ['privacidad', 'Privacidad'],
]

export default function ConfiguracionPage() {
  const [params, setParams] = useSearchParams()
  const tab = (TABS.find(([t]) => t === params.get('tab'))?.[0] ?? 'perfil') as Tab

  return (
    <>
      <div className="encabezado">
        <p>Administrá tus datos, tu contraseña, tus cuentas, la categorización automática y tu privacidad.</p>
      </div>
      <div className="tabs" role="tablist">
        {TABS.map(([t, texto]) => (
          <button key={t} type="button" role="tab" aria-selected={tab === t} onClick={() => setParams({ tab: t })}>
            {texto}
          </button>
        ))}
      </div>
      {tab === 'perfil' && <Perfil />}
      {tab === 'seguridad' && (
        <>
          <Seguridad />
          <PreferenciasAlertas />
        </>
      )}
      {tab === 'cuentas' && <Cuentas />}
      {tab === 'categorizacion' && <ConfigCategorizacion />}
      {tab === 'privacidad' && (
        <>
          <ExportarDatos />
          <EliminarCuenta />
        </>
      )}
    </>
  )
}

/** CU-18 (agregado): editar el nombre. */
function Perfil() {
  const { usuario, actualizarUsuario } = useAuth()
  const [nombre, setNombre] = useState(usuario?.nombre ?? '')
  const [msg, setMsg] = useState<Msg>(null)

  async function guardar(e: FormEvent) {
    e.preventDefault()
    try {
      const r = await auth.actualizarPerfil({ nombre })
      actualizarUsuario(r.usuario)
      setMsg({ tipo: 'ok', texto: r.mensaje })
    } catch (err) {
      setMsg({ tipo: 'error', texto: mensajeDeError(err) })
    }
  }

  return (
    <Card eyebrow="Perfil" titulo="Tus datos" className="pila" etiqueta="Perfil">
      <form onSubmit={guardar} className="pila" style={{ maxWidth: 520 }}>
        <Campo label="Nombre">
          <input className="input" value={nombre} maxLength={100} onChange={(e) => setNombre(e.target.value)} />
        </Campo>
        <Campo label="Correo electrónico" ayuda="(no se puede cambiar)">
          <input className="input" value={usuario?.email ?? ''} readOnly />
        </Campo>
        {msg && <Aviso tipo={msg.tipo}>{msg.texto}</Aviso>}
        <div>
          <button type="submit" className="btn btn-primario">
            Guardar cambios
          </button>
        </div>
      </form>
    </Card>
  )
}

/** CU-17 (agregado): cambiar la contraseña con la actual. */
function Seguridad() {
  const [actual, setActual] = useState('')
  const [nueva, setNueva] = useState('')
  const [confirmacion, setConfirmacion] = useState('')
  const [msg, setMsg] = useState<Msg>(null)

  async function cambiar(e: FormEvent) {
    e.preventDefault()
    if (!passwordValida(nueva) || nueva !== confirmacion) {
      setMsg({
        tipo: 'error',
        texto:
          'La contraseña debe tener al menos 8 caracteres, con mayúsculas, minúsculas y al menos un número, y coincidir con la confirmación.',
      })
      return
    }
    try {
      const r = await auth.cambiarPassword(actual, nueva, confirmacion)
      setMsg({ tipo: 'ok', texto: r.mensaje })
      setActual('')
      setNueva('')
      setConfirmacion('')
    } catch (err) {
      setMsg({ tipo: 'error', texto: mensajeDeError(err) })
    }
  }

  return (
    <Card eyebrow="Seguridad" titulo="Cambiar contraseña" etiqueta="Seguridad">
      <form onSubmit={cambiar} className="pila" style={{ maxWidth: 520 }} noValidate>
        <Campo label="Contraseña actual">
          <input className="input" type="password" autoComplete="current-password" value={actual} onChange={(e) => setActual(e.target.value)} />
        </Campo>
        <Campo label="Nueva contraseña">
          <input className="input" type="password" autoComplete="new-password" value={nueva} onChange={(e) => setNueva(e.target.value)} />
        </Campo>
        <RequisitosPassword password={nueva} />
        <Campo label="Confirmación de la nueva contraseña">
          <input className="input" type="password" autoComplete="new-password" value={confirmacion} onChange={(e) => setConfirmacion(e.target.value)} />
        </Campo>
        <p className="muted">Al cambiarla cerramos las sesiones abiertas en otros dispositivos.</p>
        {msg && <Aviso tipo={msg.tipo}>{msg.texto}</Aviso>}
        <div>
          <button type="submit" className="btn btn-primario">
            Actualizar contraseña
          </button>
        </div>
      </form>
    </Card>
  )
}

/** Fase 5 (H0013): recibir por correo las alertas de severidad alta y crítica. */
function PreferenciasAlertas() {
  const { usuario, actualizarUsuario } = useAuth()
  const [msg, setMsg] = useState<Msg>(null)
  const activo = usuario?.alertas_correo ?? true

  async function cambiar(valor: boolean) {
    try {
      const r = await auth.actualizarPerfil({ alertas_correo: valor })
      actualizarUsuario(r.usuario)
      setMsg({
        tipo: 'ok',
        texto: valor
          ? 'Vas a recibir las alertas críticas por correo.'
          : 'Dejaste de recibir alertas por correo. Las vas a seguir viendo en la app.',
      })
    } catch (err) {
      setMsg({ tipo: 'error', texto: mensajeDeError(err) })
    }
  }

  return (
    <Card eyebrow="Notificaciones" titulo="Alertas de quiebre de caja" etiqueta="Alertas por correo">
      <div className="pila" style={{ maxWidth: 520 }}>
        <label className="check">
          <input type="checkbox" checked={activo} onChange={(e) => void cambiar(e.target.checked)} />
          <span>
            <strong>Recibir por correo las alertas de severidad alta y crítica</strong>
            <br />
            Saldo negativo, quiebre de caja proyectado o déficits recurrentes. Las demás alertas se muestran solo en la
            app.
          </span>
        </label>
        {msg && <Aviso tipo={msg.tipo}>{msg.texto}</Aviso>}
      </div>
    </Card>
  )
}

/** Gestión de cuentas (agregada en la Fase 3). */
function Cuentas() {
  const confirmar = useConfirmar()
  const { datos: cuentas, error, recargar } = useCarga(() => finanzas.cuentas())
  const [msg, setMsg] = useState<Msg>(null)
  const [nueva, setNueva] = useState(false)

  async function accion(fn: () => Promise<{ mensaje: string }>) {
    setMsg(null)
    try {
      setMsg({ tipo: 'ok', texto: (await fn()).mensaje })
      await recargar()
    } catch (err) {
      setMsg({ tipo: 'error', texto: mensajeDeError(err) })
    }
  }

  return (
    <Card
      eyebrow="Cuentas"
      titulo="Tus cuentas y tarjetas"
      etiqueta="Cuentas"
      acciones={
        <button type="button" className="btn btn-primario btn-chico" onClick={() => setNueva(true)}>
          <Plus size={15} /> Nueva cuenta
        </button>
      }
    >
      <div className="pila">
        {msg && <Aviso tipo={msg.tipo}>{msg.texto}</Aviso>}
        {error && <Aviso tipo="error">{error}</Aviso>}
        {!cuentas && !error && <Esqueleto alto={120} />}
        {cuentas?.length === 0 && (
          <Vacio icono={<Landmark size={22} />}>
            <p>Todavía no tenés cuentas registradas.</p>
          </Vacio>
        )}
        <ul className="lista-cuentas">
          {cuentas?.map((c) => (
            <li key={c.id} className="item-cuenta">
              <span className="icon-box suave">
                {c.tipo.startsWith('TARJETA') ? <CreditCard size={17} /> : <Landmark size={17} />}
              </span>
              <div style={{ minWidth: 0 }}>
                <strong style={{ display: 'block' }}>
                  {c.alias} {c.es_principal && <span className="badge info">Principal</span>}
                </strong>
                <span className="muted">
                  {ETIQUETA_TIPO_CUENTA[c.tipo]} · {c.moneda}
                </span>
              </div>
              <div className="saldos">
                {c.saldos.map((s) => (
                  <div key={s.moneda} className={Number(s.saldo) < 0 ? 'negativo' : ''}>
                    {formatearMonto(s.saldo, s.moneda)}
                  </div>
                ))}
              </div>
              <div className="fila" style={{ gap: '0.25rem' }}>
                {!c.es_principal && (
                  <button
                    type="button"
                    className="btn btn-fantasma btn-icono"
                    aria-label={`Hacer principal ${c.alias}`}
                    title="Hacer principal"
                    onClick={() => void accion(() => finanzas.actualizarCuenta(c.id, { es_principal: true }))}
                  >
                    <Star size={15} />
                  </button>
                )}
                <button
                  type="button"
                  className="btn btn-fantasma btn-icono"
                  aria-label={`Eliminar ${c.alias}`}
                  title="Eliminar o archivar"
                  onClick={() => {
                    void confirmar({
                      titulo: 'Eliminar cuenta',
                      mensaje: `¿Eliminar o archivar la cuenta "${c.alias}"?`,
                      confirmar: 'Eliminar o archivar',
                    }).then(async (ok) => {
                      if (ok) await accion(() => finanzas.eliminarCuenta(c.id))
                    })
                  }}
                >
                  <Trash2 size={15} />
                </button>
              </div>
            </li>
          ))}
        </ul>
      </div>
      {nueva && (
        <Drawer titulo="Nueva cuenta" descripcion="Caja de ahorro, cuenta corriente o tarjeta." onCerrar={() => setNueva(false)}>
          <NuevaCuenta
            onLista={async (mensaje) => {
              setNueva(false)
              setMsg({ tipo: 'ok', texto: mensaje })
              await recargar()
            }}
          />
        </Drawer>
      )}
    </Card>
  )
}

function NuevaCuenta({ onLista }: { onLista: (mensaje: string) => void }) {
  const [alias, setAlias] = useState('')
  const [tipo, setTipo] = useState<TipoCuenta>('CAJA_AHORRO')
  const [moneda, setMoneda] = useState<Moneda>('ARS')
  const [saldoInicial, setSaldoInicial] = useState('')
  const [error, setError] = useState<string | null>(null)

  async function crear(e: FormEvent) {
    e.preventDefault()
    setError(null)
    try {
      const r = await finanzas.crearCuenta({ alias, tipo, moneda, saldo_inicial: saldoInicial.trim() || undefined })
      onLista(r.mensaje)
    } catch (err) {
      setError(mensajeDeError(err))
    }
  }

  return (
    <form onSubmit={crear} className="pila">
      <Campo label="Alias">
        <input className="input" value={alias} onChange={(e) => setAlias(e.target.value)} maxLength={100} placeholder="Ej.: Caja de ahorro Banco" required />
      </Campo>
      <div className="grilla-form">
        <Campo label="Tipo">
          <select className="select" value={tipo} onChange={(e) => setTipo(e.target.value as TipoCuenta)}>
            {Object.entries(ETIQUETA_TIPO_CUENTA).map(([v, t]) => (
              <option key={v} value={v}>
                {t}
              </option>
            ))}
          </select>
        </Campo>
        <Campo label="Moneda">
          <select className="select" value={moneda} onChange={(e) => setMoneda(e.target.value as Moneda)}>
            {MONEDAS.map((m) => (
              <option key={m}>{m}</option>
            ))}
          </select>
        </Campo>
      </div>
      <Campo label="Saldo inicial" ayuda="(opcional; negativo para deudas de tarjeta)">
        <input className="input num" inputMode="decimal" value={saldoInicial} onChange={(e) => setSaldoInicial(e.target.value)} placeholder="0,00" />
      </Campo>
      {error && <Aviso tipo="error">{error}</Aviso>}
      <button type="submit" className="btn btn-primario btn-bloque">
        Crear cuenta
      </button>
    </form>
  )
}
