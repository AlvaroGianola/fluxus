import { useEffect, useState } from 'react'
import { getHealth, type Health } from '../api/client.ts'

type State = { kind: 'loading' } | { kind: 'ok'; health: Health } | { kind: 'down' }

function Pill({ label, ok }: { label: string; ok: boolean | null }) {
  const cls = ok === null ? '' : ok ? 'ok' : 'peligro'
  const text = ok === null ? '…' : ok ? 'ok' : 'error'
  return <span className={`badge ${cls}`} style={{ fontSize: '0.85rem', padding: '0.3rem 0.8rem' }}>{`${label} ${text}`}</span>
}

export default function HealthPage() {
  const [state, setState] = useState<State>({ kind: 'loading' })

  useEffect(() => {
    let active = true
    getHealth()
      .then((health) => {
        if (active) setState({ kind: 'ok', health })
      })
      .catch(() => {
        if (active) setState({ kind: 'down' })
      })
    return () => {
      active = false
    }
  }, [])

  const api = state.kind === 'loading' ? null : state.kind === 'ok'
  const db = state.kind === 'loading' ? null : state.kind === 'ok' && state.health.db === 'ok'

  return (
    <main className="acceso" style={{ gridTemplateColumns: 'minmax(0, 440px)', justifyContent: 'center' }}>
      <section className="acceso-card">
        <div className="marca">
          <span className="logo-f">F</span>
          <span>
            <span className="eyebrow">Fluxus</span>
            <strong>Estado del servicio</strong>
          </span>
        </div>
        <div className="fila" aria-live="polite">
          <Pill label="API" ok={api} />
          <Pill label="DB" ok={db} />
        </div>
        {state.kind === 'ok' && <p className="muted">{`Versión ${state.health.version}`}</p>}
      </section>
    </main>
  )
}
