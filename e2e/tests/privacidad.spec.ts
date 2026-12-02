// CU-15 (eliminar usuario) y privacidad (Fase 8): exportar los datos, eliminar la cuenta
// con contraseña + código por correo, y volver a registrarse con el mismo correo.
import { codigoOtp, crearUsuarioActivo, esperarCorreo, expect, historiaCsv, test } from './soporte.ts'

test('exportar los datos y eliminar la cuenta con contraseña y código (CU-15)', async ({
  conSesion: page,
  api,
  usuario,
  request,
}) => {
  const { cuenta } = await api.crearCuenta('Banco a borrar', '0')
  await api.importarCsv('historia.csv', historiaCsv(2), cuenta.id)

  await page.goto('/configuracion?tab=privacidad')

  // Derecho de acceso: descarga un JSON con todos los datos.
  const descarga = page.waitForEvent('download')
  await page.getByRole('button', { name: /Descargar mis datos/ }).click()
  expect((await descarga).suggestedFilename()).toMatch(/^fluxus-datos-.*\.json$/)

  // A1: el aviso del TP y cancelar no cambia nada.
  await page.getByRole('button', { name: 'Eliminar cuenta' }).click()
  const aviso = page.getByRole('alertdialog')
  await expect(aviso).toContainText('Esta operación es irreversible')
  await aviso.getByRole('button', { name: 'Cancelar' }).click()
  await expect(aviso).toBeHidden()

  // A2: contraseña incorrecta.
  await page.getByRole('button', { name: 'Eliminar cuenta' }).click()
  await aviso.getByRole('button', { name: 'Continuar' }).click()
  await page.getByLabel('Contraseña actual').fill('Incorrecta123')
  await page.getByRole('button', { name: 'Continuar' }).click()
  await expect(page.getByText('La contraseña ingresada es incorrecta.', { exact: false })).toBeVisible()

  // Pasos 5 a 9: contraseña correcta y código por correo.
  const desde = Date.now() - 1000
  await page.getByLabel('Contraseña actual').fill(usuario.password)
  await page.getByRole('button', { name: 'Continuar' }).click()
  const codigo = codigoOtp(await esperarCorreo(request, usuario.email, 'eliminar tu cuenta', { despuesDe: desde }))

  // A3: código inválido.
  await page.getByLabel('Código de confirmación').fill(codigo === '000000' ? '111111' : '000000')
  await page.getByRole('button', { name: 'Eliminar definitivamente' }).click()
  await expect(page.getByText('El código ingresado no es válido.', { exact: false })).toBeVisible()

  await page.getByLabel('Código de confirmación').fill(codigo)
  await page.getByRole('button', { name: 'Eliminar definitivamente' }).click()

  // Pasos 11 y 12: sesión cerrada, mensaje y correo de confirmación.
  await expect(page).toHaveURL(/\/login$/)
  await expect(page.getByText('Su cuenta ha sido eliminada exitosamente. Lamentamos que se vaya.')).toBeVisible()
  const despedida = await esperarCorreo(request, usuario.email, 'tu cuenta fue eliminada', { despuesDe: desde })
  expect(despedida).toContain('Lamentamos que se vaya')

  // La sesión ya no sirve y el correo queda libre para registrarse de nuevo.
  await page.goto('/')
  await expect(page).toHaveURL(/\/login/)
  const login = await request.post('/api/auth/login', { data: { email: usuario.email, password: usuario.password } })
  expect(login.status()).toBe(401)
  await crearUsuarioActivo(request, usuario)
})

test('las páginas legales son públicas y el registro las enlaza', async ({ page }) => {
  await page.goto('/registro')
  await expect(page.getByRole('link', { name: 'términos y condiciones' })).toHaveAttribute('href', '/terminos')
  await page.goto('/privacidad')
  await expect(page.getByRole('heading', { name: 'Política de privacidad' })).toBeVisible()
  await page.goto('/terminos')
  await expect(page.getByRole('heading', { name: 'Términos y condiciones' })).toBeVisible()
})
