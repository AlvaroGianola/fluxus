// Gráficos en SVG propio (sin librerías): torta de categorías y área de evolución.
import { formatearCompacto, formatearMonto } from '../utils/formato.ts'

const PALETA = ['#2563eb', '#7c3aed', '#14b8a6', '#f59e0b', '#ec4899', '#ef4444', '#64748b']

export interface Porcion {
  nombre: string
  valor: number
  color?: string | null
}

export function Donut({ datos, moneda }: { datos: Porcion[]; moneda: string }) {
  const total = datos.reduce((s, d) => s + d.valor, 0)
  const r = 54
  const c = 2 * Math.PI * r
  let acumulado = 0
  return (
    <svg viewBox="0 0 160 160" width="100%" style={{ maxWidth: 190 }} role="img" aria-label="Gastos por categoría">
      <circle cx="80" cy="80" r={r} fill="none" stroke="#eef0f6" strokeWidth="22" />
      {total > 0 &&
        datos.map((d, i) => {
          const largo = (d.valor / total) * c
          const separacion = datos.length > 1 ? 2 : 0
          const seg = (
            <circle
              key={d.nombre}
              cx="80"
              cy="80"
              r={r}
              fill="none"
              stroke={d.color || PALETA[i % PALETA.length]}
              strokeWidth="22"
              strokeDasharray={`${Math.max(largo - separacion, 0)} ${c}`}
              strokeDashoffset={-acumulado}
              transform="rotate(-90 80 80)"
            >
              <title>{`${d.nombre}: ${formatearMonto(String(d.valor), moneda)}`}</title>
            </circle>
          )
          acumulado += largo
          return seg
        })}
      <text x="80" y="76" textAnchor="middle" fontSize="10" fill="#8a94a8">
        Total
      </text>
      <text x="80" y="93" textAnchor="middle" fontSize="13" fontWeight="700" fill="#0f172a">
        {formatearCompacto(total, moneda)}
      </text>
    </svg>
  )
}

// eslint-disable-next-line react-refresh/only-export-components
export function colorPorcion(d: Porcion, i: number): string {
  return d.color || PALETA[i % PALETA.length]
}

export interface Punto {
  fecha: string // YYYY-MM-DD
  valor: number
}

export interface PuntoBanda extends Punto {
  inferior: number
  superior: number
}

/** Área con la evolución del saldo; marca en rojo el tramo bajo cero.
 *
 * Con `proyeccion` agrega, después de hoy, la línea punteada del saldo proyectado y su
 * banda de confianza (CU-09). */
export function Area({
  puntos,
  moneda,
  proyeccion = [],
}: {
  puntos: Punto[]
  moneda: string
  proyeccion?: PuntoBanda[]
}) {
  const W = 560
  const H = 300
  const m = { izq: 54, der: 12, arr: 12, aba: 26 }
  if (puntos.length === 0) return null
  const todos: Punto[] = [...puntos, ...proyeccion]
  const valores = [...puntos.map((p) => p.valor), ...proyeccion.flatMap((p) => [p.inferior, p.superior, p.valor])]
  let min = Math.min(0, ...valores)
  let max = Math.max(0, ...valores)
  if (min === max) max = min + 1
  const pad = (max - min) * 0.08
  min = min < 0 ? min - pad : min
  max += pad
  const n = todos.length
  const x = (i: number) => m.izq + (i * (W - m.izq - m.der)) / Math.max(n - 1, 1)
  const y = (v: number) => m.arr + ((max - v) * (H - m.arr - m.aba)) / (max - min)
  const trazo = (ps: { i: number; v: number }[]) =>
    ps.map((p, k) => `${k ? 'L' : 'M'}${x(p.i).toFixed(1)},${y(p.v).toFixed(1)}`).join(' ')
  const linea = trazo(puntos.map((p, i) => ({ i, v: p.valor })))
  const base = y(Math.max(min, 0))
  const hoy = puntos.length - 1
  const area = `${linea} L${x(hoy).toFixed(1)},${base} L${x(0).toFixed(1)},${base} Z`
  const ticks = [0, 1, 2, 3].map((k) => min + ((max - min) * k) / 3)
  const ultimo = n - 1
  // Una etiqueta por semana y la del último día (sin pisarse con la anterior).
  const paso = n > 45 ? 14 : 7
  const etiquetasX = todos
    .map((p, i) => ({ p, i }))
    .filter(({ i }) => i === ultimo || (i % paso === 0 && ultimo - i >= paso / 2))
  const negativo = valores.some((v) => v < 0)

  const conHoy = (f: (p: PuntoBanda) => number) => [
    { i: hoy, v: puntos[hoy].valor },
    ...proyeccion.map((p, k) => ({ i: hoy + 1 + k, v: f(p) })),
  ]
  const lineaProy = proyeccion.length ? trazo(conHoy((p) => p.valor)) : ''
  const sup = conHoy((p) => p.superior)
  const inf = conHoy((p) => p.inferior).reverse()
  const banda = proyeccion.length ? `${trazo(sup)} ${trazo(inf).replace('M', 'L')} Z` : ''
  const final = proyeccion.length ? proyeccion[proyeccion.length - 1].valor : puntos[hoy].valor

  return (
    <svg
      viewBox={`0 0 ${W} ${H}`}
      width="100%"
      role="img"
      aria-label={proyeccion.length ? 'Evolución y proyección del saldo' : 'Evolución del saldo'}
    >
      <defs>
        <linearGradient id="relleno" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#3b82f6" stopOpacity="0.22" />
          <stop offset="100%" stopColor="#3b82f6" stopOpacity="0" />
        </linearGradient>
      </defs>
      {ticks.map((t) => (
        <g key={t}>
          <line x1={m.izq} x2={W - m.der} y1={y(t)} y2={y(t)} stroke="#eef0f6" />
          <text x={m.izq - 8} y={y(t) + 4} textAnchor="end" fontSize="10.5" fill="#8a94a8">
            {formatearCompacto(t, moneda)}
          </text>
        </g>
      ))}
      {negativo && <line x1={m.izq} x2={W - m.der} y1={y(0)} y2={y(0)} stroke="#fda4af" strokeDasharray="4 4" />}
      <path d={area} fill="url(#relleno)" />
      {banda && <path d={banda} fill="#7c3aed" fillOpacity="0.09" data-testid="banda-proyeccion" />}
      {proyeccion.length > 0 && (
        <>
          <line x1={x(hoy)} x2={x(hoy)} y1={m.arr} y2={H - m.aba} stroke="#cbd2e1" strokeDasharray="2 4" />
          <text x={x(hoy) + 5} y={m.arr + 10} fontSize="10" fill="#8a94a8">
            Hoy
          </text>
          <path
            d={lineaProy}
            fill="none"
            stroke="#7c3aed"
            strokeWidth="2.2"
            strokeDasharray="6 5"
            strokeLinecap="round"
          />
          <circle
            cx={x(ultimo)}
            cy={y(final)}
            r="4"
            fill={final < 0 ? '#e11d48' : '#7c3aed'}
            stroke="#fff"
            strokeWidth="2"
          >
            <title>{`Proyectado: ${formatearMonto(String(final), moneda)}`}</title>
          </circle>
        </>
      )}
      <path d={linea} fill="none" stroke="#2563eb" strokeWidth="2.4" strokeLinejoin="round" strokeLinecap="round" />
      <circle cx={x(hoy)} cy={y(puntos[hoy].valor)} r="4" fill="#2563eb" stroke="#fff" strokeWidth="2" />
      {etiquetasX.map(({ p, i }) => (
        <text key={p.fecha} x={x(i)} y={H - 6} textAnchor="middle" fontSize="10.5" fill="#8a94a8">
          {p.fecha.slice(8, 10)}/{p.fecha.slice(5, 7)}
        </text>
      ))}
    </svg>
  )
}

export interface PuntoComparado {
  fecha: string // YYYY-MM-DD
  base: number
  escenario: number
}

const MES_CORTO = new Intl.DateTimeFormat('es-AR', { month: 'short', timeZone: 'UTC' })

/** Simulador (CU-07): proyección base (punteada) contra el escenario simulado. */
export function Comparativo({ puntos, moneda }: { puntos: PuntoComparado[]; moneda: string }) {
  const W = 560
  const H = 260
  const m = { izq: 54, der: 12, arr: 12, aba: 26 }
  if (puntos.length < 2) return null
  const valores = puntos.flatMap((p) => [p.base, p.escenario])
  let min = Math.min(0, ...valores)
  let max = Math.max(0, ...valores)
  if (min === max) max = min + 1
  const pad = (max - min) * 0.08
  min = min < 0 ? min - pad : min
  max += pad
  const n = puntos.length
  const x = (i: number) => m.izq + (i * (W - m.izq - m.der)) / (n - 1)
  const y = (v: number) => m.arr + ((max - v) * (H - m.arr - m.aba)) / (max - min)
  const trazo = (f: (p: PuntoComparado) => number) =>
    puntos.map((p, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)},${y(f(p)).toFixed(1)}`).join(' ')
  const ticks = [0, 1, 2, 3].map((k) => min + ((max - min) * k) / 3)
  const meses = puntos.map((p, i) => ({ p, i })).filter(({ p }) => p.fecha.endsWith('-01'))
  const negativo = valores.some((v) => v < 0)
  return (
    <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label="Proyección base y escenario simulado">
      {ticks.map((t) => (
        <g key={t}>
          <line x1={m.izq} x2={W - m.der} y1={y(t)} y2={y(t)} stroke="#eef0f6" />
          <text x={m.izq - 8} y={y(t) + 4} textAnchor="end" fontSize="10.5" fill="#8a94a8">
            {formatearCompacto(t, moneda)}
          </text>
        </g>
      ))}
      {negativo && <line x1={m.izq} x2={W - m.der} y1={y(0)} y2={y(0)} stroke="#fda4af" strokeDasharray="4 4" />}
      <path d={trazo((p) => p.base)} fill="none" stroke="#94a3b8" strokeWidth="2" strokeDasharray="5 5" />
      <path
        d={trazo((p) => p.escenario)}
        fill="none"
        stroke="#7c3aed"
        strokeWidth="2.4"
        data-testid="linea-escenario"
      />
      {meses.map(({ p, i }) => (
        <text key={p.fecha} x={x(i)} y={H - 8} textAnchor="middle" fontSize="10.5" fill="#8a94a8">
          {MES_CORTO.format(new Date(`${p.fecha}T00:00:00Z`))}
        </text>
      ))}
    </svg>
  )
}
