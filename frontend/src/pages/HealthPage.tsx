import { useEffect, useState } from 'react'
import { getHealth, type Health } from '../api/client.ts'

type State = { kind: 'loading' } | { kind: 'ok'; health: Health } | { kind: 'down' }

function Pill({ label, ok }: { label: string; ok: boolean | null }) {
  const cls = ok === null ? 'loading' : ok ? 'ok' : 'error'
  const text = ok === null ? '…' : ok ? 'ok' : 'error'
  return <span className={`pill ${cls}`}>{`${label} ${text}`}</span>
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
    <main>
      <h1>Fluxus</h1>
      <p>Finanzas personales. Esqueleto de la Fase 0.</p>
      <div className="status" aria-live="polite">
        <Pill label="API" ok={api} />
        <Pill label="DB" ok={db} />
      </div>
      {state.kind === 'ok' && <p>{`Versión ${state.health.version}`}</p>}
    </main>
  )
}
