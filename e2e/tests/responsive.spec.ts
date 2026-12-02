// "Cliente web responsive" (TP): en un celular, las páginas principales no tienen
// scroll horizontal. Corre en el proyecto "celular" (Pixel 7).
import { expect, historiaCsv, test } from './soporte.ts'

const PAGINAS = ['/', '/movimientos', '/simulador', '/alertas', '/configuracion']

test('sin scroll horizontal en las páginas principales', async ({ conSesion: page, api }) => {
  const { cuenta } = await api.crearCuenta('Banco celular', '0')
  await api.importarCsv('historia.csv', historiaCsv(3), cuenta.id)
  for (const ruta of PAGINAS) {
    await page.goto(ruta)
    // El layout con sesión se monta cuando terminó la renovación de sesión: navegar antes
    // cortaría ese pedido y la cookie rotada no llegaría al navegador.
    await expect(page.locator('main.contenido')).toBeVisible()
    await expect(page.locator('.esqueleto')).toHaveCount(0)
    const { ancho, viewport } = await page.evaluate(() => ({
      ancho: document.documentElement.scrollWidth,
      viewport: window.innerWidth,
    }))
    expect(ancho, `scroll horizontal en ${ruta}`).toBeLessThanOrEqual(viewport)
  }
  // el menú se abre con la hamburguesa
  await page.goto('/')
  await page.getByRole('button', { name: 'Abrir menú' }).click()
  await page.getByRole('link', { name: 'Simulador' }).click()
  await expect(page).toHaveURL('/simulador')
})
