// CU-07 / H0014 / H0015: simular dos gastos, compararlos y ver el recomendado, sin que
// cambien los movimientos reales.
import { expect, historiaCsv, test } from './soporte.ts'

function enDias(dias: number): string {
  const d = new Date()
  d.setDate(d.getDate() + dias)
  return d.toISOString().slice(0, 10)
}

test('simular, comparar escenarios y recomendar sin tocar los datos reales', async ({ conSesion: page, api }) => {
  const { cuenta } = await api.crearCuenta('Banco simulador', '0')
  await api.importarCsv('historia.csv', historiaCsv(6), cuenta.id)
  const antes = await api.get<{ total: number }>('/movimientos')

  await page.goto('/simulador')
  const resultado = page.getByRole('region', { name: 'Resultado de la simulación' })
  const simular = async (nombre: string, monto: string) => {
    await page.getByLabel('Nombre del gasto').fill(nombre)
    await page.getByLabel('Monto', { exact: true }).fill(monto)
    await page.getByLabel('Fecha estimada').fill(enDias(20))
    await page.getByRole('button', { name: 'Simular gasto' }).click()
    await expect(page.getByRole('heading', { name: new RegExp(nombre) }).or(resultado.getByText(nombre)).first()).toBeVisible()
  }

  await simular('Notebook', '300000')
  await expect(resultado.getByLabel('Evaluación de riesgo')).toContainText(/Riesgo (bajo|medio|alto)/)
  await expect(resultado.getByLabel('Variación')).toContainText('300.000')

  await simular('Auto usado', '2500000')

  await page.getByRole('button', { name: /Comparar/ }).click()
  const comparacion = page.getByRole('region', { name: 'Comparación de escenarios' })
  await expect(comparacion.getByRole('row', { name: /Notebook/ })).toContainText('Recomendado')
  await expect(comparacion.getByRole('row', { name: /Auto usado/ })).not.toContainText('Recomendado')

  // H0014: ningún movimiento real nuevo
  const despues = await api.get<{ total: number }>('/movimientos')
  expect(despues.total).toBe(antes.total)
})
