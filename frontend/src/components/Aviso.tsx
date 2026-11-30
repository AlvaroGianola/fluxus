export type TipoAviso = 'ok' | 'error' | 'info'

export default function Aviso({ tipo, children }: { tipo: TipoAviso; children: string }) {
  return (
    <p className={`aviso aviso-${tipo}`} role={tipo === 'error' ? 'alert' : 'status'}>
      {children}
    </p>
  )
}
