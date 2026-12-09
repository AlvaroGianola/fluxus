import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { Navigate } from 'react-router-dom'
import { Database, Gauge, UserPlus, Users } from 'lucide-react'
import {
  admin,
  mensajeDeError,
  type EstadoUsuario,
  type MetricasAdmin,
  type PaginaUsuarios,
  type UsuarioAdmin,
} from '../api/client.ts'
import { useAuth } from '../auth/useAuth.ts'
import Aviso, { type TipoAviso } from '../components/Aviso.tsx'
import { Card, Kpi } from '../components/ui.tsx'
import { useConfirmar } from '../hooks/useConfirmar.ts'
import { formatearFecha } from '../utils/formato.ts'

const POR_PAGINA = 20

const ESTADOS: Record<EstadoUsuario, { etiqueta: string; tono: string }> = {
  ACTIVO: { etiqueta: 'Activo', tono: 'ok' },
  PENDIENTE_VALIDACION: { etiqueta: 'Pendiente', tono: 'info' },
  SUSPENDIDO: { etiqueta: 'Suspendido', tono: 'peligro' },
  INACTIVO: { etiqueta: 'Inactivo', tono: '' },
  ELIMINADO: { etiqueta: 'Eliminado', tono: '' },
}

function megas(bytes: number | null): string {
  return bytes == null ? '—' : `${(bytes / 1024 / 1024).toFixed(1)} MB`
}

const numero = (n: number) => n.toLocaleString('es-AR')

/** Fase 9 (ADR-0019): panel de administración. Solo datos de cuenta, nunca financieros. */
export default function AdminPage() {
  const { usuario } = useAuth()
  if (usuario?.rol !== 'ADMIN') return <Navigate to="/" replace />
  return <Panel yo={usuario.id} />
}

function Panel({ yo }: { yo: string }) {
  const confirmar = useConfirmar()
  const [metricas, setMetricas] = useState<MetricasAdmin | null>(null)
  const [pagina, setPagina] = useState<PaginaUsuarios | null>(null)
  const [q, setQ] = useState('')
  const [filtros, setFiltros] = useState({ q: '', estado: '', desplazamiento: 0 })
  const [msg, setMsg] = useState<{ tipo: TipoAviso; texto: string } | null>(null)

  const cargar = useCallback(() => {
    void admin
      .metricas()
      .then(setMetricas)
      .catch((e: unknown) => setMsg({ tipo: 'error', texto: mensajeDeError(e) }))
    void admin
      .usuarios({ ...filtros, limite: POR_PAGINA })
      .then(setPagina)
      .catch((e: unknown) => setMsg({ tipo: 'error', texto: mensajeDeError(e) }))
  }, [filtros])

  useEffect(cargar, [cargar])

  function buscar(e: FormEvent) {
    e.preventDefault()
    setFiltros((f) => ({ ...f, q: q.trim(), desplazamiento: 0 }))
  }

  async function cambiarEstado(u: UsuarioAdmin, accion: 'suspender' | 'reactivar') {
    const suspender = accion === 'suspender'
    const ok = await confirmar({
      titulo: suspender ? 'Suspender usuario' : 'Reactivar usuario',
      mensaje: suspender
        ? `${u.email} no va a poder iniciar sesión y se cierran todas sus sesiones. Sus datos se conservan. Le avisamos por correo.`
        : `${u.email} va a poder volver a iniciar sesión. Le avisamos por correo.`,
      confirmar: suspender ? 'Suspender' : 'Reactivar',
      peligro: suspender,
    })
    if (!ok) return
    setMsg(null)
    try {
      const r = await (suspender ? admin.suspender(u.id) : admin.reactivar(u.id))
      setMsg({ tipo: 'ok', texto: r.mensaje })
      cargar()
    } catch (e) {
      setMsg({ tipo: 'error', texto: mensajeDeError(e) })
    }
  }

  const m = metricas?.usuarios
  const desde = filtros.desplazamiento
  return (
    <div className="pila">
      <div className="kpis">
        <Kpi label="Usuarios" valor={m ? numero(m.total) : '—'} icono={<Users size={18} />} color="indigo" cargando={!m}
          badge={m ? `${numero(m.por_estado.ACTIVO ?? 0)} activos` : undefined} badgeTono="ok" />
        <Kpi label="Registros (7 días)" valor={m ? numero(m.registros_7d) : '—'} icono={<UserPlus size={18} />} color="teal"
          cargando={!m} badge={m ? `${numero(m.registros_30d)} en 30 días` : undefined} />
        <Kpi label="Ingresaron (7 días)" valor={m ? numero(m.activos_7d) : '—'} icono={<Gauge size={18} />} color="verde"
          cargando={!m} badge={m && m.cerca_de_cuota > 0 ? `${m.cerca_de_cuota} cerca de una cuota` : undefined} badgeTono="alerta" />
        <Kpi label="Base de datos" valor={metricas ? megas(metricas.base_bytes) : '—'} icono={<Database size={18} />}
          color="pizarra" cargando={!metricas}
          badge={metricas ? (metricas.registro_abierto ? 'Registro abierto' : 'Registro cerrado') : undefined}
          badgeTono={metricas?.registro_abierto ? 'ok' : 'alerta'} />
      </div>

      <Card eyebrow="Administración" titulo="Usuarios" etiqueta="Usuarios">
        <div className="pila">
          <p className="muted">
            Solo datos de la cuenta y cantidades. Los movimientos y montos de cada persona no son visibles desde acá.
          </p>
          <form className="fila envolver" onSubmit={buscar} role="search">
            <input className="input" style={{ maxWidth: 320 }} placeholder="Buscar por email o nombre" aria-label="Buscar usuarios"
              value={q} onChange={(e) => setQ(e.target.value)} maxLength={100} />
            <select className="input" style={{ maxWidth: 200 }} aria-label="Filtrar por estado" value={filtros.estado}
              onChange={(e) => setFiltros((f) => ({ ...f, estado: e.target.value, desplazamiento: 0 }))}>
              <option value="">Todos los estados</option>
              {(Object.keys(ESTADOS) as EstadoUsuario[]).map((e) => (
                <option key={e} value={e}>{ESTADOS[e].etiqueta}</option>
              ))}
            </select>
            <button type="submit" className="btn btn-secundario">Buscar</button>
          </form>
          {msg && <Aviso tipo={msg.tipo}>{msg.texto}</Aviso>}
          <div className="tabla-marco">
            <table>
              <thead>
                <tr>
                  <th>Usuario</th>
                  <th>Estado</th>
                  <th>Alta</th>
                  <th>Último ingreso</th>
                  <th className="derecha">Cuentas</th>
                  <th className="derecha">Movimientos</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {pagina?.items.map((u) => (
                  <tr key={u.id}>
                    <td>
                      <span className="desc">{u.nombre}</span>
                      {u.rol === 'ADMIN' && <span className="badge oscuro" style={{ marginLeft: 6 }}>Admin</span>}
                      <br />
                      <span className="muted">{u.email}</span>
                    </td>
                    <td><span className={`badge ${ESTADOS[u.estado]?.tono ?? ''}`}>{ESTADOS[u.estado]?.etiqueta ?? u.estado}</span></td>
                    <td>{formatearFecha(u.fecha_registro)}</td>
                    <td>{u.ultimo_login ? formatearFecha(u.ultimo_login) : '—'}</td>
                    <td className="derecha">{numero(u.cuentas)}</td>
                    <td className="derecha">{numero(u.movimientos)}</td>
                    <td className="derecha">
                      {u.estado === 'ACTIVO' && u.rol !== 'ADMIN' && u.id !== yo && (
                        <button type="button" className="btn btn-secundario" onClick={() => void cambiarEstado(u, 'suspender')}
                          aria-label={`Suspender a ${u.email}`}>
                          Suspender
                        </button>
                      )}
                      {u.estado === 'SUSPENDIDO' && (
                        <button type="button" className="btn btn-secundario" onClick={() => void cambiarEstado(u, 'reactivar')}
                          aria-label={`Reactivar a ${u.email}`}>
                          Reactivar
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
                {pagina && pagina.items.length === 0 && (
                  <tr><td colSpan={7} className="muted">No hay usuarios con esos filtros.</td></tr>
                )}
              </tbody>
            </table>
          </div>
          {pagina && pagina.total > POR_PAGINA && (
            <div className="fila" style={{ justifyContent: 'space-between' }}>
              <span className="muted">
                {desde + 1}–{Math.min(desde + POR_PAGINA, pagina.total)} de {numero(pagina.total)}
              </span>
              <div className="fila">
                <button type="button" className="btn btn-secundario" disabled={desde === 0}
                  onClick={() => setFiltros((f) => ({ ...f, desplazamiento: Math.max(0, f.desplazamiento - POR_PAGINA) }))}>
                  Anterior
                </button>
                <button type="button" className="btn btn-secundario" disabled={desde + POR_PAGINA >= pagina.total}
                  onClick={() => setFiltros((f) => ({ ...f, desplazamiento: f.desplazamiento + POR_PAGINA }))}>
                  Siguiente
                </button>
              </div>
            </div>
          )}
        </div>
      </Card>
    </div>
  )
}
