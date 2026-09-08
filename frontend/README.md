# Frontend de Kaizu (Next.js)

Puesta en marcha y comandos: [README de la raíz](../README.md).

```bash
npm run dev           # desarrollo en http://localhost:3000
npm run lint          # ESLint
npm run format        # Prettier
npm run typecheck     # tipos de rutas + tsc
npm run build         # build de producción
npm test              # Vitest (servidor + componentes)
npm run test:e2e      # Playwright: compila y arranca lo que necesita
```

La primera vez que se corran los de navegador hace falta bajarlo:
`npx playwright install chromium`.

- `src/app/` — rutas (App Router), agrupadas en `(app)` para lo que exige sesión y `(auth)` para las
  pantallas de acceso.
- `src/proxy.ts` — corre antes de cada navegación: renueva el token, aparta a quien no debe estar
  donde está y firma cada respuesta con su política de contenido.
- `src/components/` — componentes compartidos.
- `src/lib/api.ts` — cliente de la API. Las reglas del juego y los límites de media se piden al
  backend, no se duplican aquí.
- `tests/servidor/` — lo que corre en Node: el proxy, la sesión en cookies, el cliente de la API, el
  acceso a datos y las Server Actions.
- `tests/componentes/` — lo que corre en jsdom.
- `tests/e2e/` — Playwright, contra el build de producción y un backend de mentira
  (`api-de-mentira.mjs`). El porqué de la separación está en
  [ADR-039](../ARCHITECTURE.md#adr-039--la-suite-del-frontend-dos-entornos-en-vitest-y-un-navegador-de-verdad-para-lo-que-solo-se-ve-ahí).

`NEXT_PUBLIC_API_URL` se incrusta en el bundle en tiempo de build: nunca metas secretos en variables
`NEXT_PUBLIC_*`.
