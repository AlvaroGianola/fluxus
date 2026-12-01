// CU-08 / H0017 / H0018: el dashboard completo carga en menos de 5 s con 12 meses de
// historia y, si un servicio falla, muestra el resto con un aviso parcial.
import { expect, historiaCsv, test } from './soporte.ts'

test('H0018: con 12 meses de historia, el dashboard completo carga en menos de 5 s', async ({ conSesion: page, api }) => {
  const { cuenta } = await api.crearCuenta('Banco historia', '0')
  const { cantidad } = await api.importarCsv('historia.csv', historiaCsv(12), cuenta.id)
  expect(cantidad).toBe(72)

  const inicio = Date.now()
  await page.goto('/')
  await expect(page.getByLabel('Saldo actual')).toContainText('$')
  await expect(page.getByLabel('Saldo proyectado fin de mes')).toContainText('$')
  await expect(page.getByLabel('Evolución del saldo').locator('svg').first()).toBeVisible()
  await expect(page.getByLabel('Proyección').getByText(/6 meses/)).toBeVisible()
  await expect(page.getByLabel('Categorías de gasto').locator('svg').first()).toBeVisible()
  await expect(page.locator('.esqueleto')).toHaveCount(0)
  const ms = Date.now() - inicio

  test.info().annotations.push({ type: 'carga del dashboard', description: `${ms} ms` })
  console.log(`H0018: dashboard completo en ${ms} ms`)
  expect(ms).toBeLessThan(5000)
})

test('CU-08: si la proyección falla, el resto del dashboard sigue y avisa', async ({ conSesion: page, api }) => {
  await api.crearCuenta('Banco aviso', '250000')
  await page.route(/\/api\/proyeccion(\?|$)/, (r) => r.fulfill({ status: 503, contentType: 'application/json', body: '{}' }))
  await page.goto('/')
  await expect(
    page.getByLabel('Proyección').getByText('No fue posible calcular la proyección en este momento. El resto del dashboard sigue disponible.'),
  ).toBeVisible()
  await expect(page.getByLabel('Saldo actual')).toContainText('250.000')
})
