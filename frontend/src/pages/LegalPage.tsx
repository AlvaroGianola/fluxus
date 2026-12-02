import { Link } from 'react-router-dom'
import { PRIVACIDAD, TERMINOS, TERMINOS_VERSION, type Seccion } from '../legal/textos.ts'

const DOCUMENTOS: Record<'terminos' | 'privacidad', { titulo: string; secciones: Seccion[] }> = {
  terminos: { titulo: 'Términos y condiciones', secciones: TERMINOS },
  privacidad: { titulo: 'Política de privacidad', secciones: PRIVACIDAD },
}

/** Páginas públicas de términos y privacidad (Fase 8). */
export default function LegalPage({ documento }: { documento: 'terminos' | 'privacidad' }) {
  const { titulo, secciones } = DOCUMENTOS[documento]
  return (
    <main className="legal">
      <div className="marca">
        <span className="logo-f">F</span>
        <strong>Fluxus</strong>
      </div>
      <h1>{titulo}</h1>
      <p className="muted">Versión vigente: {TERMINOS_VERSION}</p>
      {secciones.map((s) => (
        <section key={s.titulo}>
          <h2>{s.titulo}</h2>
          {s.parrafos.map((p) => (
            <p key={p}>{p}</p>
          ))}
        </section>
      ))}
      <p className="muted">
        {documento === 'terminos' ? (
          <Link to="/privacidad">Ver la política de privacidad</Link>
        ) : (
          <Link to="/terminos">Ver los términos y condiciones</Link>
        )}{' '}
        · <Link to="/">Volver a Fluxus</Link>
      </p>
    </main>
  )
}
