// Fase 9 (ADR-0019): el administrador suspende a un usuario, que pierde la sesión y no
// puede volver a entrar; al reactivarlo puede entrar otra vez. El administrador sintético
// lo crea scripts/e2e.sh (E2E_ADMIN_EMAIL / E2E_ADMIN_PASSWORD).
import { crearUsuarioActivo, expect, iniciarSesionApi, test, type Usuario } from './soporte.ts'

const ADMIN: Usuario = {
  nombre: 'Admin E2E',
  email: process.env.E2E_ADMIN_EMAIL ?? '',
  password: process.env.E2E_ADMIN_PASSWORD ?? '',
}

test('el administrador suspende y reactiva a un usuario', async ({ page, context, browser, request }) => {
  test.skip(!ADMIN.email, 'falta el administrador E2E (correr con scripts/e2e.sh)')

  // La víctima: usuario común con sesión abierta en otro navegador.
  const victima = await crearUsuarioActivo(request)
  const otroContexto = await browser.newContext({ baseURL: test.info().project.use.baseURL })
  const apiVictima = await iniciarSesionApi(otroContexto, victima)
  await apiVictima.get('/me')

  // El administrador entra al panel; los usuarios comunes no ven el menú.
  await iniciarSesionApi(context, ADMIN)
  await page.goto('/admin')
  await expect(page.getByRole('link', { name: /Administración/ })).toBeVisible()
  await page.getByLabel('Buscar usuarios').fill(victima.email)
  await page.getByRole('button', { name: 'Buscar' }).click()

  await page.getByRole('button', { name: `Suspender a ${victima.email}` }).click()
  const dialogo = page.getByRole('alertdialog')
  await dialogo.getByRole('button', { name: 'Suspender' }).click()
  await expect(page.getByText('El usuario fue suspendido y se cerraron sus sesiones.')).toBeVisible()

  // Su access token ya no sirve y no puede iniciar sesión.
  expect(await apiVictima.status('/me')).toBe(401)
  const login = await request.post('/api/auth/login', { data: { email: victima.email, password: victima.password } })
  expect(login.status()).toBe(403)
  expect(((await login.json()) as { codigo: string }).codigo).toBe('CUENTA_NO_HABILITADA')

  // Reactivar devuelve el acceso.
  await page.getByRole('button', { name: `Reactivar a ${victima.email}` }).click()
  await dialogo.getByRole('button', { name: 'Reactivar' }).click()
  await expect(page.getByText('El usuario fue reactivado.')).toBeVisible()
  const otraVez = await request.post('/api/auth/login', { data: { email: victima.email, password: victima.password } })
  expect(otraVez.ok()).toBeTruthy()
  await otroContexto.close()
})

test('un usuario común no entra al panel', async ({ conSesion: page, api }) => {
  await expect(page.getByRole('link', { name: /Administración/ })).toHaveCount(0)
  await page.goto('/admin')
  await expect(page).toHaveURL(/\/$/)
  void api
})
