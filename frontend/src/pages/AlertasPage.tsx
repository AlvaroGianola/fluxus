import { useEffect, useState } from 'react'
import { Bell, CheckCheck, Gauge, Wand2 } from 'lucide-react'
import {
  EVENTO_DATOS,
  mensajeDeError,
  prospectiva,
  type Alerta,
  type EstadoAlerta,
  type Severidad,
} from '../api/client.ts'
import { IconoSeveridad } from '../components/alertas.tsx'
import { RIESGO, SEVERIDAD, TIPO_ALERTA } from '../utils/alertas.ts'
import Aviso from '../components/Aviso.tsx'
import { Card, Esqueleto, Vacio } from '../components/ui.tsx'
import { useCarga } from '../hooks/useCarga.ts'
import { useMoneda } from '../layout/MonedaContext.tsx'
import { formatearFecha, formatearMonto } from '../utils/formato.ts'

type Pestania = 'VIGENTES' | 'ACTIVA' | 'RESUELTA'
const PESTANIAS: [Pestania, string][] = [
  ['VIGENTES', 'Vigentes'],
  ['ACTIVA', 'Sin leer'],
  ['RESUELTA', 'Resueltas'],
]
const FILTRO_SEVERIDAD: Severidad[] = ['CRITICA', 'ALTA', 'MEDIA', 'BAJA']

/** Centro de alertas (prototipo "Alertas Financieras") — CU-06. */
export default function AlertasPage() {
  const [pestania, setPestania] = useState<Pestania>('VIGENTES')
  const [severidad, setSeveridad] = useState<Severidad | null>(null)
  const [error, setError] = useState<string | null>(null)
  const resumen = useCarga(() => prospectiva.alertas())
  const lista = useCarga(
    () =>
      prospectiva.alertas({
        estado: pestania as 'VIGENTES' | EstadoAlerta,
        severidad: severidad ?? undefined,
      }),
    [pestania, severidad],
  )

  const { recargar: recargarResumen } = resumen
  const { recargar: recargarLista } = lista
  useEffect(() => {
    const recargar = () => {
      void recargarResumen()
      void recargarLista()
    }
    window.addEventListener(EVENTO_DATOS, recargar)
    return () => window.removeEventListener(EVENTO_DATOS, recargar)
  }, [recargarResumen, recargarLista])

  async function leer(a: Alerta) {
    try {
      await prospectiva.leerAlerta(a.id)
      void recargarResumen()
      void recargarLista()
      window.dispatchEvent(new Event(EVENTO_DATOS)) // la campana también se actualiza
    } catch (e) {
      setError(mensajeDeError(e))
    }
  }

  async function leerTodas() {
    try {
      await prospectiva.leerTodasAlertas()
      void recargarResumen()
      void recargarLista()
      window.dispatchEvent(new Event(EVENTO_DATOS))
    } catch (e) {
      setError(mensajeDeError(e))
    }
  }

  const r = resumen.datos
  const criticas = r?.items.filter((a) => a.severidad === 'CRITICA' || a.severidad === 'ALTA').length ?? 0
  const altasSinLeer =
    r?.items.filter((a) => a.estado === 'ACTIVA' && (a.severidad === 'CRITICA' || a.severidad === 'ALTA')).length ?? 0

  return (
    <>
      <div className="encabezado">
        <div>
          <h2 className="fila" style={{ gap: '0.5rem' }}>
            <Bell size={22} /> Tus alertas
          </h2>
          <p>Monitoreo de tu salud financiera: quiebres de caja, tendencias y gastos inusuales.</p>
        </div>
        {criticas > 0 && <span className="badge peligro">{criticas === 1 ? '1 crítica' : `${criticas} críticas`}</span>}
      </div>

      {error && <Aviso tipo="error">{error}</Aviso>}

      <Card etiqueta="Resumen de alertas">
        {resumen.error && <p className="muted">{resumen.error}</p>}
        {!r && !resumen.error && <Esqueleto alto={48} />}
        {r && (
          <div className="fila entre" style={{ flexWrap: 'wrap' }}>
            <div className="fila">
              <span className="icon-box suave">
                <Bell size={18} />
              </span>
              <div>
                <strong>
                  {r.no_leidas === 0
                    ? 'No tenés alertas sin leer'
                    : r.no_leidas === 1
                      ? 'Tenés 1 alerta sin leer'
                      : `Tenés ${r.no_leidas} alertas sin leer`}
                </strong>
                <p className="muted">
                  {altasSinLeer} de severidad alta · riesgo financiero{' '}
                  <span className={`badge ${RIESGO[r.nivel_riesgo].tono}`}>{r.nivel_riesgo}</span>
                </p>
              </div>
            </div>
            {r.no_leidas > 0 && (
              <button type="button" className="btn btn-secundario btn-chico" onClick={() => void leerTodas()}>
                <CheckCheck size={15} /> Marcar todas como leídas
              </button>
            )}
          </div>
        )}
      </Card>

      <div className="tabs" role="tablist" aria-label="Estado de las alertas">
        {PESTANIAS.map(([id, nombre]) => (
          <button key={id} type="button" role="tab" aria-selected={pestania === id} onClick={() => setPestania(id)}>
            {nombre}
            {id === 'VIGENTES' && r ? ` (${r.vigentes})` : ''}
            {id === 'ACTIVA' && r ? ` (${r.no_leidas})` : ''}
          </button>
        ))}
      </div>

      <div className="fila" style={{ flexWrap: 'wrap', gap: '0.5rem' }} role="group" aria-label="Filtrar por severidad">
        <span className="muted">Severidad:</span>
        {FILTRO_SEVERIDAD.map((s) => (
          <button
            key={s}
            type="button"
            className={`chip chip-filtro ${severidad === s ? 'activo' : ''}`}
            aria-pressed={severidad === s}
            onClick={() => setSeveridad(severidad === s ? null : s)}
          >
            {SEVERIDAD[s].etiqueta}
          </button>
        ))}
      </div>

      {lista.error && <Aviso tipo="error">{lista.error}</Aviso>}
      {!lista.datos && !lista.error && <Esqueleto alto={160} />}
      {lista.datos && lista.datos.items.length === 0 && (
        <Card etiqueta="Sin alertas">
          <Vacio icono={<Bell size={20} />}>
            <p>
              {pestania === 'RESUELTA'
                ? 'Todavía no hay alertas resueltas.'
                : 'No hay alertas para mostrar. Te avisamos apenas detectemos un riesgo en tu saldo.'}
            </p>
          </Vacio>
        </Card>
      )}
      <div className="pila">
        {lista.datos?.items.map((a) => (
          <TarjetaAlerta key={a.id} a={a} onLeer={() => void leer(a)} />
        ))}
      </div>

      <PrecisionProyeccion />
    </>
  )
}

function TarjetaAlerta({ a, onLeer }: { a: Alerta; onLeer: () => void }) {
  const sev = SEVERIDAD[a.severidad]
  return (
    <article className={`card alerta-card sev-${a.severidad.toLowerCase()} ${a.estado === 'ACTIVA' ? 'no-leida' : ''}`}>
      <span className={`icono-sev ${sev.tono}`}>
        <IconoSeveridad severidad={a.severidad} />
      </span>
      <div className="pila" style={{ gap: '0.4rem', minWidth: 0 }}>
        <div className="fila" style={{ flexWrap: 'wrap', gap: '0.5rem' }}>
          <h3>{a.titulo}</h3>
          <span className={`badge ${sev.tono}`}>{sev.etiqueta}</span>
          {a.estado === 'ACTIVA' && <span className="badge info">Nueva</span>}
          {a.estado === 'RESUELTA' && <span className="badge ok">Resuelta</span>}
        </div>
        <p>{a.mensaje}</p>
        <p className="muted">
          {TIPO_ALERTA[a.tipo]} · {formatearFecha(a.fecha_creacion)}
          {a.estado === 'RESUELTA' && a.fecha_resolucion ? ` · resuelta el ${formatearFecha(a.fecha_resolucion)}` : ''}
        </p>
        {a.estado !== 'RESUELTA' && (
          <div className="fila" style={{ gap: '0.5rem', flexWrap: 'wrap' }}>
            <button
              type="button"
              className="btn btn-secundario btn-chico"
              disabled
              title="Disponible en la próxima versión (CU-07)"
            >
              <Wand2 size={14} /> Ver simulador <span className="badge">Pronto</span>
            </button>
            {a.estado === 'ACTIVA' && (
              <button type="button" className="btn btn-fantasma btn-chico" onClick={onLeer}>
                Marcar leída
              </button>
            )}
          </div>
        )}
      </div>
    </article>
  )
}

/** H0011 con los datos del usuario: cuánto se equivocó la proyección en los meses cerrados. */
function PrecisionProyeccion() {
  const { moneda } = useMoneda()
  const { datos: v, error } = useCarga(() => prospectiva.precision(moneda), [moneda])
  return (
    <Card eyebrow="Transparencia" titulo="Precisión de la proyección" etiqueta="Precisión de la proyección">
      {error && <p className="muted">{error}</p>}
      {!v && !error && <Esqueleto alto={80} />}
      {v && v.meses_evaluados === 0 && (
        <Vacio icono={<Gauge size={20} />}>
          <p>{v.mensaje}</p>
        </Vacio>
      )}
      {v && v.meses_evaluados > 0 && (
        <div className="pila" style={{ gap: '0.85rem' }}>
          <p className="muted">
            Para cada mes cerrado, comparamos el saldo que proyectábamos al empezar el mes con el saldo real al cierre.
          </p>
          <div className="mini-kpis">
            <div>
              <span>Error medio (MAE)</span>
              <strong>{v.mae ? formatearMonto(v.mae, moneda) : '—'}</strong>
            </div>
            <div>
              <span>MAPE</span>
              <strong>{v.mape ? `${v.mape.replace('.', ',')} %` : '—'}</strong>
            </div>
            <div>
              <span>Meses evaluados</span>
              <strong>{v.meses_evaluados}</strong>
            </div>
          </div>
          <div className="tabla-marco">
            <table>
              <thead>
                <tr>
                  <th>Mes</th>
                  <th className="derecha">Proyectado</th>
                  <th className="derecha">Real</th>
                  <th className="derecha">Diferencia</th>
                </tr>
              </thead>
              <tbody>
                {v.detalle.map((e) => (
                  <tr key={e.mes}>
                    <td>{e.mes}</td>
                    <td className="derecha num">{formatearMonto(e.proyectado, moneda)}</td>
                    <td className="derecha num">{formatearMonto(e.real, moneda)}</td>
                    <td className={`derecha num ${Number(e.error) < 0 ? 'negativo' : ''}`}>
                      {formatearMonto(e.error, moneda)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="muted nota-legal">
            El MAPE no considera los meses con saldo cercano a cero (menos de {formatearMonto(v.umbral_mape, moneda)}),
            donde el error porcentual pierde sentido; por eso la métrica principal es el MAE.
          </p>
        </div>
      )}
    </Card>
  )
}
