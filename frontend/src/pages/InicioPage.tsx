import { useLocation } from 'react-router-dom'
import { useAuth } from '../auth/useAuth.ts'
import Aviso from '../components/Aviso.tsx'

export default function InicioPage() {
  const { usuario, cerrarSesion } = useAuth()
  const bienvenida = (useLocation().state as { bienvenida?: string } | null)?.bienvenida

  return (
    <main className="tarjeta">
      <h1>Hola, {usuario?.nombre}</h1>
      {bienvenida && <Aviso tipo="ok">{bienvenida}</Aviso>}
      <p>
        Sesión iniciada como <strong>{usuario?.email}</strong>. El dashboard llega en las
        próximas fases.
      </p>
      <button type="button" className="secundario" onClick={() => void cerrarSesion()}>
        Cerrar sesión
      </button>
    </main>
  )
}
