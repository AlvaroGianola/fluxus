// Diálogo de confirmación propio: reemplaza a window.confirm (que no se puede estilar,
// bloquea la pestaña y no lo pueden manejar las pruebas E2E ni algunos navegadores).
// Accesible: role="alertdialog", foco atrapado, Esc cancela y el foco vuelve al botón
// que lo abrió.
import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react'
import { TriangleAlert } from 'lucide-react'
import { ContextoConfirmar, type Confirmar, type OpcionesConfirmar } from '../hooks/useConfirmar.ts'

interface Pedido extends OpcionesConfirmar {
  resolver: (ok: boolean) => void
  origen: HTMLElement | null
}

export function ConfirmarProvider({ children }: { children: ReactNode }) {
  const [pedido, setPedido] = useState<Pedido | null>(null)

  const confirmar = useCallback<Confirmar>(
    (opciones) =>
      new Promise<boolean>((resolver) => {
        const activo = document.activeElement
        setPedido({ ...opciones, resolver, origen: activo instanceof HTMLElement ? activo : null })
      }),
    [],
  )

  const cerrar = useCallback(
    (ok: boolean) => {
      if (!pedido) return
      pedido.resolver(ok)
      setPedido(null)
      // devolver el foco a quien abrió el diálogo, si sigue en la página
      const origen = pedido.origen
      if (origen?.isConnected) setTimeout(() => origen.focus(), 0)
    },
    [pedido],
  )

  return (
    <ContextoConfirmar.Provider value={confirmar}>
      {children}
      {pedido && <DialogoConfirmar pedido={pedido} onCerrar={cerrar} />}
    </ContextoConfirmar.Provider>
  )
}

function DialogoConfirmar({ pedido, onCerrar }: { pedido: Pedido; onCerrar: (ok: boolean) => void }) {
  const caja = useRef<HTMLDivElement>(null)
  const cancelar = useRef<HTMLButtonElement>(null)
  const { titulo = 'Confirmar', mensaje, confirmar = 'Eliminar', peligro = true } = pedido

  useEffect(() => {
    // el foco arranca en "Cancelar": un Enter accidental no borra nada
    cancelar.current?.focus()
  }, [])

  function teclado(e: React.KeyboardEvent) {
    if (e.key === 'Escape') {
      e.stopPropagation()
      onCerrar(false)
      return
    }
    if (e.key !== 'Tab' || !caja.current) return
    const focos = caja.current.querySelectorAll<HTMLElement>('button')
    const primero = focos[0]
    const ultimo = focos[focos.length - 1]
    if (e.shiftKey && document.activeElement === primero) {
      e.preventDefault()
      ultimo.focus()
    } else if (!e.shiftKey && document.activeElement === ultimo) {
      e.preventDefault()
      primero.focus()
    }
  }

  return (
    <div className="confirmar-fondo" onMouseDown={(e) => e.target === e.currentTarget && onCerrar(false)}>
      <div
        ref={caja}
        className="confirmar"
        role="alertdialog"
        aria-modal="true"
        aria-labelledby="confirmar-titulo"
        aria-describedby="confirmar-mensaje"
        onKeyDown={teclado}
      >
        <span className={`icon-box ${peligro ? 'rosa' : 'ambar'}`} aria-hidden>
          <TriangleAlert size={18} />
        </span>
        <div className="confirmar-texto">
          <h2 id="confirmar-titulo">{titulo}</h2>
          <p id="confirmar-mensaje">{mensaje}</p>
        </div>
        <div className="confirmar-acciones">
          <button ref={cancelar} type="button" className="btn btn-secundario" onClick={() => onCerrar(false)}>
            {pedido.cancelar ?? 'Cancelar'}
          </button>
          <button type="button" className={`btn ${peligro ? 'btn-peligro-lleno' : 'btn-primario'}`} onClick={() => onCerrar(true)}>
            {confirmar}
          </button>
        </div>
      </div>
    </div>
  )
}
