// Piezas de UI de las alertas (CU-06) y notificaciones (H0013).
import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { AlertOctagon, AlertTriangle, Bell, Info, ShieldCheck } from 'lucide-react'
import { EVENTO_DATOS, prospectiva, type Notificacion, type Severidad } from '../api/client.ts'
import { SEVERIDAD } from '../utils/alertas.ts'
import { formatearFecha } from '../utils/formato.ts'

export function IconoSeveridad({ severidad, size = 18 }: { severidad: Severidad; size?: number }) {
  if (severidad === 'CRITICA' || severidad === 'ALTA') return <AlertOctagon size={size} />
  if (severidad === 'MEDIA') return <AlertTriangle size={size} />
  if (severidad === 'BAJA') return <Info size={size} />
  return <ShieldCheck size={size} />
}

/** Campana de notificaciones de la barra superior (prototipo "Dashboard financiero"). */
export function Campana() {
  const navigate = useNavigate()
  const [abierto, setAbierto] = useState(false)
  const [items, setItems] = useState<Notificacion[]>([])
  const [noLeidas, setNoLeidas] = useState(0)
  const ref = useRef<HTMLDivElement>(null)

  async function cargar() {
    try {
      const r = await prospectiva.notificaciones()
      setItems(r.items)
      setNoLeidas(r.no_leidas)
    } catch {
      // La campana es secundaria: si falla, el resto de la pantalla sigue (CU-08).
    }
  }

  useEffect(() => {
    void cargar()
    const recargar = () => void cargar()
    window.addEventListener(EVENTO_DATOS, recargar)
    const intervalo = window.setInterval(recargar, 60_000)
    return () => {
      window.removeEventListener(EVENTO_DATOS, recargar)
      window.clearInterval(intervalo)
    }
  }, [])

  useEffect(() => {
    if (!abierto) return
    const fuera = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) setAbierto(false)
    }
    document.addEventListener('mousedown', fuera)
    return () => document.removeEventListener('mousedown', fuera)
  }, [abierto])

  async function abrir(n: Notificacion) {
    setAbierto(false)
    if (!n.leida) {
      await prospectiva.leerNotificacion(n.id).catch(() => undefined)
      void cargar()
    }
    navigate('/alertas')
  }

  async function leerTodas() {
    await prospectiva.leerTodasNotificaciones().catch(() => undefined)
    void cargar()
  }

  return (
    <div className="usuario-menu" ref={ref}>
      <button
        type="button"
        className="btn btn-secundario campana"
        aria-haspopup="menu"
        aria-expanded={abierto}
        aria-label={noLeidas ? `Notificaciones: ${noLeidas} sin leer` : 'Notificaciones'}
        onClick={() => setAbierto(!abierto)}
      >
        <Bell size={16} />
        <span className="ocultar-movil">Notificaciones</span>
        {noLeidas > 0 && <span className="contador">{noLeidas > 9 ? '9+' : noLeidas}</span>}
      </button>
      {abierto && (
        <div className="menu menu-notificaciones" role="menu">
          <div className="fila entre menu-cabecera">
            <strong>Notificaciones</strong>
            {noLeidas > 0 && (
              <button type="button" className="link-boton" onClick={() => void leerTodas()}>
                Marcar todas como leídas
              </button>
            )}
          </div>
          {items.length === 0 && (
            <p className="muted" style={{ padding: '0.75rem' }}>
              No tenés notificaciones.
            </p>
          )}
          {items.map((n) => {
            const sev = n.data?.severidad ?? 'INFO'
            return (
              <button
                key={n.id}
                type="button"
                role="menuitem"
                className={`notificacion ${n.leida ? '' : 'no-leida'}`}
                onClick={() => void abrir(n)}
              >
                <span className={`icono-sev ${SEVERIDAD[sev].tono}`}>
                  <IconoSeveridad severidad={sev} size={15} />
                </span>
                <span style={{ minWidth: 0 }}>
                  <strong>{n.titulo}</strong>
                  <small>{formatearFecha(n.fecha_creacion)}</small>
                </span>
              </button>
            )
          })}
        </div>
      )}
    </div>
  )
}
