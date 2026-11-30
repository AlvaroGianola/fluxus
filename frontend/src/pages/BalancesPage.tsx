import { Link } from 'react-router-dom'
import { finanzas } from '../api/client.ts'
import Aviso from '../components/Aviso.tsx'
import { useCarga } from '../hooks/useCarga.ts'
import { ETIQUETA_TIPO_CUENTA, formatearMonto } from '../utils/formato.ts'

// CU-10 A1
const MSG_ERROR =
  'No fue posible obtener la información de balance en este momento. Por favor intente nuevamente.'

export default function BalancesPage() {
  const { datos, error, cargando, recargar } = useCarga(() => finanzas.balances())

  return (
    <main className="pagina">
      <h1>Balances</h1>
      {cargando && <p>Cargando…</p>}
      {error && (
        <>
          <Aviso tipo="error">{MSG_ERROR}</Aviso>
          <button type="button" className="secundario" onClick={() => void recargar()}>
            Reintentar
          </button>
        </>
      )}
      {datos && (
        <>
          <section aria-label="Balance total consolidado">
            <h2>Total por moneda</h2>
            {datos.por_moneda.length === 0 ? (
              <p className="totales">
                <span className="total">{formatearMonto('0', 'ARS')}</span>
                <span className="nota">
                  Todavía no tenés cuentas. <Link to="/cuentas">Creá la primera</Link>.
                </span>
              </p>
            ) : (
              <p className="totales">
                {datos.por_moneda.map((s) => (
                  <span key={s.moneda} className="total">
                    {formatearMonto(s.saldo, s.moneda)}
                  </span>
                ))}
              </p>
            )}
            <p className="nota">Las monedas se muestran por separado, sin conversión.</p>
          </section>
          {datos.por_cuenta.length > 0 && (
            <section aria-label="Balance por cuenta">
              <h2>Por cuenta</h2>
              <table>
                <thead>
                  <tr>
                    <th>Cuenta</th>
                    <th>Tipo</th>
                    <th className="num">Saldo</th>
                  </tr>
                </thead>
                <tbody>
                  {datos.por_cuenta.map((c) => (
                    <tr key={c.cuenta_id}>
                      <td>
                        {c.alias} {c.es_principal && <span className="chip">principal</span>}
                      </td>
                      <td>{ETIQUETA_TIPO_CUENTA[c.tipo]}</td>
                      <td className="num">
                        {c.saldos.map((s) => (
                          <div key={s.moneda} className={Number(s.saldo) < 0 ? 'negativo' : ''}>
                            {formatearMonto(s.saldo, s.moneda)}
                          </div>
                        ))}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>
          )}
        </>
      )}
    </main>
  )
}
