import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import {
  Bell,
  ChevronDown,
  LayoutDashboard,
  LogOut,
  Menu,
  Search,
  Settings,
  ShieldCheck,
  Shuffle,
  Sparkles,
  Wand2,
} from 'lucide-react'
import { EVENTO_DATOS, prospectiva, type Moneda } from '../api/client.ts'
import { useAuth } from '../auth/useAuth.ts'
import AceptarTerminos from '../components/AceptarTerminos.tsx'
import { Campana } from '../components/alertas.tsx'
import { MONEDAS } from '../utils/formato.ts'
import { useMoneda } from './MonedaContext.tsx'

const TITULOS: Record<string, string> = {
  '/': 'Dashboard financiero',
  '/movimientos': 'Movimientos financieros',
  '/configuracion': 'Configuración',
  '/alertas': 'Centro de alertas',
  '/admin': 'Administración',
}

export default function AppLayout() {
  const { pathname } = useLocation()
  const [menuAbierto, setMenuAbierto] = useState(false)

  // Al navegar en el celular, se cierra el menú lateral.
  useEffect(() => setMenuAbierto(false), [pathname])

  return (
    <div className="app">
      <Sidebar abierta={menuAbierto} />
      <div className={`velo ${menuAbierto ? 'visible' : ''}`} onClick={() => setMenuAbierto(false)} />
      <div className="principal">
        <Topbar titulo={TITULOS[pathname] ?? 'Fluxus'} onMenu={() => setMenuAbierto(true)} />
        <main className="contenido">
          <Outlet />
        </main>
      </div>
      <AceptarTerminos />
    </div>
  )
}

function Sidebar({ abierta }: { abierta: boolean }) {
  const { usuario } = useAuth()
  const [sinLeer, setSinLeer] = useState(0)

  useEffect(() => {
    const cargar = () =>
      void prospectiva
        .alertas()
        .then((r) => setSinLeer(r.no_leidas))
        .catch(() => undefined)
    cargar()
    window.addEventListener(EVENTO_DATOS, cargar)
    return () => window.removeEventListener(EVENTO_DATOS, cargar)
  }, [])

  return (
    <aside className={`sidebar ${abierta ? 'abierta' : ''}`} aria-label="Navegación principal">
      <Link to="/" className="logo-card">
        <span className="logo-f">F</span>
        <span>
          <span className="eyebrow">Fluxus</span>
          <strong>Finanzas personales</strong>
        </span>
      </Link>
      <nav className="nav">
        <NavLink to="/" end>
          <LayoutDashboard size={18} /> Dashboard
        </NavLink>
        <NavLink to="/movimientos">
          <Shuffle size={18} /> Movimientos
        </NavLink>
        <NavLink to="/simulador">
          <Wand2 size={18} /> Simulador
        </NavLink>
        <NavLink to="/alertas">
          <Bell size={18} /> Alertas {sinLeer > 0 && <span className="badge peligro">{sinLeer}</span>}
        </NavLink>
        <NavLink to="/configuracion">
          <Settings size={18} /> Configuración
        </NavLink>
        {usuario?.rol === 'ADMIN' && (
          <NavLink to="/admin">
            <ShieldCheck size={18} /> Administración
          </NavLink>
        )}
      </nav>
      <div className="sidebar-pie card card-oscura">
        <div className="fila">
          <span className="icon-box indigo">
            <Sparkles size={17} />
          </span>
          <div>
            <strong style={{ color: '#fff', fontSize: '0.88rem' }}>Proyección inteligente</strong>
            <p className="muted" style={{ fontSize: '0.75rem' }}>
              Basada en tus hábitos: saldo de fin de mes y alertas de quiebre de caja.
            </p>
          </div>
        </div>
      </div>
    </aside>
  )
}

function Topbar({ titulo, onMenu }: { titulo: string; onMenu: () => void }) {
  const { moneda, setMoneda } = useMoneda()
  const navigate = useNavigate()
  const [busqueda, setBusqueda] = useState('')

  function buscar(e: FormEvent) {
    e.preventDefault()
    const q = busqueda.trim()
    navigate(q ? `/movimientos?q=${encodeURIComponent(q)}` : '/movimientos')
  }

  return (
    <header className="topbar">
      <button type="button" className="btn btn-secundario btn-icono hamburguesa" onClick={onMenu} aria-label="Abrir menú">
        <Menu size={18} />
      </button>
      <div className="topbar-titulo">
        <span className="eyebrow">Fluxus</span>
        <h1>{titulo}</h1>
      </div>
      <div className="topbar-acciones">
        <form onSubmit={buscar} role="search" className="input-con-icono buscador">
          <Search size={16} />
          <input
            className="input"
            placeholder="Buscar movimiento"
            aria-label="Buscar movimiento"
            value={busqueda}
            onChange={(e) => setBusqueda(e.target.value)}
          />
        </form>
        <select
          className="select select-moneda"
          aria-label="Moneda"
          value={moneda}
          onChange={(e) => setMoneda(e.target.value as Moneda)}
        >
          {MONEDAS.map((m) => (
            <option key={m}>{m}</option>
          ))}
        </select>
        <Campana />
        <MenuUsuario />
      </div>
    </header>
  )
}

function MenuUsuario() {
  const { usuario, cerrarSesion } = useAuth()
  const [abierto, setAbierto] = useState(false)
  const ref = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!abierto) return
    const fuera = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) setAbierto(false)
    }
    document.addEventListener('mousedown', fuera)
    return () => document.removeEventListener('mousedown', fuera)
  }, [abierto])

  return (
    <div className="usuario-menu" ref={ref}>
      <button
        type="button"
        className="usuario-boton"
        aria-haspopup="menu"
        aria-expanded={abierto}
        onClick={() => setAbierto(!abierto)}
      >
        <span className="avatar">{usuario?.nombre.charAt(0).toUpperCase()}</span>
        <span className="usuario-texto">
          <strong>{usuario?.nombre}</strong>
          <small>{usuario?.rol === 'DEMO' ? 'Cuenta demo' : 'Cuenta personal'}</small>
        </span>
        <ChevronDown size={15} className="usuario-texto" />
      </button>
      {abierto && (
        <div className="menu" role="menu">
          <Link to="/configuracion" role="menuitem" onClick={() => setAbierto(false)}>
            <Settings size={16} /> Configuración
          </Link>
          <button type="button" role="menuitem" onClick={() => void cerrarSesion()}>
            <LogOut size={16} /> Cerrar sesión
          </button>
        </div>
      )}
    </div>
  )
}
