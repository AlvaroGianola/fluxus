import { useState, type FormEvent } from 'react'
import {
  finanzas,
  mensajeDeError,
  type Categoria,
  type Cuenta,
  type FiltrosHistorico,
  type Moneda,
  type Movimiento,
} from '../api/client.ts'
import Aviso, { type TipoAviso } from '../components/Aviso.tsx'
import { useCarga } from '../hooks/useCarga.ts'
import {
  MONEDAS,
  formatearFecha,
  formatearMonto,
  fechaISO,
  hoyISO,
  montoValido,
} from '../utils/formato.ts'

const POR_PAGINA = 25
const MSG_A1_CU14 = 'Los datos ingresados no son válidos. Verifique el monto y los campos requeridos.'
type Msg = { tipo: TipoAviso; texto: string } | null

/** CU-11 (consulta con filtros) + CU-14 (modificar) + baja de movimientos. */
export default function HistoricoPage() {
  const [filtros, setFiltros] = useState<FiltrosHistorico>({})
  const [borrador, setBorrador] = useState<FiltrosHistorico>({})
  const [pagina, setPagina] = useState(0)
  const [editando, setEditando] = useState<string | null>(null)
  const [msg, setMsg] = useState<Msg>(null)

  const aux = useCarga(async () => {
    const [cuentas, categorias] = await Promise.all([finanzas.cuentas(), finanzas.categorias()])
    return { cuentas, categorias }
  })
  const { datos, error, cargando, recargar } = useCarga(
    () => finanzas.historico({ ...filtros, limite: POR_PAGINA, desplazamiento: pagina * POR_PAGINA }),
    [filtros, pagina],
  )

  function buscar(e: FormEvent) {
    e.preventDefault()
    setPagina(0)
    setFiltros({ ...borrador })
  }

  function limpiar() {
    setBorrador({})
    setPagina(0)
    setFiltros({})
  }

  async function eliminar(m: Movimiento) {
    if (!window.confirm('¿Eliminar este movimiento? El balance se va a recalcular.')) return
    try {
      setMsg({ tipo: 'ok', texto: (await finanzas.eliminar(m.id)).mensaje })
      await recargar()
    } catch (err) {
      setMsg({ tipo: 'error', texto: mensajeDeError(err) })
    }
  }

  const set = (k: keyof FiltrosHistorico) => (e: { target: { value: string } }) =>
    setBorrador({ ...borrador, [k]: e.target.value })
  const totalPaginas = datos ? Math.max(1, Math.ceil(datos.total / POR_PAGINA)) : 1

  return (
    <main className="pagina">
      <h1>Histórico</h1>
      <form onSubmit={buscar} className="filtros" aria-label="Filtros">
        <label>
          Desde
          <input type="date" value={borrador.desde ?? ''} onChange={set('desde')} />
        </label>
        <label>
          Hasta
          <input type="date" value={borrador.hasta ?? ''} onChange={set('hasta')} />
        </label>
        <label>
          Tipo
          <select value={borrador.tipo ?? ''} onChange={set('tipo')}>
            <option value="">Todos</option>
            <option value="INGRESO">Ingreso</option>
            <option value="GASTO">Gasto</option>
          </select>
        </label>
        <label>
          Cuenta
          <select value={borrador.cuenta_id ?? ''} onChange={set('cuenta_id')}>
            <option value="">Todas</option>
            {aux.datos?.cuentas.map((c) => (
              <option key={c.id} value={c.id}>
                {c.alias}
              </option>
            ))}
          </select>
        </label>
        <label>
          Categoría
          <select value={borrador.categoria_id ?? ''} onChange={set('categoria_id')}>
            <option value="">Todas</option>
            {aux.datos?.categorias.map((c) => (
              <option key={c.id} value={c.id}>
                {c.nombre}
              </option>
            ))}
          </select>
        </label>
        <button type="submit">Buscar</button>
      </form>

      {msg && <Aviso tipo={msg.tipo}>{msg.texto}</Aviso>}
      {error && <Aviso tipo="error">{error}</Aviso>}
      {cargando && !datos && <p>Cargando…</p>}

      {datos && datos.items.length === 0 && (
        <>
          <Aviso tipo="info">
            {datos.mensaje ??
              'No se encontraron movimientos que coincidan con los criterios de búsqueda seleccionados.'}
          </Aviso>
          <button type="button" className="secundario" onClick={limpiar}>
            Limpiar filtros
          </button>
        </>
      )}

      {datos && datos.items.length > 0 && (
        <>
          <table>
            <thead>
              <tr>
                <th>Fecha</th>
                <th>Descripción</th>
                <th>Cuenta</th>
                <th>Categoría</th>
                <th className="num">Monto</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {datos.items.map((m) =>
                editando === m.id && aux.datos ? (
                  <tr key={m.id}>
                    <td colSpan={6}>
                      <EditarMovimiento
                        movimiento={m}
                        cuentas={aux.datos.cuentas}
                        categorias={aux.datos.categorias}
                        onCancelar={() => setEditando(null)}
                        onGuardado={async (texto) => {
                          setEditando(null)
                          setMsg({ tipo: 'ok', texto })
                          await recargar()
                        }}
                      />
                    </td>
                  </tr>
                ) : (
                  <tr key={m.id}>
                    <td>{formatearFecha(m.fecha)}</td>
                    <td>{m.descripcion ?? <span className="nota">—</span>}</td>
                    <td>{m.cuenta_alias}</td>
                    <td>{m.categoria_nombre ?? ''}</td>
                    <td className={`num ${m.tipo === 'GASTO' || Number(m.monto) < 0 ? 'negativo' : 'positivo'}`}>
                      {m.tipo === 'GASTO' ? '−' : ''}
                      {formatearMonto(m.monto, m.moneda)}
                    </td>
                    <td className="acciones">
                      {m.tipo !== 'AJUSTE' && (
                        <button type="button" className="link" onClick={() => setEditando(m.id)}>
                          Editar
                        </button>
                      )}
                      <button type="button" className="link peligro" onClick={() => void eliminar(m)}>
                        Eliminar
                      </button>
                    </td>
                  </tr>
                ),
              )}
            </tbody>
          </table>
          <p className="paginado">
            <button type="button" className="secundario" disabled={pagina === 0} onClick={() => setPagina(pagina - 1)}>
              Anterior
            </button>
            Página {pagina + 1} de {totalPaginas} · {datos.total} movimientos
            <button
              type="button"
              className="secundario"
              disabled={pagina + 1 >= totalPaginas}
              onClick={() => setPagina(pagina + 1)}
            >
              Siguiente
            </button>
          </p>
        </>
      )}
    </main>
  )
}

function EditarMovimiento({
  movimiento: m,
  cuentas,
  categorias,
  onCancelar,
  onGuardado,
}: {
  movimiento: Movimiento
  cuentas: Cuenta[]
  categorias: Categoria[]
  onCancelar: () => void
  onGuardado: (mensaje: string) => Promise<void>
}) {
  const [tipo, setTipo] = useState(m.tipo as 'INGRESO' | 'GASTO')
  const [monto, setMonto] = useState(m.monto)
  const [moneda, setMoneda] = useState<Moneda>(m.moneda)
  const [descripcion, setDescripcion] = useState(m.descripcion ?? '')
  const [fecha, setFecha] = useState(fechaISO(m.fecha))
  const [cuentaId, setCuentaId] = useState(m.cuenta_id)
  const [categoriaId, setCategoriaId] = useState(m.categoria_id ?? '')
  const [error, setError] = useState<string | null>(null)

  async function guardar(e: FormEvent) {
    e.preventDefault()
    if (!montoValido(monto)) {
      setError(MSG_A1_CU14)
      return
    }
    // Solo se mandan los campos que cambiaron (la API detecta "sin cambios", CU-14 A4).
    const cambios: Record<string, string | undefined> = {}
    if (tipo !== m.tipo) cambios.tipo = tipo
    if (monto.replace(',', '.') !== m.monto) cambios.monto = monto.replace(',', '.')
    if (moneda !== m.moneda) cambios.moneda = moneda
    if (descripcion !== (m.descripcion ?? '')) cambios.descripcion = descripcion
    if (fecha !== fechaISO(m.fecha)) cambios.fecha = fecha
    if (cuentaId !== m.cuenta_id) cambios.cuenta_id = cuentaId
    if (tipo === 'GASTO' && categoriaId !== (m.categoria_id ?? '')) cambios.categoria_id = categoriaId || undefined
    try {
      const r = await finanzas.modificar(m.id, cambios)
      await onGuardado(r.mensaje)
    } catch (err) {
      setError(mensajeDeError(err))
    }
  }

  return (
    <form onSubmit={guardar} className="grilla edicion" aria-label="Editar movimiento">
      <label>
        Tipo
        <select value={tipo} onChange={(e) => setTipo(e.target.value as 'INGRESO' | 'GASTO')}>
          <option value="INGRESO">Ingreso</option>
          <option value="GASTO">Gasto</option>
        </select>
      </label>
      <label>
        Monto
        <input inputMode="decimal" value={monto} onChange={(e) => setMonto(e.target.value)} />
      </label>
      <label>
        Moneda
        <select value={moneda} onChange={(e) => setMoneda(e.target.value as Moneda)}>
          {MONEDAS.map((x) => (
            <option key={x}>{x}</option>
          ))}
        </select>
      </label>
      <label>
        Fecha
        <input type="date" value={fecha} max={hoyISO()} onChange={(e) => setFecha(e.target.value)} />
      </label>
      <label>
        Cuenta
        <select value={cuentaId} onChange={(e) => setCuentaId(e.target.value)}>
          {cuentas.map((c) => (
            <option key={c.id} value={c.id}>
              {c.alias}
            </option>
          ))}
        </select>
      </label>
      {tipo === 'GASTO' && (
        <label>
          Categoría
          <select value={categoriaId} onChange={(e) => setCategoriaId(e.target.value)}>
            {categorias.map((c) => (
              <option key={c.id} value={c.id}>
                {c.nombre}
              </option>
            ))}
          </select>
        </label>
      )}
      <label className="ancho">
        Descripción
        <input value={descripcion} onChange={(e) => setDescripcion(e.target.value)} maxLength={200} />
      </label>
      {error && <Aviso tipo="error">{error}</Aviso>}
      <div className="botones">
        <button type="submit">Guardar cambios</button>
        <button type="button" className="secundario" onClick={onCancelar}>
          Cancelar
        </button>
      </div>
    </form>
  )
}
