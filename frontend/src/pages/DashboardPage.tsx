import { useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import {
  ArrowDownLeft,
  ArrowUpRight,
  Landmark,
  PieChart,
  Plus,
  Scale,
  Sparkles,
  TrendingUp,
  Wallet,
} from 'lucide-react'
import { finanzas } from '../api/client.ts'
import Aviso, { type TipoAviso } from '../components/Aviso.tsx'
import { Area, Donut, colorPorcion } from '../components/graficos.tsx'
import MovimientoForm from '../components/MovimientoForm.tsx'
import { Card, ChipCategoria, Drawer, Esqueleto, Kpi, MontoMovimiento, Vacio } from '../components/ui.tsx'
import { useCarga } from '../hooks/useCarga.ts'
import { useMoneda } from '../layout/MonedaContext.tsx'
import { ETIQUETA_TIPO_CUENTA, formatearFechaCorta, formatearMonto } from '../utils/formato.ts'

// CU-10 A1 (cada bloque avisa por separado: CU-08 "aviso parcial si falla un servicio").
const MSG_ERROR = 'No fue posible obtener la información de balance en este momento. Por favor intente nuevamente.'

/** Dashboard (prototipos "Dashboard financiero 1 y 2"), con los datos que ya existen. */
export default function DashboardPage() {
  const { moneda } = useMoneda()
  const bienvenida = (useLocation().state as { bienvenida?: string } | null)?.bienvenida
  const resumen = useCarga(() => finanzas.resumen(moneda), [moneda])
  const cuentas = useCarga(() => finanzas.cuentas())
  const categorias = useCarga(() => finanzas.categorias())
  const [drawer, setDrawer] = useState(false)
  const [msg, setMsg] = useState<{ tipo: TipoAviso; texto: string }[]>([])

  const r = resumen.datos
  const sinCuentas = cuentas.datos?.length === 0
  const neto = Number(r?.neto_mes ?? 0)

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

      {resumen.error ? (
        <Aviso tipo="error">{MSG_ERROR}</Aviso>
      ) : (
        <div className="kpis">
          <Kpi
            label="Saldo actual"
            valor={r && formatearMonto(r.saldo_actual, moneda)}
            icono={<Wallet size={18} />}
            color="teal"
            badge={`${moneda} disponibles`}
            badgeTono="ok"
            cargando={!r}
          />
          <Kpi
            label="Ingresos del mes"
            valor={r && formatearMonto(r.ingresos_mes, moneda)}
            icono={<ArrowUpRight size={18} />}
            color="verde"
            badge="Mes en curso"
            cargando={!r}
          />
          <Kpi
            label="Gastos del mes"
            valor={r && formatearMonto(r.gastos_mes, moneda)}
            icono={<ArrowDownLeft size={18} />}
            color="rosa"
            badge="Mes en curso"
            cargando={!r}
          />
          <Kpi
            label="Resultado neto"
            valor={r && formatearMonto(r.neto_mes, moneda)}
            icono={<Scale size={18} />}
            color="pizarra"
            badge={neto >= 0 ? 'Superávit' : 'Déficit'}
            badgeTono={neto >= 0 ? 'ok' : 'peligro'}
            cargando={!r}
          />
        </div>
      )}

      <div className="grilla-dash">
        <Card
          eyebrow="Evolución del saldo"
          titulo="Últimos 30 días"
          acciones={<span className="badge">{moneda}</span>}
          etiqueta="Evolución del saldo"
          className="card-grafico"
        >
          {r ? (
            <Area puntos={r.evolucion.map((p) => ({ fecha: p.fecha, valor: Number(p.saldo) }))} moneda={moneda} />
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
                datos={r.gastos_por_categoria.map((c) => ({ nombre: c.nombre, valor: Number(c.total), color: c.color }))}
                moneda={moneda}
              />
              <ul className="leyenda" style={{ width: '100%' }}>
                {r.gastos_por_categoria.slice(0, 6).map((c, i) => (
                  <li key={c.nombre}>
                    <span className="punto" style={{ background: colorPorcion({ nombre: c.nombre, valor: 0, color: c.color }, i) }} />
                    <span className="nombre">{c.nombre}</span>
                    <span className="pct">{c.porcentaje.replace('.', ',')}%</span>
                  </li>
                ))}
              </ul>
            </div>
          )}
          {!r && !resumen.error && <Esqueleto alto={200} />}
        </Card>

        <Card oscura eyebrow="Tus cuentas" titulo="Saldo por cuenta" etiqueta="Saldo por cuenta">
          {cuentas.error && <p className="muted">{MSG_ERROR}</p>}
          <ul className="lista-cuentas">
            {cuentas.datos?.map((c) => (
              <li key={c.id} className="item-cuenta">
                <Landmark size={16} />
                <div style={{ minWidth: 0 }}>
                  <strong style={{ color: '#fff', fontSize: '0.88rem', display: 'block' }}>{c.alias}</strong>
                  <span className="muted" style={{ fontSize: '0.72rem' }}>
                    {ETIQUETA_TIPO_CUENTA[c.tipo]}
                    {c.es_principal ? ' · principal' : ''}
                  </span>
                </div>
                <div className="saldos">
                  {c.saldos.map((s) => (
                    <div key={s.moneda} style={{ color: Number(s.saldo) < 0 ? '#fda4af' : '#fff', fontSize: '0.88rem' }}>
                      {formatearMonto(s.saldo, s.moneda)}
                    </div>
                  ))}
                </div>
              </li>
            ))}
          </ul>
          {!sinCuentas && (
            <button type="button" className="btn btn-claro btn-bloque" style={{ marginTop: '1rem' }} onClick={() => setDrawer(true)}>
              <Plus size={16} /> Registrar movimiento
            </button>
          )}
        </Card>
      </div>

      <div className="grilla-2">
        <Card
          eyebrow="Movimientos recientes"
          titulo="Actividad transaccional"
          etiqueta="Movimientos recientes"
          acciones={
            <Link to="/movimientos" className="btn btn-secundario btn-chico">
              Ver todos
            </Link>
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
                          <ChipCategoria nombre={m.categoria_nombre} color={categorias.datos?.find((c) => c.id === m.categoria_id)?.color} />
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

        <Card eyebrow="Proyección" titulo="Saldo de fin de mes" etiqueta="Proyección">
          <Vacio icono={<Sparkles size={20} />}>
            <p>
              Próximamente: proyección del saldo de cierre de mes (CU-09), alertas de quiebre de caja (CU-06) y simulador
              de gastos futuros (CU-07).
            </p>
            <span className="badge info">En desarrollo</span>
          </Vacio>
        </Card>
      </div>

      {drawer && cuentas.datos && categorias.datos && (
        <Drawer titulo="Registrar movimiento" descripcion="Ingreso o gasto en una de tus cuentas." onCerrar={() => setDrawer(false)}>
          <MovimientoForm
            cuentas={cuentas.datos}
            categorias={categorias.datos}
            onListo={(res) => {
              setDrawer(false)
              setMsg([
                { tipo: 'ok', texto: res.mensaje },
                ...(res.advertencia ? [{ tipo: 'alerta' as const, texto: res.advertencia }] : []),
              ])
              void resumen.recargar()
              void cuentas.recargar()
            }}
          />
        </Drawer>
      )}
    </>
  )
}
