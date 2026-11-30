import { Check, Circle } from 'lucide-react'
import { chequearPassword } from '../auth/politica.ts'

const ITEMS = [
  ['largo', 'Al menos 8 caracteres'],
  ['mayuscula', 'Una mayúscula'],
  ['minuscula', 'Una minúscula'],
  ['numero', 'Un número'],
] as const

export default function RequisitosPassword({ password }: { password: string }) {
  const c = chequearPassword(password)
  return (
    <ul className="requisitos" aria-label="Requisitos de la contraseña">
      {ITEMS.map(([k, texto]) => (
        <li key={k} className={c[k] ? 'cumple' : ''}>
          {c[k] ? <Check size={13} /> : <Circle size={11} />} {texto}
        </li>
      ))}
    </ul>
  )
}
