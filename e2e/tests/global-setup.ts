// Espera a que el stack responda (nginx -> API -> base) antes de arrancar las pruebas.
const BASE = process.env.BASE_URL ?? 'http://localhost:8080'
const MAILPIT = process.env.MAILPIT_URL ?? 'http://mailpit:8025'

async function esperar(url: string, segundos = 90): Promise<void> {
  const limite = Date.now() + segundos * 1000
  let ultimo = ''
  while (Date.now() < limite) {
    try {
      const r = await fetch(url)
      if (r.ok) return
      ultimo = `HTTP ${r.status}`
    } catch (e) {
      ultimo = String(e)
    }
    await new Promise((r) => setTimeout(r, 1000))
  }
  throw new Error(`${url} no respondió en ${segundos} s (${ultimo})`)
}

export default async function globalSetup(): Promise<void> {
  await esperar(`${BASE}/api/health`)
  await esperar(`${MAILPIT}/api/v1/info`)
}
