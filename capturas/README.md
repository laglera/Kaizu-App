# Capturas de las pantallas de Kaizu

Generadas el 9 de diciembre de 2026, con el sistema visual de papel, tinta e índigo
([ADR-047](../ARCHITECTURE.md#adr-047--papel-tinta-y-un-solo-color-en-lugar-de-cristal-sobre-una-escena)),
contra el build de producción y la API de mentira de los e2e (`frontend/tests/e2e/api-de-mentira.mjs`):
con una sola pantalla con sesión, esa API sirve todo lo que el panel pide. Por eso la cuenta es
Ana, el día es el 8 de septiembre de 2026, el historial son tres días y la agenda dos tareas.

Dos juegos completos, misma numeración en los dos:

- `escritorio/` — 1440 × 900, densidad 2×, página entera.
- `movil/` — 390 × 844, densidad 2×, página entera.

| Captura | Qué es |
|---|---|
| `01-entrar` | `/entrar`: en escritorio, partida en dos con el bloque índigo a la izquierda |
| `05-crear-cuenta` | `/crear-cuenta` |
| `06-recuperar-password` | `/recuperar-password` |
| `07-panel` | `/dashboard`: el año, las tareas de hoy y el mes |
| `08-panel-tarea-abierta` | La tarea de nota abierta para darla por hecha, y el formulario de añadir tarea |
| `09-panel-cuenta` | El desplegable de la cuenta con el borrado abierto (solo la ventana, no la página entera) |
| `10-no-encontrada` | El 404, con sesión |
| `11-sin-conexion` | `/offline.html`, la pantalla del service worker cuando no hay red |
| `12-panel-dia-elegido` | El 10 de septiembre elegido en el calendario: su tarea agendada y el formulario para agendar más (ADR-045) |
