// CU-06 / H0013: un gasto que deja el saldo en negativo crea una alerta crítica en tiempo
// real (campana + correo); al borrarlo, la alerta queda resuelta.
import { esperarCorreo, expect, test } from './soporte.ts'

const TITULO = 'Saldo negativo o en cero (ARS)'

test('alerta crítica: campana, correo, marcar leída y resolución', async ({ conSesion: page, api, usuario, request }) => {
  const { cuenta } = await api.crearCuenta('Caja chica', '10000')
  const { movimiento } = await api.post<{ movimiento: { id: string } }>('/movimientos', {
    tipo: 'GASTO',
    cuenta_id: cuenta.id,
    monto: '60000',
    descripcion: 'Compra grande sintética',
  })

  // correo (solo para ALTA y CRITICA)
  const correo = await esperarCorreo(request, usuario.email, 'Saldo negativo o en cero')
  expect(correo).toContain('/alertas')

  // campana con notificaciones sin leer
  await page.reload()
  const campana = page.getByRole('button', { name: /Notificaciones: \d+ sin leer/ })
  await expect(campana).toBeVisible()
  await campana.click()
  await expect(page.getByRole('menu')).toContainText(TITULO)

  // centro de alertas: crítica y "Marcar leída"
  await page.goto('/alertas')
  const tarjeta = page.locator('article', { has: page.getByRole('heading', { name: TITULO }) })
  await expect(tarjeta).toContainText('Crítica')
  await expect(tarjeta).toContainText('Alerta crítica: su saldo es negativo o ha alcanzado cero')
  await tarjeta.getByRole('button', { name: 'Marcar leída' }).click()
  await expect(tarjeta.getByText('Nueva', { exact: true })).toBeHidden()

  // al borrar el gasto, el saldo vuelve a ser positivo y la alerta se resuelve
  await api.delete(`/movimientos/${movimiento.id}`)
  await page.reload()
  await page.getByRole('tab', { name: 'Resueltas' }).click()
  const resuelta = page.locator('article', { has: page.getByRole('heading', { name: TITULO }) })
  await expect(resuelta).toContainText('Resuelta')
})
