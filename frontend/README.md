# Frontend de Kaizu (Next.js)

Puesta en marcha y comandos: [README de la raíz](../README.md).

```bash
npm run dev           # desarrollo en http://localhost:3000
npm run lint          # ESLint
npm run format        # Prettier
npm run typecheck     # tipos de rutas + tsc
npm run build         # build de producción
```

- `src/app/` — rutas (App Router). La portada actual es la pantalla de diagnóstico de la Fase 0;
  la sustituye el dashboard real en la Fase 1.
- `src/components/` — componentes compartidos.
- `src/lib/api.ts` — cliente de la API. Las reglas del juego y los límites de media se piden al
  backend, no se duplican aquí.

`NEXT_PUBLIC_API_URL` se incrusta en el bundle en tiempo de build: nunca metas secretos en variables
`NEXT_PUBLIC_*`.
