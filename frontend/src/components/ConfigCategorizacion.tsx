import { useState, type FormEvent } from 'react'
import { Brain, Plus, RefreshCw, Sparkles, Trash2, Wand2 } from 'lucide-react'
import { categorizacion, finanzas, mensajeDeError, type Regla } from '../api/client.ts'
import { useCarga } from '../hooks/useCarga.ts'
import Aviso, { type TipoAviso } from './Aviso.tsx'
import { useConfirmar } from '../hooks/useConfirmar.ts'
import { Campo, Card, Drawer, Esqueleto, Kpi, Vacio } from './ui.tsx'

type Msg = { tipo: TipoAviso; texto: string } | null
const pct = (v: number | null | undefined) => (v === null || v === undefined ? '—' : `${(v * 100).toFixed(1).replace('.', ',')}%`)

/** CU-05: métricas del modelo y del uso real (H0008), reglas (Tabla 6) y recategorización. */
export default function ConfigCategorizacion() {
  const metricas = useCarga(() => categorizacion.metricas())
  const reglas = useCarga(() => categorizacion.reglas())
  const [msg, setMsg] = useState<Msg>(null)
  const [nueva, setNueva] = useState(false)
  const [trabajando, setTrabajando] = useState(false)

  async function accion(fn: () => Promise<{ mensaje: string }>) {
    setMsg(null)
    setTrabajando(true)
    try {
      setMsg({ tipo: 'ok', texto: (await fn()).mensaje })
      await Promise.all([reglas.recargar(), metricas.recargar()])
    } catch (err) {
      setMsg({ tipo: 'error', texto: mensajeDeError(err) })
    } finally {
      setTrabajando(false)
    }
  }

  const m = metricas.datos
  return (
    <div className="pila">
      {msg && <Aviso tipo={msg.tipo}>{msg.texto}</Aviso>}
      {m?.modelo.estado === 'sin_modelo' && (
        <Aviso tipo="alerta">
          El modelo de categorización no está disponible: los gastos nuevos quedan en «Otros» hasta reconstruir la
          imagen del backend.
        </Aviso>
      )}
      <div className="kpis">
        <Kpi
          label="Precisión del modelo"
          valor={pct(m?.modelo.precision_no_vistos)}
          icono={<Brain size={18} />}
          color="indigo"
          badge="Comercios no vistos (≥ 85%)"
          badgeTono={m && (m.modelo.precision_no_vistos ?? 0) >= 0.85 ? 'ok' : 'alerta'}
          cargando={!m && !metricas.error}
        />
        <Kpi
          label="Precisión observada"
          valor={pct(m?.uso.precision_observada)}
          icono={<Sparkles size={18} />}
          color="verde"
          badge={m ? `${m.uso.sugerencias_corregidas} corregidas de ${m.uso.sugerencias_evaluadas}` : 'Uso real'}
          cargando={!m && !metricas.error}
        />
        <Kpi
          label="Gastos categorizados solos"
          valor={m ? `${m.uso.automaticos} de ${m.uso.gastos}` : '—'}
          icono={<Wand2 size={18} />}
          color="ambar"
          badge={m ? `${m.uso.por_origen.OTROS} sin identificar` : 'Automáticos'}
          cargando={!m && !metricas.error}
        />
      </div>

      <Card
        eyebrow="Modelo NLP"
        titulo="Cómo se categorizan tus gastos"
        etiqueta="Modelo de categorización"
        acciones={
          <button type="button" className="btn btn-secundario btn-chico" disabled={trabajando} onClick={() => void accion(categorizacion.recategorizar)}>
            <RefreshCw size={15} /> Recategorizar
          </button>
        }
      >
        <ol className="muted" style={{ margin: 0, paddingLeft: '1.2rem', display: 'grid', gap: '0.25rem' }}>
          <li>Tus <strong>reglas</strong> (en orden de prioridad).</li>
          <li>
            Lo <strong>aprendido</strong>: si ya corregiste a mano un gasto con la misma descripción, se usa esa categoría.
          </li>
          <li>
            El <strong>modelo</strong> de texto, si su confianza es de al menos {m ? Math.round(m.modelo.umbral * 100) : 55}%.
          </li>
          <li>Si nada alcanza, el gasto queda en «Otros» (podés corregirlo editándolo).</li>
        </ol>
        <p className="muted" style={{ marginTop: '0.75rem' }}>
          «Recategorizar» vuelve a evaluar los gastos que no tienen categoría elegida a mano; las tuyas no se tocan.
          {m?.modelo.version && <> Modelo: {m.modelo.version}.</>}
        </p>
      </Card>

      <Card
        eyebrow="Reglas"
        titulo="Tus reglas de categorización"
        etiqueta="Reglas"
        acciones={
          <button type="button" className="btn btn-primario btn-chico" onClick={() => setNueva(true)}>
            <Plus size={15} /> Nueva regla
          </button>
        }
      >
        {!reglas.datos && !reglas.error && <Esqueleto alto={80} />}
        {reglas.error && <Aviso tipo="error">{reglas.error}</Aviso>}
        {reglas.datos?.length === 0 && (
          <Vacio icono={<Wand2 size={20} />}>
            <p>
              Todavía no tenés reglas. Ejemplo: «si la descripción contiene <em>gimnasio</em>, va a Salud». También podés
              crearlas al corregir la categoría de un gasto.
            </p>
          </Vacio>
        )}
        {reglas.datos && reglas.datos.length > 0 && (
          <div className="tabla-marco">
            <table>
              <thead>
                <tr>
                  <th>Regla</th>
                  <th>Contiene</th>
                  <th className="ocultar-movil">Monto</th>
                  <th>Categoría</th>
                  <th className="ocultar-movil">Prioridad</th>
                  <th>Activa</th>
                  <th>
                    <span className="sr-only">Acciones</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {reglas.datos.map((r) => (
                  <FilaRegla key={r.id} r={r} onAccion={accion} />
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {nueva && (
        <Drawer titulo="Nueva regla" descripcion="Tiene prioridad sobre el modelo automático." onCerrar={() => setNueva(false)}>
          <NuevaRegla
            onLista={async (texto) => {
              setNueva(false)
              setMsg({ tipo: 'ok', texto })
              await reglas.recargar()
            }}
          />
        </Drawer>
      )}
    </div>
  )
}

function FilaRegla({ r, onAccion }: { r: Regla; onAccion: (fn: () => Promise<{ mensaje: string }>) => Promise<void> }) {
  const confirmar = useConfirmar()
  const c = r.condiciones
  const monto = [c.monto_min && `≥ ${c.monto_min}`, c.monto_max && `≤ ${c.monto_max}`].filter(Boolean).join(' y ')
  return (
    <tr>
      <td className="desc">{r.nombre}</td>
      <td>
        {c.palabras.map((p) => (
          <span key={p} className="chip" style={{ marginRight: '0.25rem' }}>
            {p}
          </span>
        ))}
        {c.coincidir === 'todas' && c.palabras.length > 1 && <span className="muted"> (todas)</span>}
      </td>
      <td className="ocultar-movil muted">{monto || '—'}</td>
      <td>{r.categoria_nombre}</td>
      <td className="ocultar-movil muted">{r.prioridad}</td>
      <td>
        <input
          type="checkbox"
          aria-label={`Activar regla ${r.nombre}`}
          checked={r.activa}
          onChange={() => void onAccion(() => categorizacion.actualizarRegla(r.id, { activa: !r.activa }))}
        />
      </td>
      <td className="derecha">
        <button
          type="button"
          className="btn btn-fantasma btn-icono"
          aria-label={`Eliminar regla ${r.nombre}`}
          onClick={() => {
            void confirmar({ titulo: 'Eliminar regla', mensaje: `¿Eliminar la regla "${r.nombre}"?` }).then(
              async (ok) => {
                if (ok) await onAccion(() => categorizacion.eliminarRegla(r.id))
              },
            )
          }}
        >
          <Trash2 size={15} />
        </button>
      </td>
    </tr>
  )
}

function NuevaRegla({ onLista }: { onLista: (mensaje: string) => void }) {
  const categorias = useCarga(() => finanzas.categorias())
  const [nombre, setNombre] = useState('')
  const [palabras, setPalabras] = useState('')
  const [coincidir, setCoincidir] = useState<'alguna' | 'todas'>('alguna')
  const [categoriaId, setCategoriaId] = useState('')
  const [montoMin, setMontoMin] = useState('')
  const [montoMax, setMontoMax] = useState('')
  const [prioridad, setPrioridad] = useState('100')
  const [error, setError] = useState<string | null>(null)

  async function crear(e: FormEvent) {
    e.preventDefault()
    setError(null)
    try {
      const r = await categorizacion.crearRegla({
        nombre,
        condiciones: {
          palabras: palabras.split(',').map((p) => p.trim()).filter(Boolean),
          coincidir,
          monto_min: montoMin.trim() || null,
          monto_max: montoMax.trim() || null,
        },
        categoria_id: categoriaId || categorias.datos?.[0]?.id || '',
        prioridad: Number(prioridad) || 0,
        activa: true,
      })
      onLista(r.mensaje)
    } catch (err) {
      setError(mensajeDeError(err))
    }
  }

  return (
    <form onSubmit={crear} className="pila">
      <Campo label="Nombre">
        <input className="input" value={nombre} onChange={(e) => setNombre(e.target.value)} maxLength={100} placeholder="Ej.: Apps de viaje" />
      </Campo>
      <Campo label="Si la descripción contiene" ayuda="(palabras separadas por coma)">
        <input className="input" value={palabras} onChange={(e) => setPalabras(e.target.value)} placeholder="uber, cabify, didi" />
      </Campo>
      <div className="grilla-form">
        <Campo label="Coincidir">
          <select className="select" value={coincidir} onChange={(e) => setCoincidir(e.target.value as 'alguna' | 'todas')}>
            <option value="alguna">Alguna palabra</option>
            <option value="todas">Todas las palabras</option>
          </select>
        </Campo>
        <Campo label="Categoría">
          <select className="select" value={categoriaId} onChange={(e) => setCategoriaId(e.target.value)}>
            {categorias.datos?.map((c) => (
              <option key={c.id} value={c.id}>
                {c.nombre}
              </option>
            ))}
          </select>
        </Campo>
        <Campo label="Monto mínimo" ayuda="(opcional)">
          <input className="input num" inputMode="decimal" value={montoMin} onChange={(e) => setMontoMin(e.target.value)} />
        </Campo>
        <Campo label="Monto máximo" ayuda="(opcional)">
          <input className="input num" inputMode="decimal" value={montoMax} onChange={(e) => setMontoMax(e.target.value)} />
        </Campo>
        <Campo label="Prioridad" ayuda="(mayor = se evalúa antes)">
          <input className="input num" inputMode="numeric" value={prioridad} onChange={(e) => setPrioridad(e.target.value.replace(/\D/g, ''))} />
        </Campo>
      </div>
      {error && <Aviso tipo="error">{error}</Aviso>}
      <button type="submit" className="btn btn-primario btn-bloque">
        Crear regla
      </button>
    </form>
  )
}
