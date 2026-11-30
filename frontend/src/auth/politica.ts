// Misma política que el backend (CU-12): 8+ caracteres, mayúscula, minúscula y número.
// La validación definitiva la hace siempre la API.

export interface ChequeoPassword {
  largo: boolean
  mayuscula: boolean
  minuscula: boolean
  numero: boolean
}

export function chequearPassword(p: string): ChequeoPassword {
  return {
    largo: p.length >= 8,
    mayuscula: /[A-ZÑÁÉÍÓÚ]/.test(p),
    minuscula: /[a-zñáéíóú]/.test(p),
    numero: /\d/.test(p),
  }
}

export function passwordValida(p: string): boolean {
  return Object.values(chequearPassword(p)).every(Boolean)
}

export function emailConFormato(e: string): boolean {
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(e.trim())
}
