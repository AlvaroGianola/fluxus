// Formato de montos y fechas en estilo argentino. Los montos llegan como texto
// ("1234.50") y se formatean sin pasar por aritmética de punto flotante.

const formateadores = new Map<string, Intl.NumberFormat>()

export function formatearMonto(monto: string, moneda: string): string {
  let f = formateadores.get(moneda)
  if (!f) {
    f = new Intl.NumberFormat('es-AR', { style: 'currency', currency: moneda })
    formateadores.set(moneda, f)
  }
  // Number() alcanza para MOSTRAR (NUMERIC 18,2 entra en un double con 2 decimales).
  return f.format(Number(monto))
}

const compactos = new Map<string, Intl.NumberFormat>()

/** Monto abreviado para ejes y totales chicos: "$ 1,2 M". */
export function formatearCompacto(valor: number, moneda: string): string {
  let f = compactos.get(moneda)
  if (!f) {
    f = new Intl.NumberFormat('es-AR', {
      style: 'currency',
      currency: moneda,
      notation: 'compact',
      maximumFractionDigits: 1,
    })
    compactos.set(moneda, f)
  }
  return f.format(valor)
}

const fechaCorta = new Intl.DateTimeFormat('es-AR', {
  day: '2-digit',
  month: 'short',
  timeZone: 'America/Argentina/Buenos_Aires',
})

/** "12 nov." para tablas compactas. */
export function formatearFechaCorta(iso: string): string {
  return fechaCorta.format(new Date(iso))
}

const fecha = new Intl.DateTimeFormat('es-AR', {
  day: '2-digit',
  month: '2-digit',
  year: 'numeric',
  timeZone: 'America/Argentina/Buenos_Aires',
})

export function formatearFecha(iso: string): string {
  return fecha.format(new Date(iso))
}

/** Fecha de hoy en Argentina como YYYY-MM-DD (para <input type="date">). */
export function hoyISO(): string {
  return new Intl.DateTimeFormat('en-CA', { timeZone: 'America/Argentina/Buenos_Aires' }).format(
    new Date(),
  )
}

/** YYYY-MM-DD de una fecha ISO, en hora argentina. */
export function fechaISO(iso: string): string {
  return new Intl.DateTimeFormat('en-CA', { timeZone: 'America/Argentina/Buenos_Aires' }).format(
    new Date(iso),
  )
}

export const ETIQUETA_TIPO_CUENTA: Record<string, string> = {
  CAJA_AHORRO: 'Caja de ahorro',
  CUENTA_CORRIENTE: 'Cuenta corriente',
  TARJETA_CREDITO: 'Tarjeta de crédito',
  TARJETA_DEBITO: 'Tarjeta de débito',
  OTRA: 'Otra',
}

export const MONEDAS = ['ARS', 'USD', 'EUR'] as const

/** Validación local del monto (CU-02/03 A1); la API vuelve a validar. */
export function montoValido(texto: string): boolean {
  const t = texto.trim().replace(',', '.')
  return /^\d+(\.\d{1,2})?$/.test(t) && Number(t) > 0
}

export const MSG_MONTO_INVALIDO =
  'El monto ingresado no es válido. Debe ser un valor numérico mayor a cero.'
