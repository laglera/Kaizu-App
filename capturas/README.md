# Capturas de las pantallas de Kaizu

Generadas el 12 de septiembre de 2026 contra la pila local real (Postgres + API en `:8010` +
`next dev` en `:3000`) con la cuenta de desarrollo `dev`, **no** contra la API de mentira de los
e2e: esa solo sirve rutas fijas y la mitad de las pantallas habría caído en su estado de error.

Dos juegos completos, misma numeración en los dos:

- `escritorio/` — 1440 × 900, densidad 2×, página entera.
- `movil/` — 390 × 844, densidad 2×, página entera (el tamaño de un iPhone moderno, que es como
  se usa la app instalada).

La cuenta tenía premium y permiso de moderación, para que `29-premium`, `24-jurado` y
`33-moderacion` enseñen su contenido y no su puerta cerrada.

## Sin sesión

| Captura | Ruta |
|---|---|
| `02-entrar` | `/entrar` |
| `03-crear-cuenta` | `/crear-cuenta` |
| `04-crear-cuenta-google` | `/crear-cuenta/google` — **no es la pantalla**: sin credenciales de Google no hay registro en curso y el proxy manda a `/entrar?google_error=registro_caducado`, que es lo que se ve |
| `05-recuperar-password` | `/recuperar-password` |
| `06-restablecer-password` | `/restablecer-password` con un token válido emitido a mano |
| `07-verificar-email` | `/verificar-email` con un token válido (se consume al pintarse) |
| `08-boleta-publica` | `/b/<slug>` — la boleta compartida, tal y como la ve quien recibe el enlace |
| `36-sin-conexion` | `/offline.html` — la pantalla del service worker cuando no hay red |

## Con sesión

| Captura | Ruta |
|---|---|
| `09-hoy` | `/dashboard` |
| `10-habitos` | `/habitos` |
| `11-habitos-elegir` | `/habitos/elegir` |
| `12-habito-nuevo` | `/habitos/nuevo` |
| `13-habito-editar` | `/habitos/1/editar` |
| `14-analitica` | `/analitica` |
| `15-boleta` | `/boleta` |
| `16-boleta-imprimir` | `/boleta/imprimir` |
| `17-catalogo` | `/catalogo` |
| `18-clan` | `/clan` |
| `19-clan-invitacion` | `/clan/invitacion/<codigo>` |
| `20-companero` | `/companero` |
| `21-companero-invitacion` | `/companero/invitacion/<codigo>` |
| `22-conexiones` | `/conexiones` |
| `23-conexiones-strava` | `/conexiones/strava` |
| `24-jurado` | `/jurado` |
| `25-liga` | `/liga` |
| `26-logros` | `/logros` |
| `27-notificaciones` | `/notificaciones` |
| `28-perfil` | `/perfil` |
| `29-premium` | `/premium` |
| `30-retos` | `/retos` |
| `31-retos-invitacion` | `/retos/invitacion/<codigo>` |
| `32-tienda` | `/tienda` |
| `33-moderacion` | `/admin` |
| `34-cuenta-bloqueada` | `/bloqueado` — solo se alcanza con la cuenta a 0 de vida, así que se bloqueó para la captura y se restauró después |
| `35-no-encontrada` | 404 — sin sesión el proxy manda a `/entrar`, así que se captura con sesión |

## Lo que no aparece, y por qué

- **No hay pantalla de inicio.** `/` no tiene contenido propio: `proxy.ts` la redirige a
  `/dashboard` o a `/entrar` antes de llegar a la página.
- **La mitad de las pantallas tiene estados que no son una ruta**: el formulario de completar un
  hábito con foto, los diálogos de confirmación, los avisos de error. Aquí está el estado con el
  que carga cada ruta, no cada estado de cada pantalla.
- **Los datos son los de la cuenta de desarrollo**: 3 hábitos, nivel 1, sin racha y con poco
  historial. Las pantallas de analítica y liga se ven, por tanto, casi vacías por dentro.
