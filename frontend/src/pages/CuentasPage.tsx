import { useState, type FormEvent } from 'react'
import { finanzas, mensajeDeError, type Moneda, type TipoCuenta } from '../api/client.ts'
import Aviso, { type TipoAviso } from '../components/Aviso.tsx'
import { useCarga } from '../hooks/useCarga.ts'
import { ETIQUETA_TIPO_CUENTA, MONEDAS, formatearMonto } from '../utils/formato.ts'

type Msg = { tipo: TipoAviso; texto: string } | null

export default function CuentasPage() {
  const { datos: cuentas, error, recargar } = useCarga(() => finanzas.cuentas())
  const [msg, setMsg] = useState<Msg>(null)
  const [alias, setAlias] = useState('')
  const [tipo, setTipo] = useState<TipoCuenta>('CAJA_AHORRO')
  const [moneda, setMoneda] = useState<Moneda>('ARS')
  const [saldoInicial, setSaldoInicial] = useState('')

  async function crear(e: FormEvent) {
    e.preventDefault()
    setMsg(null)
    try {
      const r = await finanzas.crearCuenta({
        alias,
        tipo,
        moneda,
        saldo_inicial: saldoInicial.trim() || undefined,
      })
      setMsg({ tipo: 'ok', texto: r.mensaje })
      setAlias('')
      setSaldoInicial('')
      await recargar()
    } catch (err) {
      setMsg({ tipo: 'error', texto: mensajeDeError(err) })
    }
  }

  async function accion(fn: () => Promise<{ mensaje: string }>) {
    setMsg(null)
    try {
      setMsg({ tipo: 'ok', texto: (await fn()).mensaje })
      await recargar()
    } catch (err) {
      setMsg({ tipo: 'error', texto: mensajeDeError(err) })
    }
  }

  return (
    <main className="pagina">
      <h1>Cuentas</h1>
      {msg && <Aviso tipo={msg.tipo}>{msg.texto}</Aviso>}
      {error && <Aviso tipo="error">{error}</Aviso>}

      {cuentas && cuentas.length === 0 && <p>Todavía no tenés cuentas registradas.</p>}
      {cuentas && cuentas.length > 0 && (
        <table>
          <thead>
            <tr>
              <th>Cuenta</th>
              <th>Tipo</th>
              <th className="num">Saldo</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {cuentas.map((c) => (
              <tr key={c.id}>
                <td>
                  {c.alias} {c.es_principal && <span className="chip">principal</span>}
                </td>
                <td>{ETIQUETA_TIPO_CUENTA[c.tipo]}</td>
                <td className="num">
                  {c.saldos.map((s) => (
                    <div key={s.moneda}>{formatearMonto(s.saldo, s.moneda)}</div>
                  ))}
                </td>
                <td className="acciones">
                  {!c.es_principal && (
                    <button
                      type="button"
                      className="link"
                      onClick={() => void accion(() => finanzas.actualizarCuenta(c.id, { es_principal: true }))}
                    >
                      Hacer principal
                    </button>
                  )}
                  <button
                    type="button"
                    className="link peligro"
                    onClick={() => {
                      if (window.confirm(`¿Eliminar o archivar la cuenta "${c.alias}"?`)) {
                        void accion(() => finanzas.eliminarCuenta(c.id))
                      }
                    }}
                  >
                    Eliminar
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      <h2>Nueva cuenta</h2>
      <form onSubmit={crear} className="grilla">
        <label>
          Alias
          <input value={alias} onChange={(e) => setAlias(e.target.value)} maxLength={100} required />
        </label>
        <label>
          Tipo
          <select value={tipo} onChange={(e) => setTipo(e.target.value as TipoCuenta)}>
            {Object.entries(ETIQUETA_TIPO_CUENTA).map(([v, t]) => (
              <option key={v} value={v}>
                {t}
              </option>
            ))}
          </select>
        </label>
        <label>
          Moneda
          <select value={moneda} onChange={(e) => setMoneda(e.target.value as Moneda)}>
            {MONEDAS.map((m) => (
              <option key={m}>{m}</option>
            ))}
          </select>
        </label>
        <label>
          Saldo inicial (opcional)
          <input
            inputMode="decimal"
            value={saldoInicial}
            onChange={(e) => setSaldoInicial(e.target.value)}
            placeholder="0,00"
          />
        </label>
        <button type="submit">Crear cuenta</button>
      </form>
    </main>
  )
}
