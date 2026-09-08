/**
 * Los tests de navegador (Fase 9, ADR-039).
 *
 * Están aparte de Vitest porque prueban otra cosa. Lo que se comprueba aquí no es que un
 * componente pinte lo que debe —eso ya lo hace jsdom, y más rápido— sino lo que solo un
 * navegador de verdad puede decir: que la política de contenido deja ejecutar los scripts
 * de Next en lugar de dejar la pantalla en blanco, y que el vaivén de cookies entre el
 * proxy, las Server Actions y el navegador cierra el círculo.
 *
 * Corren contra el build de producción y no contra `next dev`, que es lo único que tiene
 * sentido: en desarrollo la política lleva `unsafe-eval` y no tiene `strict-dynamic`
 * apretando, así que una CSP rota en producción pasaría el test sin enterarse.
 */

import { defineConfig, devices } from "@playwright/test";

const PUERTO_WEB = 3100;
const PUERTO_API = 8099;
const API = `http://127.0.0.1:${PUERTO_API}`;

export default defineConfig({
  testDir: "./tests/e2e",
  fullyParallel: true,
  // En CI un `test.only` olvidado dejaría pasar una suite que no se ha ejecutado entera.
  forbidOnly: Boolean(process.env.CI),
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [["github"], ["list"]] : [["list"]],

  use: {
    baseURL: `http://127.0.0.1:${PUERTO_WEB}`,
    trace: "on-first-retry",
  },

  // Un solo navegador: lo que se prueba aquí es la aplicación y la política de contenido,
  // no las diferencias entre motores. Añadir dos más triplicaría el tiempo de CI para
  // volver a comprobar lo mismo.
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],

  webServer: [
    {
      command: "node tests/e2e/api-de-mentira.mjs",
      url: `${API}/api/v1/auth/metodos`,
      reuseExistingServer: !process.env.CI,
    },
    {
      // `next start`, no `next dev`: ver la cabecera de este fichero.
      command: `npm run build && npm run start -- --port ${PUERTO_WEB}`,
      url: `http://127.0.0.1:${PUERTO_WEB}/entrar`,
      reuseExistingServer: !process.env.CI,
      timeout: 240_000,
      env: {
        NEXT_PUBLIC_API_URL: API,
        // Se declara a propósito: con un origen puesto, la política se cierra a él, que
        // es como se desplegará. Sin declararlo, el test pasaría con la política abierta
        // a cualquier `https:` y no diría nada del caso que importa.
        NEXT_PUBLIC_MEDIA_ORIGIN: "https://media.ejemplo.test",
      },
    },
  ],
});
