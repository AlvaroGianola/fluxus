import { useMemo, useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import {
  Archive,
  ArrowLeft,
  CheckCircle2,
  GitCompareArrows,
  Repeat,
  ShieldAlert,
  Sparkles,
  Trash2,
  TrendingDown,
  Wallet,
  Wand2,
} from 'lucide-react'
import {
  finanzas,
  mensajeDeError,
  prospectiva,
  simulador,
  type Comparacion,
  type Escenario,
  type Moneda,
  type NivelRiesgo,
  type ResultadoSimulacion,
  type TipoSimulado,
} from '../api/client.ts'
import Aviso from '../components/Aviso.tsx'
import { Comparativo } from '../components/graficos.tsx'
import { Campo, Card, Esqueleto, Vacio } from '../components/ui.tsx'
import { useCarga } from '../hooks/useCarga.ts'
import { useMoneda } from '../layout/MonedaContext.tsx'
import { formatearFecha, formatearMonto, hoyISO, montoValido } from '../utils/formato.ts'

// CU-07 A1 (se valida también en la API).
const MSG_DATOS_INVALIDOS = 'Los datos ingresados no son válidos. Verifique el monto y la fecha estimada.'

const RIESGO_SIM: Record<NivelRiesgo, { etiqueta: string; tono: 'ok' | 'alerta' | 'peligro' }> = {
  BAJO: { etiqueta: 'Riesgo bajo', tono: 'ok' },
  MEDIO: { etiqueta: 'Riesgo medio', tono: 'alerta' },
  ALTO: { etiqueta: 'Riesgo alto', tono: 'peligro' },
}

function sumarDias(iso: string, dias: number): string {
  const d = new Date(`${iso}T12:00:00Z`)
  d.setUTCDate(d.getUTCDate() + dias)
  return d.toISOString().slice(0, 10)
}

function fechaLarga(iso: string): string {
  // Fechas sin hora (YYYY-MM-DD): se formatean como mediodía para no correr de día.
  return formatearFecha(`${iso}T12:00:00-03:00`)
}

function nombreMes(mes: string): string {
  const [a, m] = mes.split('-').map(Number)
  return new Intl.DateTimeFormat('es-AR', { month: 'long', year: 'numeric', timeZone: 'UTC' }).format(
    new Date(Date.UTC(a, m - 1, 15)),
  )
}

function porcentaje(pct: string | null): string {
  if (pct === null) return '—'
  const n = Number(pct)
  return `${n > 0 ? '+' : ''}${n.toLocaleString('es-AR', { maximumFractionDigits: 1 })}%`
}

/** Simulador de gastos (prototipo "Simulador Gasto Futuro") — CU-07 · H0014, H0015. */
export default function SimuladorPage() {
  const { moneda: monedaGlobal } = useMoneda()
  const cuentas = useCarga(() => finanzas.cuentas())
  const categorias = useCarga(() => finanzas.categorias())
  const monedas = useMemo<Moneda[]>(
    () => [...new Set((cuentas.datos ?? []).filter((c) => c.tipo !== 'TARJETA_CREDITO').map((c) => c.moneda))],
    [cuentas.datos],
  )

  const [resultado, setResultado] = useState<{ nombre: string; r: ResultadoSimulacion } | null>(null)
  const [error, setError] = useState<string | null>(null)
  const escenarios = useCarga(() => simulador.escenarios())
  const [seleccion, setSeleccion] = useState<string[]>([])
  const [comparacion, setComparacion] = useState<Comparacion | null>(null)
  const [comparando, setComparando] = useState(false)
  const [confirmarBorrado, setConfirmarBorrado] = useState<string | null>(null)

  const sinCuentas = cuentas.datos !== null && monedas.length === 0
  const monedaInicial = monedas.includes(monedaGlobal) ? monedaGlobal : monedas[0]

  function mostrar(nombre: string, r: ResultadoSimulacion) {
    setResultado({ nombre, r })
    setError(null)
    setComparacion(null)
    void escenarios.recargar()
  }

  async function abrir(e: Escenario) {
    try {
      const d = await simulador.detalle(e.id)
      setResultado({ nombre: d.nombre, r: d.calculo })
      setError(null)
    } catch (err) {
      setError(mensajeDeError(err))
    }
  }

  async function comparar() {
    const lista = escenarios.datos?.items ?? []
    const elegidos = lista.filter((e) => seleccion.includes(e.id))
    const monedaComp = (elegidos[0] ?? lista[0])?.moneda ?? monedaInicial ?? 'ARS'
    setComparando(true)
    try {
      setComparacion(await simulador.comparar(monedaComp, elegidos.map((e) => e.id)))
      setError(null)
    } catch (err) {
      setError(mensajeDeError(err))
    } finally {
      setComparando(false)
    }
  }

  async function archivar(e: Escenario) {
    try {
      await simulador.archivar(e.id)
      setSeleccion((s) => s.filter((x) => x !== e.id))
      setComparacion(null)
      void escenarios.recargar()
    } catch (err) {
      setError(mensajeDeError(err))
    }
  }

  async function eliminar(e: Escenario) {
    if (confirmarBorrado !== e.id) {
      setConfirmarBorrado(e.id)
      return
    }
    try {
      await simulador.eliminar(e.id)
      setConfirmarBorrado(null)
      setSeleccion((s) => s.filter((x) => x !== e.id))
      setComparacion(null)
      void escenarios.recargar()
    } catch (err) {
      setError(mensajeDeError(err))
    }
  }

  return (
    <>
      <div className="encabezado">
        <div>
          <h2 className="fila" style={{ gap: '0.5rem' }}>
            <Link to="/" className="btn-icono" aria-label="Volver al dashboard">
              <ArrowLeft size={18} />
            </Link>
            Simulador de gastos
          </h2>
          <p>Evaluá el impacto de tus decisiones de compra antes de realizarlas.</p>
        </div>
      </div>

      {error && <Aviso tipo="error">{error}</Aviso>}
      {cuentas.error && <Aviso tipo="error">{cuentas.error}</Aviso>}

      {sinCuentas ? (
        <Card etiqueta="Sin cuentas">
          <Vacio icono={<Wallet size={20} />}>
            <p>
              Para simular necesitás al menos una cuenta con saldo (que no sea una tarjeta de crédito).{' '}
              <Link to="/configuracion?tab=cuentas">Agregá una cuenta</Link>.
            </p>
          </Vacio>
        </Card>
      ) : (
        <div className="grilla-sim">
          <div className="pila">
            {cuentas.datos === null ? (
              <Card etiqueta="Cargando">
                <Esqueleto alto={320} />
              </Card>
            ) : (
              <FormularioGasto
                key={monedaInicial}
                monedas={monedas}
                monedaInicial={monedaInicial ?? 'ARS'}
                categorias={(categorias.datos ?? []).map((c) => ({ id: c.id, nombre: c.nombre }))}
                onResultado={mostrar}
                onError={setError}
              />
            )}
            {cuentas.datos !== null && monedaInicial && (
              <FormularioRecurrente moneda={monedaInicial} onResultado={mostrar} onError={setError} />
            )}
          </div>
          <Resultado datos={resultado} />
        </div>
      )}

      {resultado && <Impacto nombre={resultado.nombre} r={resultado.r} />}

      <Card
        titulo="Escenarios guardados"
        eyebrow="H0015 · comparación"
        acciones={
          <button
            type="button"
            className="btn btn-primario btn-chico"
            disabled={comparando || !escenarios.datos?.items.length}
            onClick={() => void comparar()}
          >
            <GitCompareArrows size={15} /> {seleccion.length ? `Comparar (${seleccion.length})` : 'Comparar todos'}
          </button>
        }
      >
        {escenarios.error && <p className="muted">{escenarios.error}</p>}
        {!escenarios.datos && !escenarios.error && <Esqueleto alto={80} />}
        {escenarios.datos && escenarios.datos.items.length === 0 && (
          <Vacio icono={<Wand2 size={20} />}>
            <p>Todavía no simulaste ningún gasto. Cada simulación queda guardada acá para compararla.</p>
          </Vacio>
        )}
        {escenarios.datos && escenarios.datos.items.length > 0 && (
          <ul className="lista-escenarios">
            {escenarios.datos.items.map((e) => (
              <li key={e.id} className="item-escenario">
                <input
                  type="checkbox"
                  aria-label={`Seleccionar ${e.nombre}`}
                  checked={seleccion.includes(e.id)}
                  onChange={(ev) =>
                    setSeleccion((s) => (ev.target.checked ? [...s, e.id] : s.filter((x) => x !== e.id)))
                  }
                />
                <button type="button" className="link-boton desc" onClick={() => void abrir(e)}>
                  <strong>{e.nombre}</strong>
                  <small className="muted">
                    {e.moneda} · {e.movimientos.length} movimiento{e.movimientos.length === 1 ? '' : 's'}
                    {e.resultado ? ` · mínimo ${formatearMonto(e.resultado.saldo_minimo, e.moneda)}` : ' · sin calcular'}
                  </small>
                </button>
                {e.resultado && (
                  <span className={`badge ${RIESGO_SIM[e.resultado.riesgo].tono}`}>
                    {RIESGO_SIM[e.resultado.riesgo].etiqueta}
                  </span>
                )}
                <span className="fila" style={{ gap: '0.25rem' }}>
                  <button
                    type="button"
                    className="btn btn-fantasma btn-chico"
                    aria-label={`Archivar ${e.nombre}`}
                    onClick={() => void archivar(e)}
                  >
                    <Archive size={15} />
                  </button>
                  <button
                    type="button"
                    className={`btn btn-chico ${confirmarBorrado === e.id ? 'btn-peligro' : 'btn-fantasma'}`}
                    aria-label={confirmarBorrado === e.id ? `Confirmar eliminar ${e.nombre}` : `Eliminar ${e.nombre}`}
                    onClick={() => void eliminar(e)}
                  >
                    <Trash2 size={15} /> {confirmarBorrado === e.id ? 'Confirmar' : ''}
                  </button>
                </span>
              </li>
            ))}
          </ul>
        )}
        {comparacion && <TablaComparacion c={comparacion} />}
      </Card>
    </>
  )
}

// ------------------------------------------------------------------ formulario (CU-07 paso 2)
function FormularioGasto({
  monedas,
  monedaInicial,
  categorias,
  onResultado,
  onError,
}: {
  monedas: Moneda[]
  monedaInicial: Moneda
  categorias: { id: string; nombre: string }[]
  onResultado: (nombre: string, r: ResultadoSimulacion) => void
  onError: (msg: string | null) => void
}) {
  const manana = sumarDias(hoyISO(), 1)
  const [nombre, setNombre] = useState('')
  const [monto, setMonto] = useState('')
  const [moneda, setMoneda] = useState<Moneda>(monedaInicial)
  const [categoriaId, setCategoriaId] = useState('')
  const [fecha, setFecha] = useState(sumarDias(hoyISO(), 7))
  const [tipo, setTipo] = useState<TipoSimulado>('EGRESO')
  const [cuotas, setCuotas] = useState('1')
  const [enviando, setEnviando] = useState(false)
  const [invalido, setInvalido] = useState(false)

  async function enviar(ev: FormEvent) {
    ev.preventDefault()
    const n = Number(cuotas)
    if (!montoValido(monto) || !fecha || fecha < manana || !Number.isInteger(n) || n < 1 || n > 24) {
      setInvalido(true)
      return
    }
    setInvalido(false)
    setEnviando(true)
    try {
      const r = await simulador.simular({
        nombre: nombre.trim() || undefined,
        monto: monto.trim().replace(',', '.'),
        moneda,
        fecha,
        tipo,
        categoria_id: tipo === 'EGRESO' && categoriaId ? categoriaId : undefined,
        cuotas: n,
      })
      onResultado(r.escenario.nombre, r.resultado)
    } catch (e) {
      onError(mensajeDeError(e))
    } finally {
      setEnviando(false)
    }
  }

  return (
    <Card titulo="Nuevo gasto simulado" acciones={<span className="muted">Ingresá los detalles de tu compra potencial</span>}>
      <form className="pila" onSubmit={(e) => void enviar(e)} noValidate>
        {invalido && <Aviso tipo="error">{MSG_DATOS_INVALIDOS}</Aviso>}
        <div className="segmentado" role="group" aria-label="Tipo de movimiento simulado">
          <button type="button" aria-pressed={tipo === 'EGRESO'} onClick={() => setTipo('EGRESO')}>
            <TrendingDown size={15} /> Gasto
          </button>
          <button type="button" aria-pressed={tipo === 'INGRESO'} onClick={() => setTipo('INGRESO')}>
            <Sparkles size={15} /> Ingreso
          </button>
        </div>
        <Campo label={tipo === 'EGRESO' ? 'Nombre del gasto' : 'Nombre del ingreso'}>
          <input
            className="input"
            value={nombre}
            maxLength={100}
            placeholder={tipo === 'EGRESO' ? 'Ej.: Notebook' : 'Ej.: Aguinaldo'}
            onChange={(e) => setNombre(e.target.value)}
          />
        </Campo>
        <div className="grilla-form">
          <Campo label="Monto">
            <input
              className="input num"
              inputMode="decimal"
              placeholder="0,00"
              value={monto}
              onChange={(e) => setMonto(e.target.value)}
            />
          </Campo>
          <Campo label="Moneda">
            <select className="select" value={moneda} onChange={(e) => setMoneda(e.target.value as Moneda)}>
              {monedas.map((m) => (
                <option key={m}>{m}</option>
              ))}
            </select>
          </Campo>
          {tipo === 'EGRESO' && (
            <Campo label="Categoría" ayuda="(opcional)">
              <select className="select" value={categoriaId} onChange={(e) => setCategoriaId(e.target.value)}>
                <option value="">Sin categoría</option>
                {categorias.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.nombre}
                  </option>
                ))}
              </select>
            </Campo>
          )}
          <Campo label="Cuotas" ayuda="(1 a 24)">
            <input
              className="input num"
              type="number"
              min={1}
              max={24}
              value={cuotas}
              onChange={(e) => setCuotas(e.target.value)}
            />
          </Campo>
          <Campo label="Fecha estimada" className="ancho">
            <input className="input" type="date" min={manana} value={fecha} onChange={(e) => setFecha(e.target.value)} />
          </Campo>
        </div>
        <button type="submit" className="btn btn-primario btn-bloque" disabled={enviando}>
          <Wand2 size={16} /> {enviando ? 'Simulando…' : tipo === 'EGRESO' ? 'Simular gasto' : 'Simular ingreso'}
        </button>
      </form>
    </Card>
  )
}

/** Escenario que cambia un compromiso recurrente detectado ("si dejo Netflix", "si sube el alquiler"). */
function FormularioRecurrente({
  moneda,
  onResultado,
  onError,
}: {
  moneda: Moneda
  onResultado: (nombre: string, r: ResultadoSimulacion) => void
  onError: (msg: string | null) => void
}) {
  const proy = useCarga(() => prospectiva.proyeccion(moneda), [moneda])
  const recurrentes = proy.datos?.recurrentes ?? []
  const [elegida, setClave] = useState('')
  const [nuevo, setNuevo] = useState('')
  const [enviando, setEnviando] = useState(false)
  const clave = elegida || (recurrentes[0]?.descripcion ?? '')
  const actual = recurrentes.find((r) => r.descripcion === clave)

  if (!proy.datos || recurrentes.length === 0) return null

  async function enviar(ev: FormEvent) {
    ev.preventDefault()
    const t = nuevo.trim().replace(',', '.')
    if (!actual || !/^\d+(\.\d{1,2})?$/.test(t)) {
      onError(MSG_DATOS_INVALIDOS)
      return
    }
    setEnviando(true)
    try {
      const etiqueta = actual.descripcion.charAt(0).toUpperCase() + actual.descripcion.slice(1)
      const nombre = Number(t) === 0 ? `Sin ${actual.descripcion}` : `${etiqueta} a ${formatearMonto(t, moneda)}`
      const esc = await simulador.crear({
        nombre: nombre.slice(0, 100),
        moneda,
        movimientos: [],
        modificaciones: [{ recurrente: actual.descripcion, nuevo_monto: t }],
      })
      const d = await simulador.ejecutar(esc.id)
      onResultado(d.nombre, d.calculo)
    } catch (e) {
      onError(mensajeDeError(e))
    } finally {
      setEnviando(false)
    }
  }

  return (
    <Card titulo="Cambiar un compromiso recurrente" eyebrow={`Detectados en ${moneda}`} etiqueta="Compromiso recurrente">
      <form className="pila" onSubmit={(e) => void enviar(e)} noValidate>
        <div className="grilla-form">
          <Campo label="Compromiso">
            <select className="select" value={clave} onChange={(e) => setClave(e.target.value)}>
              {recurrentes.map((r) => (
                <option key={`${r.tipo}-${r.descripcion}`} value={r.descripcion}>
                  {r.descripcion} ({formatearMonto(String(Math.abs(Number(r.monto))), moneda)})
                </option>
              ))}
            </select>
          </Campo>
          <Campo label="Nuevo monto mensual" ayuda="(0 = darlo de baja)">
            <input
              className="input num"
              inputMode="decimal"
              placeholder="0,00"
              value={nuevo}
              onChange={(e) => setNuevo(e.target.value)}
            />
          </Campo>
        </div>
        <button type="submit" className="btn btn-secundario btn-bloque" disabled={enviando}>
          <Repeat size={15} /> {enviando ? 'Simulando…' : 'Simular cambio'}
        </button>
      </form>
    </Card>
  )
}

// ------------------------------------------------------------------ resultados (CU-07 paso 7)
function Resultado({ datos }: { datos: { nombre: string; r: ResultadoSimulacion } | null }) {
  if (!datos) {
    return (
      <Card etiqueta="Sin simulación">
        <Vacio icono={<Wand2 size={20} />}>
          <p>Completá el formulario para ver el balance futuro estimado, el nivel de riesgo y el impacto mensual.</p>
        </Vacio>
      </Card>
    )
  }
  const { nombre, r } = datos
  const riesgo = RIESGO_SIM[r.riesgo]
  const negativo = Number(r.variacion) < 0
  return (
    <div className="pila" aria-label="Resultado de la simulación" role="region">
      {r.mensaje && <Aviso tipo="info">{r.mensaje}</Aviso>}
      {r.avisos.map((a) => (
        <Aviso key={a} tipo="alerta">
          {a}
        </Aviso>
      ))}
      <article className="card kpi-sim" aria-label="Saldo actual">
        <span className="kpi-label">Saldo actual</span>
        <span className="kpi-valor">{formatearMonto(r.saldo_actual, r.moneda)}</span>
        <small className="muted">{r.moneda} disponibles</small>
      </article>
      <article className="card kpi-sim" aria-label="Saldo proyectado">
        <span className="kpi-label">Saldo proyectado</span>
        <span className="kpi-valor">{formatearMonto(r.saldo_proyectado, r.moneda)}</span>
        <small className="muted">
          Al cierre de {nombreMes(r.mes_referencia)}, luego de «{nombre}»
        </small>
      </article>
      <article className="card kpi-sim" aria-label="Variación">
        <span className="kpi-label">Variación</span>
        <span className={`kpi-valor ${negativo ? 'negativo' : 'positivo'}`}>
          {porcentaje(r.variacion_pct)}{' '}
          <small className="muted">{formatearMonto(r.variacion, r.moneda)}</small>
        </span>
        <small className="muted">Impacto contra la proyección base</small>
      </article>
      <article className={`card riesgo-sim ${riesgo.tono}`} aria-label="Evaluación de riesgo">
        <div className="fila" style={{ gap: '0.5rem' }}>
          <span className="kpi-label">Evaluación de riesgo</span>
          <span className={`badge ${riesgo.tono}`}>{riesgo.etiqueta}</span>
        </div>
        <strong>{riesgo.etiqueta}</strong>
        <p className="fila" style={{ gap: '0.45rem', alignItems: 'flex-start' }}>
          {r.riesgo === 'BAJO' ? <CheckCircle2 size={17} /> : <ShieldAlert size={17} />}
          <span>{r.mensaje_riesgo}</span>
        </p>
      </article>
    </div>
  )
}

function Impacto({ nombre, r }: { nombre: string; r: ResultadoSimulacion }) {
  const puntos = r.serie.map((p) => ({ fecha: p.fecha, base: Number(p.base), escenario: Number(p.escenario) }))
  return (
    <div className="grilla-impacto">
      <Card titulo="Impacto en tu saldo" eyebrow={`Escenario «${nombre}»`} className="card-grafico">
        <Comparativo puntos={puntos} moneda={r.moneda} />
        <ul className="leyenda leyenda-grafico">
          <li>
            <span className="punto" style={{ background: '#94a3b8' }} /> Proyección base
          </li>
          <li>
            <span className="punto" style={{ background: '#7c3aed' }} /> Con el escenario
          </li>
        </ul>
        <div className="mini-kpis">
          <div>
            <span className="muted">Saldo mínimo proyectado</span>
            <strong className={Number(r.escenario.saldo_minimo) <= 0 ? 'negativo' : ''}>
              {formatearMonto(r.escenario.saldo_minimo, r.moneda)}
            </strong>
            <small className="muted">el {fechaLarga(r.escenario.fecha_minimo)}</small>
          </div>
          <div>
            <span className="muted">Saldo al {fechaLarga(r.horizonte_hasta)}</span>
            <strong>{formatearMonto(r.escenario.saldo_final, r.moneda)}</strong>
            <small className="muted">base: {formatearMonto(r.base.saldo_final, r.moneda)}</small>
          </div>
          <div>
            <span className="muted">Quiebre de caja</span>
            <strong className={r.escenario.fecha_quiebre ? 'negativo' : ''}>
              {r.escenario.fecha_quiebre ? fechaLarga(r.escenario.fecha_quiebre) : 'No se proyecta'}
            </strong>
          </div>
        </div>
        <p className="nota-legal muted">{r.aviso}</p>
      </Card>
      <Card titulo="Impacto mensual proyectado" etiqueta="Impacto mensual">
        <div className="tabla-marco">
          <table>
            <thead>
              <tr>
                <th>Mes</th>
                <th className="num">Base</th>
                <th className="num">Escenario</th>
                <th className="num">Diferencia</th>
              </tr>
            </thead>
            <tbody>
              {r.meses.map((m) => (
                <tr key={m.mes}>
                  <td>{m.mes}</td>
                  <td className="num">{formatearMonto(m.saldo_base, r.moneda)}</td>
                  <td className={`num ${Number(m.saldo_escenario) < 0 ? 'negativo' : ''}`}>
                    {formatearMonto(m.saldo_escenario, r.moneda)}
                  </td>
                  <td className={`num ${Number(m.diferencia) < 0 ? 'negativo' : Number(m.diferencia) > 0 ? 'positivo' : ''}`}>
                    {formatearMonto(m.diferencia, r.moneda)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  )
}

// ------------------------------------------------------------------ comparación (H0015)
function TablaComparacion({ c }: { c: Comparacion }) {
  return (
    <div className="pila tabla-comparacion" style={{ marginTop: '1rem' }} role="region" aria-label="Comparación de escenarios">
      <Aviso tipo={c.recomendado_id ? 'ok' : 'info'}>{c.mensaje}</Aviso>
      {c.escenarios.length > 0 && (
        <div className="tabla-marco">
          <table>
            <thead>
              <tr>
                <th>Escenario</th>
                <th className="num">Saldo mínimo</th>
                <th className="num">vs. base</th>
                <th className="num">Saldo final</th>
                <th>Riesgo</th>
              </tr>
            </thead>
            <tbody>
              <tr className="fila-base">
                <td>Proyección base</td>
                <td className="num">{formatearMonto(c.base.saldo_minimo, c.moneda)}</td>
                <td className="num">—</td>
                <td className="num">{formatearMonto(c.base.saldo_final, c.moneda)}</td>
                <td>
                  <span className={`badge ${RIESGO_SIM[c.base.riesgo].tono}`}>{RIESGO_SIM[c.base.riesgo].etiqueta}</span>
                </td>
              </tr>
              {c.escenarios.map((e) => (
                <tr key={e.id} className={e.recomendado ? 'fila-recomendada' : ''}>
                  <td>
                    {e.nombre} {e.recomendado && <span className="badge ok">Recomendado</span>}
                  </td>
                  <td className={`num ${Number(e.metricas.saldo_minimo) <= 0 ? 'negativo' : ''}`}>
                    {formatearMonto(e.metricas.saldo_minimo, c.moneda)}
                  </td>
                  <td className={`num ${Number(e.diferencia_minimo) < 0 ? 'negativo' : ''}`}>
                    {formatearMonto(e.diferencia_minimo, c.moneda)}
                  </td>
                  <td className="num">{formatearMonto(e.metricas.saldo_final, c.moneda)}</td>
                  <td>
                    <span className={`badge ${RIESGO_SIM[e.metricas.riesgo].tono}`}>
                      {RIESGO_SIM[e.metricas.riesgo].etiqueta}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <p className="nota-legal muted">{c.aviso}</p>
    </div>
  )
}
