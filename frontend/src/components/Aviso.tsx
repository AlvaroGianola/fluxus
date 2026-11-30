import { AlertTriangle, CheckCircle2, Info, XCircle } from 'lucide-react'

export type TipoAviso = 'ok' | 'error' | 'info' | 'alerta'

const ICONOS = { ok: CheckCircle2, error: XCircle, info: Info, alerta: AlertTriangle }

export default function Aviso({ tipo, children }: { tipo: TipoAviso; children: string }) {
  const Icono = ICONOS[tipo]
  return (
    <div className={`aviso aviso-${tipo}`} role={tipo === 'error' ? 'alert' : 'status'}>
      <Icono size={17} aria-hidden />
      <p>{children}</p>
    </div>
  )
}
