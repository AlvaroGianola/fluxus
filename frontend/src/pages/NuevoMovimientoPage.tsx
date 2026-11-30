import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { finanzas, mensajeDeError, type Moneda } from '../api/client.ts'
import Aviso, { type TipoAviso } from '../components/Aviso.tsx'
import { useCarga } from '../hooks/useCarga.ts'
import { MONEDAS, MSG_MONTO_INVALIDO, formatearMonto, hoyISO, montoValido } from '../utils/formato.ts'

type Tipo = 'INGRESO' | 'GASTO'
type Msg = { tipo: TipoAviso; texto: string }

/** CU-01: el sistema ofrece "Registrar ingreso" y "Registrar gasto" (CU-02 / CU-03). */
export default function NuevoMovimientoPage() {
  const { datos } = useCarga(async () => {
    const [cuentas, categorias] = await Promise.all([finanzas.cuentas(), finanzas.categorias()])
    return { cuentas, categorias }
  })
  const [tipo, setTipo] = useState<Tipo | null>(null)
  const [cuentaId, setCuentaId] = useState('')
  const [monto, setMonto] = useState('')
  const [moneda, setMoneda] = useState<Moneda | ''>('')
  const [categoriaId, setCategoriaId] = useState('')
  const [descripcion, setDescripcion] = useState('')
  const [fecha, setFecha] = useState(hoyISO())
  const [confirmarRetro, setConfirmarRetro] = useState(false)
  const [mensajes, setMensajes] = useState<Msg[]>([])
  const [enviando, setEnviando] = useState(false)

  const cuentas = datos?.cuentas ?? []
  const cuenta = cuentas.find((c) => c.id === cuentaId) ?? cuentas[0]
  const retroactivo = fecha < hoyISO()

  async function onSubmit(e: FormEvent) {
    e.preventDefault()
    if (!tipo || !cuenta) return
    if (!montoValido(monto)) {
      setMensajes([{ tipo: 'error', texto: MSG_MONTO_INVALIDO }])
      return
    }
    setEnviando(true)
    setMensajes([])
    try {
      const r = await finanzas.registrar({
        tipo,
        cuenta_id: cuenta.id,
        monto: monto.trim().replace(',', '.'),
        moneda: moneda || undefined,
        descripcion: descripcion.trim() || undefined,
        categoria_id: tipo === 'GASTO' && categoriaId ? categoriaId : undefined,
        fecha: fecha === hoyISO() ? undefined : fecha,
        confirmar_retroactivo: retroactivo && confirmarRetro,
      })
      const nuevos: Msg[] = [
        {
          tipo: 'ok',
          texto: `${r.mensaje} Saldo de ${cuenta.alias}: ${formatearMonto(r.saldo_resultante, r.movimiento.moneda)}.`,
        },
      ]
      if (r.advertencia) nuevos.push({ tipo: 'error', texto: r.advertencia })
      setMensajes(nuevos)
      setMonto('')
      setDescripcion('')
      setCategoriaId('')
      setConfirmarRetro(false)
    } catch (err) {
      setMensajes([{ tipo: 'error', texto: mensajeDeError(err) }])
    } finally {
      setEnviando(false)
    }
  }

  if (datos && cuentas.length === 0) {
    return (
      <main className="pagina">
        <h1>Registrar movimiento</h1>
        <p>
          Para registrar movimientos primero necesitás una cuenta.{' '}
          <Link to="/cuentas">Crear una cuenta</Link>
        </p>
      </main>
    )
  }

  return (
    <main className="pagina">
      <h1>Registrar movimiento</h1>
      <div className="selector" role="group" aria-label="Tipo de movimiento">
        <button
          type="button"
          className={tipo === 'INGRESO' ? '' : 'secundario'}
          onClick={() => setTipo('INGRESO')}
        >
          Registrar ingreso
        </button>
        <button
          type="button"
          className={tipo === 'GASTO' ? '' : 'secundario'}
          onClick={() => setTipo('GASTO')}
        >
          Registrar gasto
        </button>
      </div>

      {mensajes.map((m) => (
        <Aviso key={m.texto} tipo={m.tipo}>
          {m.texto}
        </Aviso>
      ))}

      {tipo && cuenta && (
        <form onSubmit={onSubmit} className="grilla" noValidate>
          <label>
            {tipo === 'INGRESO' ? 'Cuenta destino' : 'Origen del gasto'}
            <select value={cuenta.id} onChange={(e) => setCuentaId(e.target.value)}>
              {cuentas.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.alias} ({c.moneda})
                </option>
              ))}
            </select>
          </label>
          <label>
            Monto
            <input
              inputMode="decimal"
              value={monto}
              onChange={(e) => setMonto(e.target.value)}
              placeholder="0,00"
            />
          </label>
          <label>
            Moneda
            <select value={moneda || cuenta.moneda} onChange={(e) => setMoneda(e.target.value as Moneda)}>
              {MONEDAS.map((m) => (
                <option key={m}>{m}</option>
              ))}
            </select>
          </label>
          {tipo === 'GASTO' && (
            <label>
              Tipo de gasto
              <select value={categoriaId} onChange={(e) => setCategoriaId(e.target.value)}>
                <option value="">Automático (Otros por ahora)</option>
                {datos?.categorias.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.nombre}
                  </option>
                ))}
              </select>
            </label>
          )}
          <label>
            Fecha
            <input type="date" value={fecha} max={hoyISO()} onChange={(e) => setFecha(e.target.value)} />
          </label>
          <label className="ancho">
            Descripción {tipo === 'INGRESO' && '(opcional)'}
            <input value={descripcion} onChange={(e) => setDescripcion(e.target.value)} maxLength={200} />
          </label>
          {retroactivo && (
            <label className="check ancho">
              <input
                type="checkbox"
                checked={confirmarRetro}
                onChange={(e) => setConfirmarRetro(e.target.checked)}
              />
              Confirmo que quiero registrar un movimiento con fecha anterior a hoy
            </label>
          )}
          <button type="submit" disabled={enviando}>
            {enviando ? 'Registrando…' : tipo === 'INGRESO' ? 'Registrar ingreso' : 'Registrar gasto'}
          </button>
        </form>
      )}
    </main>
  )
}
