// CU-01..04 (cuentas y movimientos), CU-05 (categoría automática), CU-10 (saldo en el
// dashboard), CU-14 (editar y eliminar con el diálogo de confirmación) y CU-19 (importar).
import { expect, test } from './soporte.ts'

test('cuenta nueva, ingreso, gasto categorizado, edición y borrado con confirmación', async ({ conSesion: page }) => {
  // CU-01: alta de cuenta desde "Primeros pasos"
  await page.getByLabel('Primeros pasos').getByRole('link', { name: 'Crear cuenta' }).click()
  await page.getByRole('button', { name: 'Nueva cuenta' }).click()
  const drawer = page.getByRole('dialog', { name: 'Nueva cuenta' })
  await drawer.getByLabel('Alias').fill('Caja E2E')
  await drawer.getByLabel('Saldo inicial').fill('100000')
  await drawer.getByRole('button', { name: 'Crear cuenta' }).click()
  await expect(page.getByLabel('Cuentas')).toContainText('Caja E2E')

  // CU-02: ingreso
  await page.getByRole('link', { name: 'Movimientos' }).first().click()
  await page.getByRole('button', { name: 'Nuevo movimiento' }).click()
  let form = page.getByRole('form', { name: 'Nuevo movimiento' })
  await form.getByRole('button', { name: 'Ingreso', exact: true }).click()
  await form.getByLabel('Monto').fill('50000')
  await form.getByLabel('Descripción').fill('Honorarios sintéticos')
  await form.getByRole('button', { name: 'Registrar ingreso' }).click()
  await expect(page.getByRole('cell', { name: 'Honorarios sintéticos' })).toBeVisible()

  // CU-03 + CU-05: gasto con categoría automática
  await page.getByRole('button', { name: 'Nuevo movimiento' }).click()
  form = page.getByRole('form', { name: 'Nuevo movimiento' })
  await form.getByRole('button', { name: 'Gasto', exact: true }).click()
  await form.getByLabel('Monto').fill('12500')
  await form.getByLabel('Descripción').fill('Supermercado Coto compra semanal')
  await expect(form.getByText('Sugerencia:')).toBeVisible()
  await form.getByRole('button', { name: 'Registrar gasto' }).click()
  const fila = page.getByRole('row', { name: /Supermercado Coto/ })
  await expect(fila).toContainText('Alimentación')

  // CU-10: el dashboard muestra el saldo recalculado (100.000 + 50.000 − 12.500)
  await page.getByRole('link', { name: 'Dashboard' }).first().click()
  await expect(page.getByLabel('Saldo actual')).toContainText('137.500')

  // CU-14: editar el monto
  await page.getByRole('link', { name: 'Movimientos' }).first().click()
  await page.getByRole('row', { name: /Supermercado Coto/ }).getByRole('button', { name: 'Editar' }).click()
  const edicion = page.getByRole('form', { name: 'Editar movimiento' })
  await edicion.getByLabel('Monto').fill('20000')
  await edicion.getByRole('button', { name: 'Guardar cambios' }).click()
  await expect(page.getByRole('row', { name: /Supermercado Coto/ })).toContainText('20.000')

  // CU-14: eliminar con el diálogo propio; cancelar primero no borra nada
  await page.getByRole('row', { name: /Supermercado Coto/ }).getByRole('button', { name: 'Eliminar' }).click()
  const dialogo = page.getByRole('alertdialog', { name: 'Eliminar movimiento' })
  await expect(dialogo).toContainText('El balance se va a recalcular')
  await page.keyboard.press('Escape')
  await expect(dialogo).toBeHidden()
  await expect(page.getByRole('row', { name: /Supermercado Coto/ })).toBeVisible()

  await page.getByRole('row', { name: /Supermercado Coto/ }).getByRole('button', { name: 'Eliminar' }).click()
  await dialogo.getByRole('button', { name: 'Eliminar' }).click()
  await expect(page.getByRole('row', { name: /Supermercado Coto/ })).toHaveCount(0)

  await page.getByRole('link', { name: 'Dashboard' }).first().click()
  await expect(page.getByLabel('Saldo actual')).toContainText('150.000')
})

test('importar un CSV sintético y deshacer la importación (CU-19)', async ({ conSesion: page, api }) => {
  await api.crearCuenta('Banco E2E', '0')
  await page.goto('/movimientos')
  await page.getByRole('button', { name: 'Importar' }).click()
  const csv = [
    'Fecha;Tipo;Descripción;Categoría;Cuenta;Moneda;Monto',
    '02/01/2026;Ingreso;Sueldo sintético;;;ARS;500000,00',
    '05/01/2026;Gasto;Farmacia sintética;Salud;;ARS;-8000,00',
    '06/01/2026;Gasto;Colectivo sintético;Transporte;;ARS;-1200,00',
  ].join('\r\n')
  await page.getByLabel('Archivo a importar').setInputFiles({ name: 'movimientos.csv', mimeType: 'text/csv', buffer: Buffer.from(csv) })
  await page.getByRole('button', { name: 'Ver vista previa' }).click()
  await page.getByRole('button', { name: 'Importar 3 movimientos' }).click()
  await expect(page.getByText('Se importaron 3 movimientos')).toBeVisible()

  await page.getByRole('button', { name: 'Deshacer importación' }).click()
  await expect(page.getByText('Se deshizo la importación: se eliminaron 3 movimientos')).toBeVisible()
})
