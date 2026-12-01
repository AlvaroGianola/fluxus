import { useEffect, useState, type FormEvent } from 'react'
import { ArrowDownLeft, ArrowUpRight, Sparkles } from 'lucide-react'
import {
  categorizacion,
  finanzas,
  mensajeDeError,
  type OrigenCategoria,
  type Categoria,
  type Cuenta,
  type Moneda,
  type Movimiento,
} from '../api/client.ts'
import { MONEDAS, MSG_MONTO_INVALIDO, fechaISO, hoyISO, montoValido } from '../utils/formato.ts'
import Aviso from './Aviso.tsx'
import { Campo, ChipOrigen } from './ui.tsx'

/** Valor del select para "que la categorice el sistema" (CU-05). */
const AUTO = '__auto'

/** Palabra clave para una regla a partir de la descripción (sin números ni signos). */
function claveRegla(descripcion: string): string {
  return descripcion
    .toLowerCase()
    .replace(/[0-9*#/_.-]+/g, ' ')
    .replace(/\s+/g, ' ')
    .trim()
    .slice(0, 50)
}

export interface ResultadoForm {
  mensaje: string
  advertencia?: string | null
}

/**
 * Alta (CU-01/02/03) o edición (CU-14) de un movimiento. En la edición solo se envían
 * los campos que cambiaron; si no cambió nada, la API responde CU-14 A4.
 */
export default function MovimientoForm({
  cuentas,
  categorias,
  movimiento,
  onListo,
}: {
  cuentas: Cuenta[]
  categorias: Categoria[]
  movimiento?: Movimiento
  onListo: (r: ResultadoForm) => void
}) {
  const m = movimiento
  const [tipo, setTipo] = useState<'INGRESO' | 'GASTO'>(m?.tipo === 'INGRESO' ? 'INGRESO' : 'GASTO')
  const [cuentaId, setCuentaId] = useState(m?.cuenta_id ?? cuentas[0]?.id ?? '')
  const cuenta = cuentas.find((c) => c.id === cuentaId)
  const [monto, setMonto] = useState(m?.monto ?? '')
  const [moneda, setMoneda] = useState<Moneda | ''>(m?.moneda ?? '')
  const [categoriaId, setCategoriaId] = useState(m?.categoria_id ?? AUTO)
  const [sugerencia, setSugerencia] = useState<{ nombre: string; metodo: OrigenCategoria; confianza: string } | null>(null)
  const [crearRegla, setCrearRegla] = useState(false)
  const [descripcion, setDescripcion] = useState(m?.descripcion ?? '')
  const [fecha, setFecha] = useState(m ? fechaISO(m.fecha) : hoyISO())
  const [confirmarRetro, setConfirmarRetro] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [enviando, setEnviando] = useState(false)

  const retroactivo = !m && fecha < hoyISO()
  const monedaEfectiva = moneda || cuenta?.moneda || 'ARS'
  const categoriaElegida = categorias.find((c) => c.id === categoriaId)
  // Ofrecer una regla cuando se corrige a mano una categoría automática.
  const ofrecerRegla =
    !!m &&
    tipo === 'GASTO' &&
    categoriaId !== AUTO &&
    categoriaId !== m.categoria_id &&
    m.categoria_origen !== 'MANUAL' &&
    claveRegla(descripcion).length >= 3

  // Vista previa de CU-05 mientras se escribe la descripción.
  useEffect(() => {
    if (tipo !== 'GASTO' || categoriaId !== AUTO || descripcion.trim().length < 3) {
      setSugerencia(null)
      return
    }
    let vigente = true
    const t = setTimeout(() => {
      categorizacion
        .sugerir(descripcion, monto.replace(',', '.'))
        .then((r) => vigente && setSugerencia({ nombre: r.categoria_nombre, metodo: r.metodo, confianza: r.confianza }))
        .catch(() => vigente && setSugerencia(null))
    }, 350)
    return () => {
      vigente = false
      clearTimeout(t)
    }
  }, [tipo, categoriaId, descripcion, monto])

  async function onSubmit(e: FormEvent) {
    e.preventDefault()
    setError(null)
    if (!montoValido(monto)) {
      setError(
        m
          ? 'Los datos ingresados no son válidos. Verifique el monto y los campos requeridos.'
          : MSG_MONTO_INVALIDO,
      )
      return
    }
    const montoNormalizado = monto.trim().replace(',', '.')
    setEnviando(true)
    try {
      if (!m) {
        const r = await finanzas.registrar({
          tipo,
          cuenta_id: cuentaId,
          monto: montoNormalizado,
          moneda: moneda || undefined,
          descripcion: descripcion.trim() || undefined,
          categoria_id: tipo === 'GASTO' && categoriaId !== AUTO ? categoriaId : undefined,
          fecha: fecha === hoyISO() ? undefined : fecha,
          confirmar_retroactivo: retroactivo && confirmarRetro,
        })
        onListo({ mensaje: r.mensaje, advertencia: r.advertencia })
      } else {
        const cambios: Record<string, string | null | undefined> = {}
        if (tipo !== m.tipo) cambios.tipo = tipo
        if (montoNormalizado !== m.monto) cambios.monto = montoNormalizado
        if (monedaEfectiva !== m.moneda) cambios.moneda = monedaEfectiva
        if (descripcion !== (m.descripcion ?? '')) cambios.descripcion = descripcion
        if (fecha !== fechaISO(m.fecha)) cambios.fecha = fecha
        if (cuentaId !== m.cuenta_id) cambios.cuenta_id = cuentaId
        if (tipo === 'GASTO') {
          if (categoriaId === AUTO) {
            if (m.categoria_origen === 'MANUAL') cambios.categoria_id = null // pedir CU-05 de nuevo
          } else if (categoriaId !== m.categoria_id) {
            cambios.categoria_id = categoriaId
          }
        }
        const r = await finanzas.modificar(m.id, cambios)
        let mensaje = r.mensaje
        if (crearRegla && ofrecerRegla && categoriaElegida) {
          const regla = await categorizacion.crearRegla({
            nombre: `${claveRegla(descripcion)} → ${categoriaElegida.nombre}`.slice(0, 100),
            condiciones: { palabras: [claveRegla(descripcion)], coincidir: 'alguna' },
            categoria_id: categoriaElegida.id,
            prioridad: 100,
            activa: true,
          })
          mensaje = `${mensaje} ${regla.mensaje}`
        }
        onListo({ mensaje })
      }
    } catch (err) {
      setError(mensajeDeError(err))
    } finally {
      setEnviando(false)
    }
  }

  return (
    <form onSubmit={onSubmit} className="pila" noValidate aria-label={m ? 'Editar movimiento' : 'Nuevo movimiento'}>
      <div className="segmentado" role="group" aria-label="Tipo de movimiento">
        <button type="button" aria-pressed={tipo === 'INGRESO'} onClick={() => setTipo('INGRESO')}>
          <ArrowUpRight size={16} className="positivo" /> Ingreso
        </button>
        <button type="button" aria-pressed={tipo === 'GASTO'} onClick={() => setTipo('GASTO')}>
          <ArrowDownLeft size={16} className="negativo" /> Gasto
        </button>
      </div>
      <div className="grilla-form">
        <Campo label={tipo === 'INGRESO' ? 'Cuenta destino' : 'Origen del gasto'} className="ancho">
          <select className="select" value={cuentaId} onChange={(e) => setCuentaId(e.target.value)}>
            {cuentas.map((c) => (
              <option key={c.id} value={c.id}>
                {c.alias} ({c.moneda})
              </option>
            ))}
          </select>
        </Campo>
        <Campo label="Monto">
          <input className="input num" inputMode="decimal" placeholder="0,00" value={monto} onChange={(e) => setMonto(e.target.value)} />
        </Campo>
        <Campo label="Moneda">
          <select className="select" value={monedaEfectiva} onChange={(e) => setMoneda(e.target.value as Moneda)}>
            {MONEDAS.map((x) => (
              <option key={x}>{x}</option>
            ))}
          </select>
        </Campo>
        {tipo === 'GASTO' && (
          <Campo label="Tipo de gasto" ayuda="(categoría)" className="ancho">
            <select className="select" value={categoriaId} onChange={(e) => setCategoriaId(e.target.value)}>
              <option value={AUTO}>{m ? 'Automática (volver a calcular)' : 'Automática (NLP)'}</option>
              {categorias.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.nombre}
                </option>
              ))}
            </select>
            {sugerencia && (
              <span className="ayuda fila" style={{ gap: '0.4rem', marginTop: '0.2rem' }} aria-live="polite">
                <Sparkles size={13} /> Sugerencia: <strong>{sugerencia.nombre}</strong>
                <ChipOrigen origen={sugerencia.metodo} confianza={sugerencia.confianza} />
              </span>
            )}
          </Campo>
        )}
        <Campo label="Fecha">
          <input className="input" type="date" value={fecha} max={hoyISO()} onChange={(e) => setFecha(e.target.value)} />
        </Campo>
        <Campo label="Descripción" ayuda={tipo === 'INGRESO' ? '(opcional)' : undefined}>
          <input className="input" value={descripcion} maxLength={200} onChange={(e) => setDescripcion(e.target.value)} />
        </Campo>
      </div>
      {retroactivo && (
        <label className="check">
          <input type="checkbox" checked={confirmarRetro} onChange={(e) => setConfirmarRetro(e.target.checked)} />
          Confirmo que quiero registrar un movimiento con fecha anterior a hoy
        </label>
      )}
      {ofrecerRegla && categoriaElegida && (
        <label className="check">
          <input type="checkbox" checked={crearRegla} onChange={(e) => setCrearRegla(e.target.checked)} />
          Crear una regla: los gastos que digan «{claveRegla(descripcion)}» van a {categoriaElegida.nombre}
        </label>
      )}
      {error && <Aviso tipo="error">{error}</Aviso>}
      <button type="submit" className="btn btn-primario btn-bloque" disabled={enviando}>
        {enviando
          ? 'Guardando…'
          : m
            ? 'Guardar cambios'
            : tipo === 'INGRESO'
              ? 'Registrar ingreso'
              : 'Registrar gasto'}
      </button>
    </form>
  )
}
