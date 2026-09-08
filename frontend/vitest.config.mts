/**
 * Configuración de la suite del frontend (Fase 9, ADR-039).
 *
 * Dos proyectos y no uno: los módulos que solo corren en el servidor —el proxy, el
 * cliente de la API, la sesión en cookies— se prueban en Node, y los componentes en
 * jsdom. Meterlo todo en jsdom haría pasar tests de código de servidor contra un
 * `fetch` y unos `Headers` que no son los que ese código encuentra en producción.
 *
 * Los tests de navegador de verdad no están aquí: viven en `tests/e2e` con Playwright,
 * porque lo que verifican —que la CSP deja ejecutar los scripts de Next— exige un
 * navegador que aplique la política, y jsdom no aplica ninguna.
 */

import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  resolve: {
    // Los mismos alias `@/*` que usa el código de producción, leídos del tsconfig.
    tsconfigPaths: true,
    alias: {
      // `server-only` es un centinela: importarlo fuera de un entorno de servidor de Next
      // lanza a propósito. Fuera de Next no hay tal entorno, así que se sustituye por un
      // módulo vacío. Lo que el paquete protege —que este código no acabe en el bundle
      // del navegador— lo sigue comprobando el build, que es donde importa.
      "server-only": new URL("./tests/sin-servidor.ts", import.meta.url).pathname,
    },
  },
  test: {
    projects: [
      {
        extends: true,
        test: {
          name: "servidor",
          environment: "node",
          include: ["tests/servidor/**/*.test.ts"],
        },
      },
      {
        extends: true,
        test: {
          name: "componentes",
          environment: "jsdom",
          include: ["tests/componentes/**/*.test.tsx"],
          setupFiles: ["./tests/setup.ts"],
        },
      },
    ],
  },
});
