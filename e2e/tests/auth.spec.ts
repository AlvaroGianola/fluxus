// CU-12 (registro y activación), CU-13 (login con OTP), CU-08 A1 (dashboard vacío)
// y CU-16 (recuperar la contraseña), todo por la interfaz y con los correos de mailpit.
import { codigoOtp, crearUsuarioActivo, enlaceDe, esperarCorreo, expect, iniciarSesionApi, nuevoUsuario, test } from './soporte.ts'

test('registro, activación por correo, login con OTP y dashboard vacío (CU-12, CU-13, CU-08 A1)', async ({ page, request }) => {
  const u = nuevoUsuario()

  await page.goto('/registro')
  await page.getByLabel('Nombre de usuario').fill(u.nombre)
  await page.getByLabel('Correo electrónico').fill(u.email)
  await page.getByLabel('Contraseña', { exact: true }).fill(u.password)
  await page.getByLabel('Confirmación de contraseña').fill(u.password)
  await page.getByRole('checkbox', { name: /Acepto los términos/ }).check()
  await page.getByRole('button', { name: 'Crear cuenta' }).click()
  await expect(page.getByRole('heading', { name: 'Revisá tu correo' })).toBeVisible()

  await page.goto(enlaceDe(await esperarCorreo(request, u.email, 'activá tu cuenta'), '/activar'))
  await expect(page.getByText(/activada/i)).toBeVisible()
  await page.getByRole('link', { name: 'Iniciar sesión' }).click()

  const desde = Date.now() - 1000
  await page.getByLabel('Correo electrónico').fill(u.email)
  await page.getByLabel('Contraseña').fill(u.password)
  await page.getByRole('button', { name: 'Ingresar' }).click()
  const codigo = codigoOtp(await esperarCorreo(request, u.email, 'código de verificación', { despuesDe: desde }))
  await page.getByLabel('Código de verificación').fill(codigo)
  await page.getByRole('button', { name: 'Verificar' }).click()

  await expect(page).toHaveURL('/')
  await expect(page.getByLabel('Primeros pasos')).toContainText('Creá tu primera cuenta')
  await expect(page.getByText('No hay información financiera suficiente para mostrar')).toBeVisible()
})

test('un código OTP incorrecto no da acceso (CU-13 A3)', async ({ page, request }) => {
  const u = await crearUsuarioActivo(request)
  await page.goto('/login')
  await page.getByLabel('Correo electrónico').fill(u.email)
  await page.getByLabel('Contraseña').fill(u.password)
  await page.getByRole('button', { name: 'Ingresar' }).click()
  await page.getByLabel('Código de verificación').fill('000000')
  await page.getByRole('button', { name: 'Verificar' }).click()
  await expect(page.getByRole('alert')).toBeVisible()
  await expect(page).not.toHaveURL('/')
})

test('recuperar la contraseña y entrar con la nueva (CU-16)', async ({ page, request }) => {
  const u = await crearUsuarioActivo(request)

  await page.goto('/login')
  await page.getByRole('link', { name: 'Olvidé mi contraseña' }).click()
  await page.getByLabel('Correo electrónico').fill(u.email)
  await page.getByRole('button', { name: 'Enviar enlace' }).click()
  const enlace = enlaceDe(await esperarCorreo(request, u.email, 'restablecé tu contraseña'), '/restablecer')

  const nueva = `${u.password}Z`
  await page.goto(enlace)
  await page.getByLabel('Nueva contraseña').fill(nueva)
  await page.getByLabel('Confirmación de contraseña').fill(nueva)
  await page.getByRole('button', { name: 'Guardar contraseña' }).click()
  await expect(page.getByText('Tu contraseña fue actualizada')).toBeVisible()

  // la contraseña vieja ya no sirve y la nueva sí
  const vieja = await request.post('/api/auth/login', { data: { email: u.email, password: u.password } })
  expect(vieja.status()).toBe(401)
  await iniciarSesionApi(page.context(), { ...u, password: nueva })
  await page.goto('/')
  await expect(page.getByLabel('Saldo actual')).toBeVisible()
})
