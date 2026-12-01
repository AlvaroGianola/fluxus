import { useEffect, useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import {
  ArrowUpRight,
  CalendarClock,
  Landmark,
  PieChart,
  Plus,
  Scale,
  ShieldAlert,
  Sparkles,
  TrendingUp,
  Wallet,
  Wand2,
} from 'lucide-react'
import { EVENTO_DATOS, finanzas, prospectiva, type Proyeccion } from '../api/client.ts'
import { IconoSeveridad } from '../components/alertas.tsx'
import { RIESGO } from '../utils/alertas.ts'
import Aviso, { type TipoAviso } from '../components/Aviso.tsx'
import { Area, Donut, colorPorcion } from '../components/graficos.tsx'
import MovimientoForm from '../components/MovimientoForm.tsx'
import { Card, ChipCategoria, Drawer, Esqueleto, Kpi, MontoMovimiento, Vacio } from '../components/ui.tsx'
import { useCarga } from '../hooks/useCarga.ts'
import { useMoneda } from '../layout/MonedaContext.tsx'
import {
  ETIQUETA_TIPO_CUENTA,
  formatearCompacto,
  formatearFecha,
  formatearFechaCorta,
  formatearMonto,
} from '../utils/formato.ts'

// CU-10 A1 (cada bloque avisa por separado: CU-08 "aviso parcial si falla un servicio").
const MSG_ERROR = 'No fue posible obtener la información de balance en este momento. Por favor intente nuevamente.'
const MSG_ERROR_PROYECCION =
  'No fue posible calcular la proyección en este momento. El resto del dashboard sigue disponible.'
const MSG_ERROR_ALERTAS = 'No fue posible obtener las alertas en este momento.'

/** Dashboard (prototipos "Dashboard financiero 1 y 2") — CU-08 Consultar salud financiera:
 * balance (CU-10), movimientos (CU-11), proyecciones (CU-09) y alertas activas (CU-06). */
export default function DashboardPage() {
  const { moneda } = useMoneda()
  const bienvenida = (useLocation().state as { bienvenida?: string } | null)?.bienvenida
  const resumen = useCarga(() => finanzas.resumen(moneda), [moneda])
  const cuentas = useCarga(() => finanzas.cuentas())
  const categorias = useCarga(() => finanzas.categorias())
  const proyeccion = useCarga(() => prospectiva.proyeccion(moneda), [moneda])
  const alertas = useCarga(() => prospectiva.alertas())
  const [drawer, setDrawer] = useState(false)
  const [msg, setMsg] = useState<{ tipo: TipoAviso; texto: string }[]>([])

  // Cualquier cambio de movimientos o cuentas (también desde otra pantalla) puede mover la
  // proyección y crear o resolver alertas (CU-06 en tiempo real).
  const { recargar: recargarResumen } = resumen
  const { recargar: recargarCuentas } = cuentas
  const { recargar: recargarProyeccion } = proyeccion
  const { recargar: recargarAlertas } = alertas
  useEffect(() => {
    const recargar = () => {
      void recargarResumen()
      void recargarCuentas()
      void recargarProyeccion()
      void recargarAlertas()
    }
    window.addEventListener(EVENTO_DATOS, recargar)
    return () => window.removeEventListener(EVENTO_DATOS, recargar)
  }, [recargarResumen, recargarCuentas, recargarProyeccion, recargarAlertas])

  const r = resumen.datos
  const p = proyeccion.datos
  const al = alertas.datos
  const sinCuentas = cuentas.datos?.length === 0
  const neto = Number(r?.neto_mes ?? 0)
  const riesgo = al ? RIESGO[al.nivel_riesgo] : null
  const serieMes = p && !p.sin_datos && p.cierre_mes ? recortarSerie(p, p.cierre_mes.mes) : []

  return (
    <>
      {bienvenida && <Aviso tipo="ok">{bienvenida}</Aviso>}
      {msg.map((m) => (
        <Aviso key={m.texto} tipo={m.tipo}>
          {m.texto}
        </Aviso>
      ))}

      {sinCuentas && (
        <Card etiqueta="Primeros pasos">
          <Vacio icono={<Landmark size={22} />}>
            <h2>Creá tu primera cuenta</h2>
            <p>Para registrar ingresos y gastos necesitás al menos una cuenta (caja de ahorro, tarjeta, etc.).</p>
            <Link to="/configuracion?tab=cuentas" className="btn btn-primario">
              <Plus size={16} /> Crear cuenta
            </Link>
          </Vacio>
        </Card>
      )}

      {resumen.error && <Aviso tipo="error">{MSG_ERROR}</Aviso>}
      <div className="kpis">
        <Kpi
          label="Saldo actual"
          valor={resumen.error ? '—' : r && formatearMonto(r.saldo_actual, moneda)}
          icono={<Wallet size={18} />}
          color="teal"
          badge={`${moneda} disponibles`}
          badgeTono="ok"
          cargando={!r && !resumen.error}
        />
        <Kpi
          label="Saldo proyectado fin de mes"
          valor={proyeccion.error ? '—' : p?.cierre_mes && formatearMonto(p.cierre_mes.saldo_final, moneda)}
          icono={<ArrowUpRight size={18} />}
          color="pizarra"
          badge={proyeccion.error ? 'No disponible' : p?.parcial ? 'Proyección parcial' : 'Proyección al cierre'}
          badgeTono={p?.parcial ? 'alerta' : undefined}
          cargando={!p && !proyeccion.error}
        />
        <Kpi
          label="Riesgo financiero"
          valor={alertas.error ? '—' : al?.nivel_riesgo}
          icono={<ShieldAlert size={18} />}
          color="ambar"
          badge={alertas.error ? 'No disponible' : riesgo?.badge}
          badgeTono={riesgo?.tono}
          cargando={!al && !alertas.error}
        />
        <Kpi
          label="Resultado del mes"
          valor={resumen.error ? '—' : r && formatearMonto(r.neto_mes, moneda)}
          icono={<Scale size={18} />}
          color="rosa"
          badge={
            r
              ? `↑ ${formatearCompacto(Number(r.ingresos_mes), moneda)} · ↓ ${formatearCompacto(Number(r.gastos_mes), moneda)}`
              : undefined
          }
          badgeTono={neto >= 0 ? 'ok' : 'peligro'}
          cargando={!r && !resumen.error}
        />
      </div>

      <div className="grilla-dash">
        <Card
          eyebrow="Evolución del saldo"
          titulo={serieMes.length ? 'Proyección de fin de mes' : 'Últimos 30 días'}
          acciones={<span className="badge">{moneda}</span>}
          etiqueta="Evolución del saldo"
          className="card-grafico"
        >
          {r ? (
            <>
              <Area
                puntos={r.evolucion.map((x) => ({
                  fecha: x.fecha,
                  valor: Number(x.saldo),
                }))}
                proyeccion={serieMes}
                moneda={moneda}
              />
              {serieMes.length > 0 && (
                <ul className="leyenda leyenda-grafico">
                  <li>
                    <span className="punto" style={{ background: '#2563eb' }} /> Saldo real
                  </li>
                  <li>
                    <span className="punto" style={{ background: '#7c3aed' }} /> Proyectado (banda del 80 %)
                  </li>
                </ul>
              )}
              {proyeccion.error && <p className="muted">{MSG_ERROR_PROYECCION}</p>}
            </>
          ) : resumen.error ? (
            <p className="muted">{MSG_ERROR}</p>
          ) : (
            <Esqueleto alto={200} />
          )}
        </Card>

        <Card eyebrow="Distribución" titulo="Categorías de gasto" etiqueta="Categorías de gasto">
          {r && r.gastos_por_categoria.length === 0 && (
            <Vacio icono={<PieChart size={20} />}>
              <p>Sin gastos en {moneda} este mes.</p>
            </Vacio>
          )}
          {r && r.gastos_por_categoria.length > 0 && (
            <div className="pila" style={{ alignItems: 'center' }}>
              <Donut
                datos={r.gastos_por_categoria.map((c) => ({
                  nombre: c.nombre,
                  valor: Number(c.total),
                  color: c.color,
                }))}
                moneda={moneda}
              />
              <ul className="leyenda" style={{ width: '100%' }}>
                {r.gastos_por_categoria.slice(0, 6).map((c, i) => (
                  <li key={c.nombre}>
                    <span
                      className="punto"
                      style={{
                        background: colorPorcion({ nombre: c.nombre, valor: 0, color: c.color }, i),
                      }}
                    />
                    <span className="nombre">{c.nombre}</span>
                    <span className="pct">{c.porcentaje.replace('.', ',')}%</span>
                  </li>
                ))}
              </ul>
            </div>
          )}
          {!r && !resumen.error && <Esqueleto alto={200} />}
        </Card>

        <Card
          oscura
          eyebrow="Alertas inteligentes"
          titulo="Riesgos detectados"
          etiqueta="Alertas inteligentes"
          acciones={al && <span className={`badge ${riesgo?.tono ?? ''}`}>{al.nivel_riesgo}</span>}
        >
          {alertas.error && <p className="muted">{MSG_ERROR_ALERTAS}</p>}
          {!al && !alertas.error && <Esqueleto alto={200} />}
          {al && (
            <div className="pila" style={{ gap: '0.75rem' }}>
              {al.items.length === 0 ? (
                <p className="item-alerta">
                  <ShieldAlert size={16} /> Sin alertas vigentes.
                </p>
              ) : (
                <ul className="lista-alertas">
                  {al.items.slice(0, 3).map((a) => (
                    <li key={a.id} className={`item-alerta sev-${a.severidad.toLowerCase()}`}>
                      <IconoSeveridad severidad={a.severidad} size={16} />
                      <span>{a.titulo}</span>
                    </li>
                  ))}
                </ul>
              )}
              <div className="riesgo-caja">
                <span className="muted">Riesgo financiero</span>
                <strong>{al.nivel_riesgo}</strong>
                <p>{riesgo?.texto}</p>
              </div>
              <Link to="/alertas" className="btn btn-claro btn-bloque">
                Ver centro de alertas
                {al.no_leidas ? ` (${al.no_leidas} sin leer)` : ''}
              </Link>
              <button
                type="button"
                className="btn btn-bloque btn-oscuro-suave"
                disabled
                title="Disponible en la próxima versión (CU-07)"
              >
                <Wand2 size={16} /> Simular gasto futuro <span className="badge">Pronto</span>
              </button>
            </div>
          )}
        </Card>
      </div>

      <div className="grilla-2">
        <Card
          eyebrow="Movimientos recientes"
          titulo="Actividad transaccional"
          etiqueta="Movimientos recientes"
          acciones={
            <div className="fila" style={{ gap: '0.5rem' }}>
              {!sinCuentas && cuentas.datos && (
                <button type="button" className="btn btn-primario btn-chico" onClick={() => setDrawer(true)}>
                  <Plus size={15} /> Registrar
                </button>
              )}
              <Link to="/movimientos" className="btn btn-secundario btn-chico">
                Ver todos
              </Link>
            </div>
          }
        >
          {r && r.recientes.length === 0 && (
            <Vacio icono={<TrendingUp size={20} />}>
              <p>Todavía no registraste movimientos.</p>
            </Vacio>
          )}
          {r && r.recientes.length > 0 && (
            <div className="tabla-marco">
              <table>
                <thead>
                  <tr>
                    <th>Fecha</th>
                    <th>Descripción</th>
                    <th className="ocultar-movil">Categoría</th>
                    <th className="derecha">Monto</th>
                  </tr>
                </thead>
                <tbody>
                  {r.recientes.map((m) => (
                    <tr key={m.id}>
                      <td className="muted">{formatearFechaCorta(m.fecha)}</td>
                      <td className="desc">{m.descripcion ?? '—'}</td>
                      <td className="ocultar-movil">
                        {m.tipo === 'INGRESO' ? (
                          <span className="chip ingreso">Ingreso</span>
                        ) : (
                          <ChipCategoria
                            nombre={m.categoria_nombre}
                            color={categorias.datos?.find((c) => c.id === m.categoria_id)?.color}
                          />
                        )}
                      </td>
                      <td className="derecha">
                        <MontoMovimiento m={m} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {!r && !resumen.error && <Esqueleto alto={180} />}
        </Card>

        <TarjetaProyeccion p={p} error={proyeccion.error} moneda={moneda} />
      </div>

      <div className="grilla-2">
        <Card eyebrow="Tus cuentas" titulo="Saldo por cuenta" etiqueta="Saldo por cuenta">
          {cuentas.error && <p className="muted">{MSG_ERROR}</p>}
          <ul className="lista-cuentas">
            {cuentas.datos?.map((c) => (
              <li key={c.id} className="item-cuenta">
                <Landmark size={16} />
                <div style={{ minWidth: 0 }}>
                  <strong style={{ fontSize: '0.88rem', display: 'block' }}>{c.alias}</strong>
                  <span className="muted" style={{ fontSize: '0.72rem' }}>
                    {ETIQUETA_TIPO_CUENTA[c.tipo]}
                    {c.es_principal ? ' · principal' : ''}
                  </span>
                </div>
                <div className="saldos">
                  {c.saldos.map((s) => (
                    <div
                      key={s.moneda}
                      className={Number(s.saldo) < 0 ? 'negativo' : ''}
                      style={{ fontSize: '0.88rem' }}
                    >
                      {formatearMonto(s.saldo, s.moneda)}
                    </div>
                  ))}
                </div>
              </li>
            ))}
          </ul>
        </Card>

        <TarjetaRecurrentes p={p} moneda={moneda} />
      </div>

      {drawer && cuentas.datos && categorias.datos && (
        <Drawer
          titulo="Registrar movimiento"
          descripcion="Ingreso o gasto en una de tus cuentas."
          onCerrar={() => setDrawer(false)}
        >
          <MovimientoForm
            cuentas={cuentas.datos}
            categorias={categorias.datos}
            onListo={(res) => {
              setDrawer(false)
              setMsg([
                { tipo: 'ok', texto: res.mensaje },
                ...(res.advertencia ? [{ tipo: 'alerta' as const, texto: res.advertencia }] : []),
              ])
            }}
          />
        </Drawer>
      )}
    </>
  )
}

/** Serie proyectada hasta el cierre del mes (al menos 14 días, para que se vea la curva). */
function recortarSerie(p: Proyeccion, mes: string) {
  const delMes = p.serie.filter((x) => x.fecha.slice(0, 7) <= mes)
  const serie = delMes.length >= 14 ? delMes : p.serie.slice(0, 14)
  return serie.map((x) => ({
    fecha: x.fecha,
    valor: Number(x.saldo),
    inferior: Number(x.inferior),
    superior: Number(x.superior),
  }))
}

const NOMBRE_MES = new Intl.DateTimeFormat('es-AR', {
  month: 'short',
  year: '2-digit',
  timeZone: 'UTC',
})

function nombreMes(mes: string): string {
  return NOMBRE_MES.format(new Date(`${mes}-01T12:00:00Z`))
}

/** CU-09: saldo proyectado a 1, 3 y 6 meses, días al descubierto y confianza. */
function TarjetaProyeccion({ p, error, moneda }: { p: Proyeccion | null; error: string | null; moneda: string }) {
  return (
    <Card eyebrow="Proyección" titulo="Saldo de los próximos meses" etiqueta="Proyección">
      {error && <p className="muted">{MSG_ERROR_PROYECCION}</p>}
      {!p && !error && <Esqueleto alto={180} />}
      {p?.sin_datos && (
        <Vacio icono={<Sparkles size={20} />}>
          <p>{p.mensaje}</p>
        </Vacio>
      )}
      {p && !p.sin_datos && (
        <div className="pila" style={{ gap: '0.85rem' }}>
          {p.parcial && p.mensaje && <Aviso tipo="alerta">{p.mensaje}</Aviso>}
          <div className="mini-kpis">
            {[1, 3, 6].map((h) => {
              const m = p.meses[h]
              if (!m) return null
              return (
                <div key={h}>
                  <span>
                    {h} {h === 1 ? 'mes' : 'meses'} · {nombreMes(m.mes)}
                  </span>
                  <strong className={Number(m.saldo_final) < 0 ? 'negativo' : ''}>
                    {formatearCompacto(Number(m.saldo_final), moneda)}
                  </strong>
                </div>
              )
            })}
          </div>
          <div className="mini-kpis">
            <div>
              <span>Días al descubierto</span>
              <strong className={p.dias_hasta_quiebre !== null && p.dias_hasta_quiebre <= 30 ? 'negativo' : ''}>
                {p.dias_hasta_quiebre === null ? 'Sin riesgo' : p.dias_hasta_quiebre}
              </strong>
            </div>
            <div>
              <span>Neto mensual</span>
              <strong>
                {formatearCompacto(Number(p.neto_recurrente_mensual) + Number(p.neto_variable_mensual), moneda)}
              </strong>
            </div>
            <div>
              <span>Confianza</span>
              <strong>{Math.round(Number(p.confianza) * 100)}%</strong>
            </div>
          </div>
          {p.fecha_quiebre && (
            <p className="muted">
              <CalendarClock size={14} style={{ verticalAlign: '-2px' }} /> El saldo llegaría a cero el{' '}
              {formatearFecha(`${p.fecha_quiebre}T12:00:00-03:00`)}.
            </p>
          )}
          <p className="muted nota-legal">
            Basada en {p.meses_historial} {p.meses_historial === 1 ? 'mes cerrado' : 'meses cerrados'} de historial.{' '}
            {p.aviso}
          </p>
        </div>
      )}
    </Card>
  )
}

/** Compromisos recurrentes detectados (CU-09, paso 3). */
function TarjetaRecurrentes({ p, moneda }: { p: Proyeccion | null; moneda: string }) {
  if (!p || p.sin_datos) return null
  return (
    <Card eyebrow="Compromisos recurrentes" titulo="Lo que se repite cada mes" etiqueta="Compromisos recurrentes">
      {p.recurrentes.length === 0 ? (
        <Vacio icono={<CalendarClock size={20} />}>
          <p>
            Todavía no detectamos ingresos o gastos que se repitan todos los meses (hacen falta al menos 2 meses
            cerrados).
          </p>
        </Vacio>
      ) : (
        <ul className="lista-cuentas">
          {p.recurrentes.slice(0, 6).map((x) => (
            <li key={`${x.tipo}-${x.descripcion}`} className="item-cuenta">
              <CalendarClock size={16} />
              <div style={{ minWidth: 0 }}>
                <strong
                  style={{
                    fontSize: '0.88rem',
                    display: 'block',
                    textTransform: 'capitalize',
                  }}
                >
                  {x.descripcion}
                </strong>
                <span className="muted" style={{ fontSize: '0.72rem' }}>
                  {x.tipo === 'INGRESO' ? 'Ingreso' : 'Gasto'} · día {x.dia}
                </span>
              </div>
              <div
                className={`saldos ${Number(x.monto) < 0 ? 'negativo' : 'positivo'}`}
                style={{ fontSize: '0.88rem' }}
              >
                {formatearMonto(x.monto, moneda)}
              </div>
            </li>
          ))}
        </ul>
      )}
    </Card>
  )
}
