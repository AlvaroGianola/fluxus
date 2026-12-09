import '@testing-library/jest-dom/vitest'
import { afterEach } from 'vitest'
import { olvidarConfigPublica } from './api/client.ts'

// Fase 9: la configuración pública se guarda por carga de página; cada test empieza de cero.
afterEach(() => olvidarConfigPublica())
