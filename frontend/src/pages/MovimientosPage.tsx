import { useEffect, useState, type FormEvent } from 'react'
import { useSearchParams } from 'react-router-dom'
import {
  ArrowDownLeft,
  ArrowUpRight,
  Download,
  Sparkles,
  Filter,
  Pencil,
  Plus,
  Scale,
  Search,
  Trash2,
  Upload,
  X,
} from 'lucide-react'
import { categorizacion, finanzas, mensajeDeError, type FiltrosHistorico, type Movimiento } from '../api/client.ts'
import Aviso, { type TipoAviso } from '../components/Aviso.tsx'
import { useConfirmar } from '../hooks/useConfirmar.ts'
import ImportarMovimientos from '../components/ImportarMovimientos.tsx'
import MovimientoForm from '../components/MovimientoForm.tsx'
import {
  Card,
  ChipCategoria,
  ChipOrigen,
  Drawer,
  Esqueleto,
  Kpi,
  MontoMovimiento,
  TipoMovimiento,
  Vacio,
} from '../components/ui.tsx'
import { useCarga } from '../hooks/useCarga.ts'
import { useMoneda } from '../layout/MonedaContext.tsx'
import { MONEDAS, formatearFechaCorta, formatearMonto } from '../utils/formato.ts'

const POR_PAGINA = 20
const MSG_SIN_RESULTADOS =
  'No se encontraron movimientos que coincidan con los criterios de búsqueda seleccionados.'
type Msg = { tipo: TipoAviso; texto: string }
type Panel = { kind: 'nuevo' } | { kind: 'editar'; m: Movimiento } | { kind: 'importar' } | null

const ETIQUETAS: Record<string, string> = {
  q: 'Búsqueda',
  desde: 'Desde',
  hasta: 'Hasta',
  tipo: 'Tipo',
  moneda: 'Moneda',
  cuenta_id: 'Cuenta',
  categoria_id: 'Categoría',
}

/** Prototipo "Movimientos financieros": CU-11 (histórico), CU-01/02/03 (alta) y CU-14 (edición). */
export default function MovimientosPage() {
  const { moneda } = useMoneda()
  const confirmar = useConfirmar()
  const [params, setParams] = useSearchParams()
  const [filtros, setFiltros] = useState<FiltrosHistorico>({ q: params.get('q') ?? undefined })
  const [busqueda, setBusqueda] = useState(params.get('q') ?? '')
  const [pagina, setPagina] = useState(0)
  const [panel, setPanel] = useState<Panel>(params.get('nuevo') ? { kind: 'nuevo' } : null)
  const [mensajes, setMensajes] = useState<Msg[]>([])

  // La búsqueda de la barra superior llega por ?q=
  useEffect(() => {
    const q = params.get('q') ?? ''
    setBusqueda(q)
    setPagina(0)
    setFiltros((f) => ({ ...f, q: q || undefined }))
  }, [params])

  const aux = useCarga(async () => {
    const [cuentas, categorias] = await Promise.all([finanzas.cuentas(), finanzas.categorias()])
    return { cuentas, categorias }
  })
  const metricas = useCarga(() => categorizacion.metricas())
  const { datos, error, cargando, recargar: recargarLista } = useCarga(
    () => finanzas.historico({ ...filtros, limite: POR_PAGINA, desplazamiento: pagina * POR_PAGINA }),
    [filtros, pagina],
  )

  const recargar = async () => {
    await Promise.all([recargarLista(), metricas.recargar()])
  }
  const uso = metricas.datos?.uso
  const pctAuto = uso && uso.gastos ? Math.round((uso.automaticos / uso.gastos) * 100) : 0

  const monedaKpi = (filtros.moneda as typeof moneda | undefined) ?? moneda
  const totales = datos?.totales.find((t) => t.moneda === monedaKpi)
  const activos = Object.entries(filtros).filter(([, v]) => v !== undefined && v !== '')
  const totalPaginas = datos ? Math.max(1, Math.ceil(datos.total / POR_PAGINA)) : 1

  function setFiltro(k: keyof FiltrosHistorico, v: string) {
    setPagina(0)
    setFiltros((f) => ({ ...f, [k]: v || undefined }))
  }

  function quitar(k: string) {
    if (k === 'q') {
      setBusqueda('')
      setParams({}, { replace: true })
    }
    setFiltro(k as keyof FiltrosHistorico, '')
  }

  function limpiar() {
    setBusqueda('')
    setParams({}, { replace: true })
    setPagina(0)
    setFiltros({})
  }

  function buscar(e: FormEvent) {
    e.preventDefault()
    setFiltro('q', busqueda.trim())
  }

  function valorChip(k: string, v: string): string {
    if (k === 'cuenta_id') return aux.datos?.cuentas.find((c) => c.id === v)?.alias ?? v
    if (k === 'categoria_id') return aux.datos?.categorias.find((c) => c.id === v)?.nombre ?? v
    if (k === 'tipo') return v === 'INGRESO' ? 'Ingreso' : 'Gasto'
    return v
  }

  async function exportar() {
    try {
      await finanzas.exportar(filtros)
    } catch (err) {
      setMensajes([{ tipo: 'error', texto: mensajeDeError(err) }])
    }
  }

  async function eliminar(m: Movimiento) {
    const ok = await confirmar({ titulo: 'Eliminar movimiento', mensaje: '¿Eliminar este movimiento? El balance se va a recalcular.' })
    if (!ok) return
    try {
      setMensajes([{ tipo: 'ok', texto: (await finanzas.eliminar(m.id)).mensaje }])
      await recargar()
    } catch (err) {
      setMensajes([{ tipo: 'error', texto: mensajeDeError(err) }])
    }
  }

  const color = (id: string | null) => aux.datos?.categorias.find((c) => c.id === id)?.color

  return (
    <>
      <div className="encabezado">
        <p>Analizá tus ingresos y gastos, filtrá y exportá tu historial.</p>
        <div className="fila">
          <button
            type="button"
            className="btn btn-secundario"
            onClick={() => setPanel({ kind: 'importar' })}
            disabled={aux.datos?.cuentas.length === 0}
          >
            <Upload size={16} /> Importar
          </button>
          <button type="button" className="btn btn-secundario" onClick={() => void exportar()}>
            <Download size={16} /> Exportar CSV
          </button>
          <button
            type="button"
            className="btn btn-primario"
            onClick={() => setPanel({ kind: 'nuevo' })}
            disabled={aux.datos?.cuentas.length === 0}
          >
            <Plus size={16} /> Nuevo movimiento
          </button>
        </div>
      </div>

      {mensajes.map((m) => (
        <Aviso key={m.texto} tipo={m.tipo}>
          {m.texto}
        </Aviso>
      ))}

      <div className="kpis">
        <Kpi label="Ingresos" valor={formatearMonto(totales?.ingresos ?? '0', monedaKpi)} icono={<ArrowUpRight size={18} />} color="verde" badge={`Filtro actual · ${monedaKpi}`} cargando={!datos} />
        <Kpi label="Gastos" valor={formatearMonto(totales?.gastos ?? '0', monedaKpi)} icono={<ArrowDownLeft size={18} />} color="rosa" badge={`Filtro actual · ${monedaKpi}`} cargando={!datos} />
        <Kpi label="Resultado neto" valor={formatearMonto(totales?.neto ?? '0', monedaKpi)} icono={<Scale size={18} />} color="pizarra" badge={Number(totales?.neto ?? 0) >= 0 ? 'Superávit' : 'Déficit'} badgeTono={Number(totales?.neto ?? 0) >= 0 ? 'ok' : 'peligro'} cargando={!datos} />
        <Kpi
          label="Categorías automáticas"
          valor={`${pctAuto}%`}
          icono={<Sparkles size={18} />}
          color="ambar"
          badge={uso ? `${uso.automaticos} de ${uso.gastos} gastos` : 'NLP'}
          cargando={!metricas.datos && !metricas.error}
        />
      </div>

      <Card eyebrow="Filtros avanzados" titulo="Buscador y segmentación" etiqueta="Filtros">
        <div className="pila">
          <form onSubmit={buscar} className="input-con-icono">
            <Search size={16} />
            <input
              className="input"
              placeholder="Buscar por descripción o categoría (Enter)"
              aria-label="Buscar por descripción o categoría"
              value={busqueda}
              onChange={(e) => setBusqueda(e.target.value)}
            />
          </form>
          <div className="filtros">
            <label className="campo">
              <span className="sr-only">Desde</span>
              <input className="input" type="date" aria-label="Desde" value={filtros.desde ?? ''} onChange={(e) => setFiltro('desde', e.target.value)} />
            </label>
            <label className="campo">
              <span className="sr-only">Hasta</span>
              <input className="input" type="date" aria-label="Hasta" value={filtros.hasta ?? ''} onChange={(e) => setFiltro('hasta', e.target.value)} />
            </label>
            <select className="select" aria-label="Categoría" value={filtros.categoria_id ?? ''} onChange={(e) => setFiltro('categoria_id', e.target.value)}>
              <option value="">Categoría</option>
              {aux.datos?.categorias.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.nombre}
                </option>
              ))}
            </select>
            <select className="select" aria-label="Filtrar por moneda" value={filtros.moneda ?? ''} onChange={(e) => setFiltro('moneda', e.target.value)}>
              <option value="">Moneda</option>
              {MONEDAS.map((m) => (
                <option key={m}>{m}</option>
              ))}
            </select>
            <select className="select" aria-label="Tipo" value={filtros.tipo ?? ''} onChange={(e) => setFiltro('tipo', e.target.value)}>
              <option value="">Todos</option>
              <option value="INGRESO">Ingresos</option>
              <option value="GASTO">Gastos</option>
            </select>
            <select className="select" aria-label="Cuenta" value={filtros.cuenta_id ?? ''} onChange={(e) => setFiltro('cuenta_id', e.target.value)}>
              <option value="">Cuenta</option>
              {aux.datos?.cuentas.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.alias}
                </option>
              ))}
            </select>
          </div>
          {activos.length > 0 && (
            <div className="fila" style={{ flexWrap: 'wrap', gap: '0.5rem' }}>
              <span className="badge">
                <Filter size={12} /> Filtros activos
              </span>
              {activos.map(([k, v]) => (
                <span key={k} className="chip">
                  {ETIQUETAS[k]}: {valorChip(k, String(v))}
                  <button type="button" aria-label={`Quitar filtro ${ETIQUETAS[k]}`} onClick={() => quitar(k)}>
                    <X size={13} />
                  </button>
                </span>
              ))}
              <button type="button" className="link-boton" style={{ fontSize: '0.82rem' }} onClick={limpiar}>
                Limpiar todo
              </button>
            </div>
          )}
        </div>
      </Card>

      <Card
        eyebrow="Historial"
        titulo="Últimos movimientos"
        etiqueta="Últimos movimientos"
        acciones={datos && <span className="badge">{datos.total} registros</span>}
      >
        {error && <Aviso tipo="error">{error}</Aviso>}
        {cargando && !datos && <Esqueleto alto={240} />}
        {datos && datos.items.length === 0 && (
          <Vacio icono={<Search size={20} />}>
            <p>{datos.mensaje ?? MSG_SIN_RESULTADOS}</p>
            {activos.length > 0 && (
              <button type="button" className="btn btn-secundario" onClick={limpiar}>
                Limpiar filtros
              </button>
            )}
          </Vacio>
        )}
        {datos && datos.items.length > 0 && (
          <>
            <div className="tabla-marco">
              <table>
                <thead>
                  <tr>
                    <th>Fecha</th>
                    <th>Descripción</th>
                    <th>Categoría</th>
                    <th className="ocultar-movil">Tipo</th>
                    <th className="ocultar-movil">Categorización</th>
                    <th className="derecha">Monto</th>
                    <th className="ocultar-movil">Moneda</th>
                    <th className="ocultar-movil">Cuenta</th>
                    <th>
                      <span className="sr-only">Acciones</span>
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {datos.items.map((m) => (
                    <tr key={m.id}>
                      <td className="muted" style={{ whiteSpace: 'nowrap' }}>
                        {formatearFechaCorta(m.fecha)}
                      </td>
                      <td className="desc">{m.descripcion ?? <span className="muted">—</span>}</td>
                      <td>
                        {m.tipo === 'INGRESO' ? (
                          <span className="chip ingreso">Ingreso</span>
                        ) : m.tipo === 'AJUSTE' ? (
                          <span className="chip">Ajuste</span>
                        ) : (
                          <ChipCategoria nombre={m.categoria_nombre} color={color(m.categoria_id)} />
                        )}
                      </td>
                      <td className="ocultar-movil">
                        <TipoMovimiento tipo={m.tipo} />
                      </td>
                      <td className="ocultar-movil">
                        <ChipOrigen origen={m.categoria_origen} confianza={m.categoria_confianza} />
                      </td>
                      <td className="derecha">
                        <MontoMovimiento m={m} />
                      </td>
                      <td className="ocultar-movil muted">{m.moneda}</td>
                      <td className="ocultar-movil muted">{m.cuenta_alias}</td>
                      <td className="derecha" style={{ whiteSpace: 'nowrap' }}>
                        {m.tipo !== 'AJUSTE' && (
                          <button type="button" className="btn btn-fantasma btn-icono" aria-label="Editar" onClick={() => setPanel({ kind: 'editar', m })}>
                            <Pencil size={15} />
                          </button>
                        )}
                        <button type="button" className="btn btn-fantasma btn-icono" aria-label="Eliminar" onClick={() => void eliminar(m)}>
                          <Trash2 size={15} />
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="paginado">
              <span>
                Página {pagina + 1} de {totalPaginas}
              </span>
              <div className="fila">
                <button type="button" className="btn btn-secundario btn-chico" disabled={pagina === 0} onClick={() => setPagina(pagina - 1)}>
                  Anterior
                </button>
                <button type="button" className="btn btn-secundario btn-chico" disabled={pagina + 1 >= totalPaginas} onClick={() => setPagina(pagina + 1)}>
                  Siguiente
                </button>
              </div>
            </div>
          </>
        )}
      </Card>

      {panel?.kind === 'importar' && aux.datos && (
        <Drawer
          titulo="Importar movimientos"
          descripcion="Subí un CSV o un Excel, revisá la vista previa y elegí qué importar."
          onCerrar={() => setPanel(null)}
          ancho
        >
          <ImportarMovimientos cuentas={aux.datos.cuentas} onCambio={() => void recargar()} />
        </Drawer>
      )}

      {panel && panel.kind !== 'importar' && aux.datos && (
        <Drawer
          titulo={panel.kind === 'nuevo' ? 'Nuevo movimiento' : 'Editar movimiento'}
          descripcion={panel.kind === 'nuevo' ? 'Registrá un ingreso o un gasto.' : 'El balance se recalcula al guardar.'}
          onCerrar={() => {
            setPanel(null)
            if (params.get('nuevo')) setParams({}, { replace: true })
          }}
        >
          <MovimientoForm
            cuentas={aux.datos.cuentas}
            categorias={aux.datos.categorias}
            movimiento={panel.kind === 'editar' ? panel.m : undefined}
            onListo={(res) => {
              setPanel(null)
              setMensajes([
                { tipo: 'ok', texto: res.mensaje },
                ...(res.advertencia ? [{ tipo: 'alerta' as const, texto: res.advertencia }] : []),
              ])
              void recargar()
            }}
          />
        </Drawer>
      )}
    </>
  )
}
