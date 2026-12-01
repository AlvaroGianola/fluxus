// Etiquetas y tonos de las alertas (CU-06) y del nivel de riesgo (CU-08).
import type { Alerta, NivelRiesgo, Severidad } from '../api/client.ts'

export const SEVERIDAD: Record<Severidad, { etiqueta: string; tono: 'peligro' | 'alerta' | 'info' | '' }> = {
  CRITICA: { etiqueta: 'Crítica', tono: 'peligro' },
  ALTA: { etiqueta: 'Alta', tono: 'peligro' },
  MEDIA: { etiqueta: 'Media', tono: 'alerta' },
  BAJA: { etiqueta: 'Baja', tono: 'info' },
  INFO: { etiqueta: 'Info', tono: '' },
}

export const TIPO_ALERTA: Record<Alerta['tipo'], string> = {
  QUIEBRE_CAJA: 'Quiebre de caja',
  SALDO_BAJO: 'Tendencia',
  GASTO_ALTO: 'Gastos',
  SUSCRIPCION: 'Suscripciones',
  OTRA: 'Otra',
}

export const RIESGO: Record<NivelRiesgo, { tono: 'ok' | 'alerta' | 'peligro'; badge: string; texto: string }> = {
  BAJO: {
    tono: 'ok',
    badge: 'Sin señales de riesgo',
    texto: 'No hay alertas de saldo vigentes. La proyección no muestra quiebres de caja.',
  },
  MEDIO: {
    tono: 'alerta',
    badge: 'Señal preventiva activa',
    texto: 'Tu saldo viene en baja. Revisá tus gastos próximos para no llegar a un descubierto.',
  },
  ALTO: {
    tono: 'peligro',
    badge: 'Requiere atención',
    texto: 'Hay un quiebre de caja actual o proyectado. Revisá tus movimientos y gastos próximos.',
  },
}
