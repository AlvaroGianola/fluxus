// Fase 10 (ADR-0020): encabezados de seguridad y tamaño de los pedidos, en el nginx real.
import { expect, test } from './soporte.ts'

const OBLIGATORIOS = {
  'x-content-type-options': /^nosniff$/,
  'x-frame-options': /^DENY$/,
  'strict-transport-security': /max-age=\d{8}/,
  'content-security-policy': /default-src 'self'.*frame-ancestors 'none'/,
  'referrer-policy': /strict-origin/,
}

test('todas las respuestas llevan los encabezados de seguridad', async ({ request }) => {
  const html = await (await request.get('/')).text()
  const js = /\/assets\/[\w-]+\.js/.exec(html)?.[0]
  expect(js).toBeTruthy()
  for (const ruta of ['/', '/login', js as string, '/assets/no-existe.js', '/api/health', '/api/no-existe', '/api/me']) {
    const h = (await request.get(ruta)).headers()
    for (const [nombre, valor] of Object.entries(OBLIGATORIOS)) expect(h[nombre], `${ruta}: ${nombre}`).toMatch(valor)
    expect(h['server'] ?? '', ruta).not.toMatch(/\d/) // sin versión
  }
  expect((await request.get('/api/health')).headers()['cache-control']).toBe('no-store')
  expect((await request.get(js as string)).headers()['cache-control']).toContain('immutable')
})

test('un script inyectado en la página no se ejecuta', async ({ browser }) => {
  // Página propia (sin el control de violaciones): acá la violación es lo esperado.
  const page = await browser.newPage()
  await page.goto('/login')
  const ejecutado = await page.evaluate(() => {
    const s = document.createElement('script')
    s.textContent = 'window.inyectado = true'
    document.body.append(s)
    return 'inyectado' in window
  })
  expect(ejecutado).toBe(false)
  await page.close()
})

test('tamaño de los pedidos: planillas hasta 2 MB, el resto chico', async ({ request, api }) => {
  const grande = await request.post('/api/auth/login', { data: { email: 'a@example.com', password: 'x'.repeat(300_000) } })
  expect(grande.status()).toBe(413)
  // Planilla de 1,5 MB: tiene que llegar a la API (antes nginx la cortaba en 1 MB).
  const { cuenta } = await api.crearCuenta('Banco', '0')
  const fila = `01/11/2026;Gasto;${'x'.repeat(480)};;;ARS;-10,00\r\n`
  const csv = 'Fecha;Tipo;Descripción;Categoría;Cuenta;Moneda;Monto\r\n' + fila.repeat(3000)
  expect(csv.length).toBeGreaterThan(1_400_000)
  const { cantidad } = await api.importarCsv('grande.csv', csv, cuenta.id)
  expect(cantidad).toBeGreaterThan(0)
})
