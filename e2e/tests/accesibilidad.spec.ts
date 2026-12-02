// Accesibilidad (agregado de calidad): axe-core en las páginas principales, sin
// violaciones serias ni críticas (WCAG 2.1 A/AA).
import AxeBuilder from '@axe-core/playwright'
import type { Page } from '@playwright/test'
import { expect, historiaCsv, test } from './soporte.ts'

async function violacionesGraves(page: Page, ruta: string): Promise<string[]> {
  await page.goto(ruta)
  await expect(page.locator('main, .acceso-card').first()).toBeVisible()
  await expect(page.locator('.esqueleto')).toHaveCount(0)
  const r = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']).analyze()
  return r.violations
    .filter((v) => v.impact === 'serious' || v.impact === 'critical')
    .map((v) => `${ruta}: ${v.id} (${v.nodes.length}) ${v.nodes[0]?.target.join(' ')}`)
}

test('páginas públicas sin violaciones serias', async ({ page }) => {
  const graves: string[] = []
  for (const ruta of ['/login', '/registro', '/recuperar', '/terminos', '/privacidad']) graves.push(...(await violacionesGraves(page, ruta)))
  expect(graves).toEqual([])
})

test('páginas con sesión sin violaciones serias', async ({ conSesion: page, api }) => {
  const { cuenta } = await api.crearCuenta('Banco a11y', '0')
  await api.importarCsv('historia.csv', historiaCsv(3), cuenta.id)
  const graves: string[] = []
  for (const ruta of ['/', '/movimientos', '/simulador', '/alertas', '/configuracion', '/configuracion?tab=privacidad']) {
    graves.push(...(await violacionesGraves(page, ruta)))
  }
  expect(graves).toEqual([])
})
