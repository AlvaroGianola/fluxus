// Pruebas E2E de Fluxus (Fase 7, ADR-0017). Corren dentro del contenedor de Playwright
// de compose.e2e.yml, contra el build de producción (ver scripts/e2e.ps1).
import { defineConfig, devices } from '@playwright/test'

const CI = !!process.env.CI

export default defineConfig({
  testDir: './tests',
  globalSetup: './tests/global-setup.ts',
  timeout: 90_000,
  expect: { timeout: 15_000 },
  fullyParallel: true,
  forbidOnly: CI,
  retries: CI ? 1 : 0,
  // Local: Docker Desktop suele tener poca RAM (2 GB por defecto en WSL2) y 3 Chromium
  // más el stack hacen swap. PW_WORKERS permite ajustarlo.
  workers: Number(process.env.PW_WORKERS) || (CI ? 3 : 2),
  reporter: [['list'], ['html', { open: 'never', outputFolder: 'playwright-report' }]],
  use: {
    baseURL: process.env.BASE_URL ?? 'http://localhost:8080',
    locale: 'es-AR',
    timezoneId: 'America/Argentina/Buenos_Aires',
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
  },
  projects: [
    { name: 'escritorio', use: { ...devices['Desktop Chrome'] }, testIgnore: /responsive\.spec\.ts/ },
    { name: 'celular', use: { ...devices['Pixel 7'] }, testMatch: /responsive\.spec\.ts/ },
  ],
})
