import { Link, useLocation } from 'react-router-dom'
import { finanzas } from '../api/client.ts'
import { useAuth } from '../auth/useAuth.ts'
import Aviso from '../components/Aviso.tsx'
import { useCarga } from '../hooks/useCarga.ts'
import { formatearMonto } from '../utils/formato.ts'

export default function InicioPage() {
  const { usuario, cerrarSesion } = useAuth()
  const bienvenida = (useLocation().state as { bienvenida?: string } | null)?.bienvenida
  const { datos } = useCarga(() => finanzas.balances())

  return (
    <main className="pagina">
      <h1>Hola, {usuario?.nombre}</h1>
      {bienvenida && <Aviso tipo="ok">{bienvenida}</Aviso>}

      <section aria-label="Resumen">
        <h2>Tu saldo</h2>
        <p className="totales">
          {datos && datos.por_moneda.length === 0 && (
            <span className="total">{formatearMonto('0', 'ARS')}</span>
          )}
          {datos?.por_moneda.map((s) => (
            <span key={s.moneda} className="total">
              {formatearMonto(s.saldo, s.moneda)}
            </span>
          ))}
        </p>
        <p className="accesos">
          <Link to="/movimientos/nuevo">Registrar un movimiento</Link>
          <Link to="/historico">Ver el histórico</Link>
          <Link to="/cuentas">Administrar cuentas</Link>
        </p>
        <p className="nota">El dashboard completo (proyección y alertas) llega en las próximas fases.</p>
      </section>

      <p className="nota">
        Sesión iniciada como <strong>{usuario?.email}</strong>.{' '}
        <button type="button" className="link" onClick={() => void cerrarSesion()}>
          Cerrar sesión
        </button>
      </p>
    </main>
  )
}
