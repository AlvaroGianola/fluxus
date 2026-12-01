// Componentes base del sistema de diseño (ver index.css).
import { useEffect, type ReactNode } from 'react'
import { ArrowDownLeft, ArrowLeftRight, ArrowUpRight, X } from 'lucide-react'
import type { Movimiento } from '../api/client.ts'
import { formatearMonto } from '../utils/formato.ts'

export function Card({
  titulo,
  eyebrow,
  acciones,
  oscura,
  className = '',
  children,
  etiqueta,
}: {
  titulo?: ReactNode
  eyebrow?: string
  acciones?: ReactNode
  oscura?: boolean
  className?: string
  children: ReactNode
  /** nombre accesible de la región */
  etiqueta?: string
}) {
  return (
    <section
      className={`card ${oscura ? 'card-oscura' : ''} ${className}`}
      aria-label={etiqueta ?? (typeof titulo === 'string' ? titulo : undefined)}
    >
      {(titulo || eyebrow || acciones) && (
        <header className="card-header">
          <div>
            {eyebrow && <span className="eyebrow-suave">{eyebrow}</span>}
            {titulo && <h2>{titulo}</h2>}
          </div>
          {acciones}
        </header>
      )}
      {children}
    </section>
  )
}

export function Kpi({
  label,
  valor,
  icono,
  color,
  badge,
  badgeTono,
  cargando,
}: {
  label: string
  valor: ReactNode
  icono: ReactNode
  color: 'teal' | 'verde' | 'rosa' | 'pizarra' | 'ambar' | 'indigo'
  badge?: string
  badgeTono?: 'ok' | 'peligro' | 'alerta' | 'info'
  cargando?: boolean
}) {
  return (
    <article className="card kpi" aria-label={label}>
      <span className="kpi-label">{label}</span>
      <span className={`icon-box ${color}`} aria-hidden>
        {icono}
      </span>
      {cargando ? (
        <span className="esqueleto" style={{ height: 30, width: '70%' }} />
      ) : (
        <span className="kpi-valor">{valor}</span>
      )}
      {badge && <span className={`badge ${badgeTono ?? ''}`}>{badge}</span>}
    </article>
  )
}

export function Campo({
  label,
  ayuda,
  children,
  className = '',
}: {
  label: string
  ayuda?: string
  children: ReactNode
  className?: string
}) {
  return (
    <label className={`campo ${className}`}>
      <span>
        {label} {ayuda && <span className="ayuda">{ayuda}</span>}
      </span>
      {children}
    </label>
  )
}

export function Drawer({
  titulo,
  descripcion,
  onCerrar,
  children,
  ancho,
}: {
  titulo: string
  descripcion?: string
  onCerrar: () => void
  children: ReactNode
  /** panel más ancho (para tablas, p. ej. la vista previa de una importación) */
  ancho?: boolean
}) {
  useEffect(() => {
    const esc = (e: KeyboardEvent) => e.key === 'Escape' && onCerrar()
    window.addEventListener('keydown', esc)
    return () => window.removeEventListener('keydown', esc)
  }, [onCerrar])

  return (
    <div className="drawer-fondo" onMouseDown={(e) => e.target === e.currentTarget && onCerrar()}>
      <aside className={`drawer ${ancho ? 'ancho' : ''}`} role="dialog" aria-modal="true" aria-label={titulo}>
        <header className="drawer-cabecera">
          <div>
            <h2>{titulo}</h2>
            {descripcion && <p>{descripcion}</p>}
          </div>
          <button type="button" className="btn btn-fantasma btn-icono" onClick={onCerrar} aria-label="Cerrar">
            <X size={18} />
          </button>
        </header>
        <div className="drawer-cuerpo">{children}</div>
      </aside>
    </div>
  )
}

export function Vacio({ icono, children }: { icono: ReactNode; children: ReactNode }) {
  return (
    <div className="vacio">
      <span className="icon-box suave" aria-hidden>
        {icono}
      </span>
      {children}
    </div>
  )
}

export function Esqueleto({ alto = 16, ancho = '100%' }: { alto?: number; ancho?: string | number }) {
  return <span className="esqueleto" style={{ display: 'block', height: alto, width: ancho }} />
}

/** Chip de categoría con su color. */
export function ChipCategoria({ nombre, color }: { nombre: string | null; color?: string | null }) {
  if (!nombre) return <span className="muted">—</span>
  return (
    <span className="chip">
      <span className="punto" style={color ? { background: color } : undefined} />
      {nombre}
    </span>
  )
}

const TIPOS = {
  INGRESO: { texto: 'Ingreso', Icono: ArrowUpRight, clase: 'positivo' },
  GASTO: { texto: 'Gasto', Icono: ArrowDownLeft, clase: 'negativo' },
  AJUSTE: { texto: 'Ajuste', Icono: ArrowLeftRight, clase: '' },
} as const

export function TipoMovimiento({ tipo }: { tipo: Movimiento['tipo'] }) {
  const t = TIPOS[tipo]
  return (
    <span className="tipo">
      <t.Icono size={15} className={t.clase} aria-hidden />
      {t.texto}
    </span>
  )
}

/** Monto con signo, color y flecha, como en los prototipos (↙ gasto, ↗ ingreso). */
export function MontoMovimiento({ m }: { m: Pick<Movimiento, 'tipo' | 'monto' | 'moneda'> }) {
  const negativo = m.tipo === 'GASTO' || Number(m.monto) < 0
  const t = TIPOS[m.tipo]
  const valor = m.tipo === 'GASTO' ? `-${formatearMonto(m.monto, m.moneda)}` : formatearMonto(m.monto, m.moneda)
  return (
    <span className={`monto ${negativo ? 'negativo' : 'positivo'}`}>
      <t.Icono size={14} aria-hidden />
      {valor}
    </span>
  )
}

const ORIGENES = {
  MODELO: { texto: 'Automática', clase: 'info' },
  REGLA: { texto: 'Regla', clase: 'ok' },
  HISTORIAL: { texto: 'Aprendida', clase: 'ok' },
  MANUAL: { texto: 'Manual', clase: '' },
  OTROS: { texto: 'Sin identificar', clase: 'alerta' },
} as const

/** Cómo se decidió la categoría (CU-05), como la columna "NLP" del prototipo. */
export function ChipOrigen({
  origen,
  confianza,
}: {
  origen?: keyof typeof ORIGENES | null
  confianza?: string | null
}) {
  if (!origen) return null
  const o = ORIGENES[origen]
  const pct = origen === 'MODELO' && confianza ? ` ${Math.round(Number(confianza) * 100)}%` : ''
  const titulo = {
    MODELO: 'Categoría asignada por el modelo NLP',
    REGLA: 'Categoría asignada por una de tus reglas',
    HISTORIAL: 'Aprendida de una corrección tuya anterior',
    MANUAL: 'Elegida por vos',
    OTROS: 'No se pudo identificar: quedó en Otros',
  }[origen]
  return (
    <span className={`badge ${o.clase}`} title={titulo}>
      {o.texto}
      {pct}
    </span>
  )
}
