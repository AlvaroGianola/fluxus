import { useState, type FormEvent } from 'react'
import { ArrowLeft, Download, FileSpreadsheet, Undo2, UploadCloud } from 'lucide-react'
import { importacion, mensajeDeError, type Cuenta, type VistaImport } from '../api/client.ts'
import { formatearFecha } from '../utils/formato.ts'
import Aviso, { type TipoAviso } from './Aviso.tsx'
import { Campo, ChipOrigen, MontoMovimiento } from './ui.tsx'

type Paso =
  | { kind: 'archivo' }
  | { kind: 'vista'; vista: VistaImport }
  | { kind: 'listo'; mensaje: string; lote: string }

const ESTADOS = {
  VALIDA: { texto: 'Válida', clase: 'ok' },
  DUPLICADO: { texto: 'Duplicado', clase: 'alerta' },
  ERROR: { texto: 'Error', clase: 'peligro' },
} as const

const CAMPOS: Record<string, string> = {
  fecha: 'Fecha',
  descripcion: 'Descripción',
  monto: 'Monto',
  debito: 'Débito',
  credito: 'Crédito',
  tipo: 'Tipo',
  moneda: 'Moneda',
  categoria: 'Categoría',
  cuenta: 'Cuenta',
}

/**
 * CU-19 (agregado): importar movimientos desde CSV o Excel.
 * Paso 1: archivo y cuenta · Paso 2: vista previa y selección · Paso 3: resultado (deshacer).
 */
export default function ImportarMovimientos({
  cuentas,
  onCambio,
}: {
  cuentas: Cuenta[]
  /** se llama cuando se importó o se deshizo algo (para recargar la lista) */
  onCambio: () => void
}) {
  const [paso, setPaso] = useState<Paso>({ kind: 'archivo' })
  const [archivo, setArchivo] = useState<File | null>(null)
  const [cuentaId, setCuentaId] = useState(cuentas.find((c) => c.es_principal)?.id ?? cuentas[0]?.id ?? '')
  const [elegidas, setElegidas] = useState<Set<number>>(new Set())
  const [msg, setMsg] = useState<{ tipo: TipoAviso; texto: string } | null>(null)
  const [trabajando, setTrabajando] = useState(false)

  async function previsualizar(e: FormEvent) {
    e.preventDefault()
    if (!archivo) return
    setMsg(null)
    setTrabajando(true)
    try {
      const vista = await importacion.previsualizar(archivo, cuentaId || undefined)
      setElegidas(new Set(vista.filas.filter((f) => f.estado === 'VALIDA').map((f) => f.numero)))
      setPaso({ kind: 'vista', vista })
    } catch (err) {
      setMsg({ tipo: 'error', texto: mensajeDeError(err) })
    } finally {
      setTrabajando(false)
    }
  }

  async function confirmar() {
    if (!archivo) return
    setMsg(null)
    setTrabajando(true)
    try {
      const r = await importacion.importar(archivo, [...elegidas].sort((a, b) => a - b), cuentaId || undefined)
      setPaso({ kind: 'listo', mensaje: r.mensaje, lote: r.lote })
      onCambio()
    } catch (err) {
      setMsg({ tipo: 'error', texto: mensajeDeError(err) })
    } finally {
      setTrabajando(false)
    }
  }

  async function deshacer(lote: string) {
    setTrabajando(true)
    try {
      const r = await importacion.deshacer(lote)
      setMsg({ tipo: 'info', texto: r.mensaje })
      setPaso({ kind: 'archivo' })
      setArchivo(null)
      onCambio()
    } catch (err) {
      setMsg({ tipo: 'error', texto: mensajeDeError(err) })
    } finally {
      setTrabajando(false)
    }
  }

  function alternar(numero: number) {
    const s = new Set(elegidas)
    if (s.has(numero)) s.delete(numero)
    else s.add(numero)
    setElegidas(s)
  }

  // ---------------------------------------------------------------- paso 3
  if (paso.kind === 'listo') {
    return (
      <div className="pila">
        <Aviso tipo="ok">{paso.mensaje}</Aviso>
        <p className="muted">
          ¿Subiste el archivo equivocado? Podés deshacer toda la importación: se eliminan esos movimientos y se
          recalculan los saldos.
        </p>
        <div className="fila">
          <button type="button" className="btn btn-secundario" disabled={trabajando} onClick={() => void deshacer(paso.lote)}>
            <Undo2 size={16} /> Deshacer importación
          </button>
          <button
            type="button"
            className="btn btn-primario"
            onClick={() => {
              setPaso({ kind: 'archivo' })
              setArchivo(null)
            }}
          >
            Importar otro archivo
          </button>
        </div>
      </div>
    )
  }

  // ---------------------------------------------------------------- paso 2
  if (paso.kind === 'vista') {
    const { vista } = paso
    const seleccionables = vista.filas.filter((f) => f.estado !== 'ERROR')
    const todas = seleccionables.length > 0 && seleccionables.every((f) => elegidas.has(f.numero))
    return (
      <div className="pila">
        <div className="fila" style={{ flexWrap: 'wrap', gap: '0.5rem' }}>
          <span className="badge">{vista.total} filas</span>
          <span className="badge ok">{vista.validas} válidas</span>
          {vista.duplicadas > 0 && <span className="badge alerta">{vista.duplicadas} posibles duplicados</span>}
          {vista.con_error > 0 && <span className="badge peligro">{vista.con_error} con errores</span>}
        </div>
        <p className="muted">
          Columnas detectadas:{' '}
          {Object.entries(vista.columnas)
            .map(([campo, encabezado]) => `${CAMPOS[campo] ?? campo} ← «${encabezado}»`)
            .join(' · ')}
        </p>
        {vista.duplicadas > 0 && (
          <Aviso tipo="alerta">
            Los posibles duplicados quedan sin marcar. Tildalos si querés importarlos igual.
          </Aviso>
        )}
        {msg && <Aviso tipo={msg.tipo}>{msg.texto}</Aviso>}
        <div className="tabla-marco" style={{ maxHeight: '52vh', overflowY: 'auto' }}>
          <table>
            <thead>
              <tr>
                <th>
                  <input
                    type="checkbox"
                    aria-label="Elegir todas"
                    checked={todas}
                    onChange={() =>
                      setElegidas(todas ? new Set() : new Set(seleccionables.map((f) => f.numero)))
                    }
                  />
                </th>
                <th>Fila</th>
                <th>Fecha</th>
                <th>Descripción</th>
                <th className="ocultar-movil">Categoría</th>
                <th className="derecha">Monto</th>
                <th>Estado</th>
              </tr>
            </thead>
            <tbody>
              {vista.filas.map((f) => (
                <tr key={f.numero} className={f.estado === 'ERROR' ? 'fila-error' : f.estado === 'DUPLICADO' ? 'fila-duplicada' : ''}>
                  <td>
                    <input
                      type="checkbox"
                      aria-label={`Elegir fila ${f.numero}`}
                      disabled={f.estado === 'ERROR'}
                      checked={elegidas.has(f.numero)}
                      onChange={() => alternar(f.numero)}
                    />
                  </td>
                  <td className="muted">{f.numero}</td>
                  <td className="muted" style={{ whiteSpace: 'nowrap' }}>
                    {f.fecha ? formatearFecha(`${f.fecha}T12:00:00-03:00`) : '—'}
                  </td>
                  <td>
                    <span className="desc">{f.descripcion ?? '—'}</span>
                    {f.cuenta_alias && <span className="nota-fila muted">{f.cuenta_alias}</span>}
                    {f.errores.map((e) => (
                      <span key={e} className="nota-fila error">
                        {e}
                      </span>
                    ))}
                    {f.avisos.map((a) => (
                      <span key={a} className="nota-fila aviso">
                        {a}
                      </span>
                    ))}
                  </td>
                  <td className="ocultar-movil">
                    {f.categoria_nombre ?? (f.tipo === 'INGRESO' ? 'Ingreso' : '—')}
                    {f.categoria_metodo && f.categoria_metodo !== 'MANUAL' && (
                      <span className="nota-fila">
                        <ChipOrigen origen={f.categoria_metodo} />
                      </span>
                    )}
                  </td>
                  <td className="derecha">
                    {f.tipo && f.monto && f.moneda ? <MontoMovimiento m={{ tipo: f.tipo, monto: f.monto, moneda: f.moneda }} /> : '—'}
                  </td>
                  <td>
                    <span className={`badge ${ESTADOS[f.estado].clase}`}>{ESTADOS[f.estado].texto}</span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="fila entre" style={{ flexWrap: 'wrap' }}>
          <button type="button" className="btn btn-fantasma" onClick={() => setPaso({ kind: 'archivo' })}>
            <ArrowLeft size={16} /> Elegir otro archivo
          </button>
          <button type="button" className="btn btn-primario" disabled={elegidas.size === 0 || trabajando} onClick={() => void confirmar()}>
            {trabajando ? 'Importando…' : `Importar ${elegidas.size} movimientos`}
          </button>
        </div>
      </div>
    )
  }

  // ---------------------------------------------------------------- paso 1
  return (
    <form onSubmit={previsualizar} className="pila">
      <label className={`zona-archivo ${archivo ? 'activa' : ''}`}>
        <input
          type="file"
          accept=".csv,.xlsx,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
          aria-label="Archivo a importar"
          onChange={(e) => setArchivo(e.target.files?.[0] ?? null)}
        />
        {archivo ? <FileSpreadsheet size={28} /> : <UploadCloud size={28} />}
        <strong style={{ color: 'var(--texto)' }}>{archivo ? archivo.name : 'Elegí un archivo .csv o .xlsx'}</strong>
        <span className="muted">Hasta 2 MB y 5.000 filas. Columnas mínimas: Fecha y Monto (o Débito/Crédito).</span>
      </label>
      <Campo label="Cuenta de destino" ayuda="(se usa cuando el archivo no trae columna «Cuenta»)">
        <select className="select" value={cuentaId} onChange={(e) => setCuentaId(e.target.value)}>
          {cuentas.map((c) => (
            <option key={c.id} value={c.id}>
              {c.alias} ({c.moneda})
            </option>
          ))}
          <option value="">Usar la columna «Cuenta» del archivo</option>
        </select>
      </Campo>
      <p className="muted">
        Montos negativos o la columna «Tipo» indican los gastos. Las categorías se buscan por nombre; si faltan o no
        coinciden, el gasto se categoriza automáticamente. También podés subir un archivo generado con «Exportar CSV».
      </p>
      {msg && <Aviso tipo={msg.tipo}>{msg.texto}</Aviso>}
      <div className="fila entre" style={{ flexWrap: 'wrap' }}>
        <button
          type="button"
          className="btn btn-fantasma"
          onClick={() => void importacion.plantilla().catch((err) => setMsg({ tipo: 'error', texto: mensajeDeError(err) }))}
        >
          <Download size={16} /> Descargar plantilla
        </button>
        <button type="submit" className="btn btn-primario" disabled={!archivo || trabajando}>
          {trabajando ? 'Leyendo…' : 'Ver vista previa'}
        </button>
      </div>
    </form>
  )
}
