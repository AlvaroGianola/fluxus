import type { ReactNode } from 'react'
import { ShieldCheck } from 'lucide-react'

/** Pantallas de acceso (prototipo "Login"): tarjeta a la izquierda y vista previa a la derecha. */
export default function AuthLayout({
  titulo,
  bajada,
  children,
  pie,
}: {
  titulo: string
  bajada?: string
  children: ReactNode
  pie?: ReactNode
}) {
  return (
    <div className="acceso">
      <main className="acceso-card">
        <div className="fila entre">
          <div className="marca">
            <span className="logo-f">F</span>
            <span>
              <span className="eyebrow">Fintech</span>
              <strong>Fluxus</strong>
            </span>
          </div>
          <span className="badge info">
            <ShieldCheck size={13} /> Acceso seguro
          </span>
        </div>
        <div>
          <h1>{titulo}</h1>
          {bajada && <p className="bajada">{bajada}</p>}
        </div>
        {children}
        {pie}
        <div className="confianza" aria-label="Seguridad">
          <div>
            <strong>2FA</strong>
            <span>Código por correo</span>
          </div>
          <div>
            <strong>Argon2</strong>
            <span>Contraseñas</span>
          </div>
          <div>
            <strong>TLS</strong>
            <span>Cifrado</span>
          </div>
        </div>
      </main>
      <VistaPrevia />
    </div>
  )
}

/** Ilustración decorativa del dashboard (no muestra datos del usuario). */
function VistaPrevia() {
  return (
    <aside className="vista-previa card" aria-hidden="true">
      <div className="fila entre" style={{ marginBottom: '1rem' }}>
        <div>
          <span className="eyebrow-suave">Dashboard Fluxus</span>
          <h2 style={{ fontSize: '1.15rem' }}>Tu flujo financiero</h2>
        </div>
        <span className="badge oscuro">Vista previa</span>
      </div>
      <div className="saldo-hero">
        <div>
          <span style={{ fontSize: '0.8rem', color: '#c7c9ee' }}>Saldo disponible</span>
          <div style={{ fontSize: '1.9rem', fontWeight: 700 }}>$ 248.530</div>
        </div>
        <div className="barras">
          <span style={{ height: '45%' }} />
          <span style={{ height: '85%' }} />
          <span style={{ height: '35%' }} />
          <span style={{ height: '70%' }} />
          <span style={{ height: '28%' }} />
        </div>
      </div>
      <div className="mini-kpis" style={{ marginTop: '0.75rem' }}>
        <div>
          <span>Ingresos</span>
          <strong className="positivo">+12%</strong>
        </div>
        <div>
          <span>Gastos</span>
          <strong>$ 82.940</strong>
        </div>
        <div>
          <span>Proyección</span>
          <strong>Fin de mes</strong>
        </div>
      </div>
    </aside>
  )
}
