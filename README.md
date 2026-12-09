# Kaizu

App de hábitos y agenda: tareas de cada día que se demuestran con evidencia real, tareas sueltas
para un día concreto, y un panel con el año y el mes de un vistazo. No es un juego: sin puntos,
niveles, vida ni rachas ([ADR-046](ARCHITECTURE.md#adr-046--fuera-el-juego-sin-vida-xp-niveles-rachas-ligas-retos-ni-insignias)).
Sin dinero de por medio.

- [PROJECT.md](PROJECT.md) — visión, alcance y fases.
- [DECISIONS.md](DECISIONS.md) — correcciones de producto (y el balance del juego que hubo).
- [ARCHITECTURE.md](ARCHITECTURE.md) — decisiones técnicas y su porqué.
- [DEPLOY.md](DEPLOY.md) — runbook de puesta en producción.
- [MOVIL.md](MOVIL.md) — la app en el móvil y el camino a las tiendas.

**Estado**: Fase 8 cerrada, y desde octubre de 2026 simplificada a una pantalla y sin juego. Se
registra el hábito con evidencia, el día se cierra y queda en el historial, y se agendan tareas
sueltas; en la 6 se instala en el móvil, en la 7 se entra con Google y en la 8 se puede abrir al
público sin imprudencia.

**No se cobra nada, y ya no hay por dónde hacerlo.** La suscripción de la Fase 5 —con su
pasarela, sus temas de color y su analítica larga— se ha retirado entera: no hay precio, ni
pantalla de pago, ni nada que se desbloquee pagando. Lo que la app hace, lo hace para todo el
mundo.

**No hay app nativa, y es una decisión**
([ADR-033](ARCHITECTURE.md#adr-033--la-app-móvil-es-la-web-instalada-no-una-segunda-base-de-código)):
la app es esta misma web instalada desde el navegador, a pantalla completa, con la cámara y con
avisos. La de Google Play será esa web envuelta, cuando haya dominio y cuenta
([MOVIL.md](MOVIL.md)).

**Lo que bloquea todo lo demás es el despliegue**, pendiente desde la Fase 2 por no contratar
hosting: sin él no hay usuarios, y sin usuarios no hay tienda a la que subir nada (Fase 6). Lo que la Fase 8 cambia es que ya no falta nada *dentro* del repositorio para
que abrirlo no sea imprudente: hay límite de peticiones donde se entra sin credenciales, hay
cabeceras de seguridad en las dos mitades, y borrarse la cuenta ya no exige inventarse una
contraseña a quien entró con Google.

### Qué se ve

**Una pantalla**
([ADR-044](ARCHITECTURE.md#adr-044--una-sola-pantalla-con-sesión-y-todo-en-cristal-sobre-una-escena)).
Desde el 3 de octubre de 2026 la web con sesión es solo el panel: a la izquierda la fecha y
las tareas de hoy; a la derecha el último año, como el resumen de contribuciones de GitHub, y
debajo el calendario del mes. Desde el 9 de diciembre, en tarjetas blancas sobre un fondo de
papel, con tinta para el texto y un solo color, el índigo, para lo hecho
([ADR-047](ARCHITECTURE.md#adr-047--papel-tinta-y-un-solo-color-en-lugar-de-cristal-sobre-una-escena)).
Las capturas están en [`capturas/`](capturas/).

| Pieza | Qué incluye |
|---|---|
| Acceso | Entrar, crear cuenta, recuperar la contraseña, verificar el correo y entrar con Google |
| Tareas de hoy | Marcarlas (con un toque, una nota, una foto o un vídeo), deshacer, añadir una nueva —nombre y cómo se demuestra—, que cuenta desde mañana |
| Resumen anual | 53 semanas de días pintados según lo hecho, con días completos, tareas hechas y cumplimiento |
| Calendario | El mes, navegable un año hacia atrás, con lo que se hizo cada día. Tocar un día lo abre al lado |
| Agenda | Tareas sueltas para un día concreto: se agendan desde el día elegido, se tachan y se quitan. No entran en el historial del día ([ADR-045](ARCHITECTURE.md#adr-045--agenda-por-días-tareas-sueltas-con-fecha-fuera-del-juego)) |
| Cuenta | Un desplegable: consentimiento de evidencia, descargar los datos, borrar la cuenta (con contraseña o con Google, [ADR-038](ARCHITECTURE.md#adr-038--borrar-la-cuenta-se-confirma-con-la-credencial-que-esa-cuenta-tenga)) y salir |
| En el móvil | Se instala desde el navegador y se abre como una app, con su pantalla para cuando no hay red |

### Qué hace el backend

Más de lo que se ve. Lo que no tiene pantalla sigue vivo y probado, a la espera de que se le
vuelva a dar una:

| Bloque | Qué incluye |
|---|---|
| Cuenta | Sesión con rotación de refresh, borrado en cascada real, vincular y desvincular Google, cambiar o poner contraseña |
| Hábitos | Catálogo de 49 predefinidos, días concretos, métrica y objetivo, dificultad, cooldown de 7 días, archivado en vez de borrado |
| Historial | El cierre de cada día anota cuántas tareas tocaban y cuántas se hicieron, y de ahí salen el resumen anual y el calendario |
| Cierre de día | Worker propio, por zona horaria, corte a las 04:00 locales, idempotente y con recuperación de atrasos |
| Social | Compañero, clanes de 3 a 6 con tablón y avisos push |
| Integridad | Huella perceptual de cada foto, cola de revisión, reporte, moderación y suspensión |
| Datos | Boleta, analítica, exportación en JSON y CSV, retención de 90 días |
| Aguanta abierta | Límite de peticiones donde se entra sin credenciales, cabeceras de seguridad y una política de contenido con nonce en cada respuesta ([ADR-036](ARCHITECTURE.md#adr-036--el-límite-de-peticiones-se-cuenta-en-memoria-por-ip-y-solo-por-correo-donde-el-daño-es-el-correo), [ADR-037](ARCHITECTURE.md#adr-037--las-cabeceras-de-seguridad-y-una-csp-con-nonce-que-se-genera-en-el-proxy)) |

---

## Requisitos

| Herramienta | Versión | Para qué |
|---|---|---|
| [Docker](https://docs.docker.com/get-docker/) | 24+ | Postgres y almacenamiento local |
| [uv](https://docs.astral.sh/uv/) | 0.5+ | Entorno de Python del backend |
| Node.js | 22+ | Frontend |
| Python | 3.12 | Lo instala `uv` si no lo tienes |

## Puesta en marcha

```bash
git clone <este-repo> && cd Kaizu-App

make setup     # .env, entorno de Python y node_modules
make up        # Postgres + almacenamiento local (MinIO)
make migrate   # crea el esquema
make seed      # siembra el catálogo de hábitos predefinidos
make dev-user  # cuenta de desarrollo lista para entrar
```

Después:

```bash
make dev       # API + frontend juntos (Ctrl-C para los dos)
make worker    # tareas programadas, en otra terminal
```

`make dev` es lo que evita el olvido de siempre: arrancar la web sin la API y encontrarse un
formulario de acceso que no deja entrar. Si prefieres una terminal por proceso, `make api` y
`make web` siguen ahí.

En http://localhost:3000 puedes crear una cuenta, elegir hábitos, completarlos con evidencia y ver
cómo se mueven la vida, el XP y la racha. Para saltarte el registro, el botón **«Entrar como dev»**
de la pantalla de acceso —solo en desarrollo— usa la cuenta que crea `make dev-user`
(`dev` / `kaizu-dev-1234`), que ya viene con el correo verificado y tres hábitos, uno de cada tipo
de evidencia.

**El cierre de día no espera a las 04:00 para probarlo.** Es una función normal, así que se puede
llamar a mano:

```bash
cd backend && .venv/bin/python -c "
from datetime import date, timedelta
from sqlmodel import Session, select
from app.db.session import engine
from app.models.user import User
from app.services import dayclose

with Session(engine) as s:
    user = s.exec(select(User)).first()
    print(dayclose.cerrar_dia(s, user, date.today()))
"
```

**Para moderar** —desde la API; el panel de moderación ya no tiene pantalla (ADR-044)—,
concédete el permiso: no hay endpoint que lo haga, a
propósito ([ADR-018](ARCHITECTURE.md#adr-018--el-permiso-de-moderación-se-concede-desde-la-base-de-datos)):

```bash
make admin email=tu@correo
```

**Las notificaciones push necesitan claves** y sin ellas quedan inertes, como Sentry sin DSN. Para
probarlas en local:

```bash
make push-keys   # imprime el par VAPID; pégalo en tu .env y reinicia la API
```

El backend está listo para mandarlos, pero la pantalla de avisos desde la que se activaban se
retiró con el resto (ADR-044): hasta que vuelva, no hay botón para suscribirse.

**La verificación con IA viene apagada.** Es opcional y la app funciona igual sin ella: se
enciende con `PLAUSIBILITY_BACKEND=claude` y `ANTHROPIC_API_KEY`, y solo mira las fotos de
quien lo haya consentido expresamente (un consentimiento que hoy solo se puede dar por la API)
([ADR-026](ARCHITECTURE.md#adr-026--la-ia-juzga-plausibilidad-no-identidad-y-nunca-decide-sola)).

**El correo no sale a ningún sitio en local**: con `EMAIL_BACKEND=console`, los mensajes de
confirmación y de recuperación de contraseña se imprimen en la terminal de `make api`. Copia el
enlace de ahí.

> Si ya tienes un Postgres escuchando en el 5432, cambia `POSTGRES_PORT` en tu `.env` (p. ej. 5433).

### Todo en Docker

```bash
make stack     # db + almacenamiento + api + worker; migra al arrancar
```

El frontend se sigue arrancando aparte con `make web`.

## Comandos

`make help` los lista todos. Los de uso diario:

| Comando | Qué hace |
|---|---|
| `make dev` | API y frontend juntos, con Postgres y MinIO detrás |
| `make check` | Todo lo que exige CI menos el navegador: lint, tipos y tests |
| `make test` | Tests de backend y frontend (`test-back` / `test-front` para uno solo) |
| `make e2e` | Tests de navegador del frontend (compila en modo producción; tarda más) |
| `make cov` | Tests del backend con informe de cobertura |
| `make format` | Formatea backend (Ruff) y frontend (Prettier) |
| `make migration m="mensaje"` | Autogenera una migración |
| `make reset-db` | Borra la base de datos, la recrea y la siembra |
| `make seed` | Siembra el catálogo de hábitos (idempotente) |
| `make admin email=…` | Concede el permiso de moderación a una cuenta |
| `make backup` / `make restore-test` | Volcado y prueba de restauración |
| `make dev-user` | Crea la cuenta de desarrollo (idempotente) |
| `make push-keys` | Genera el par de claves VAPID para el push |
| `make lockfile` | Regenera `package-lock.json` dentro de Linux (ver abajo) |

## Variables de entorno

`.env` en la raíz (lo consume el backend) y `frontend/.env.local` (solo `NEXT_PUBLIC_*`). Ambos se
crean desde sus `.example` con `make setup` y **no se versionan**.

Para producción, como mínimo: `JWT_SECRET_KEY` generada de verdad
(`python -c "import secrets; print(secrets.token_urlsafe(48))"`), `DATABASE_URL` del proveedor,
credenciales del bucket **en región UE** y `ENV=production`.

## Estructura

```
backend/    FastAPI · SQLModel · Alembic · worker (APScheduler)
            app/identity/ y app/storage/ son lo que habla con una API de terceros
frontend/   Next.js (App Router) · TypeScript · Tailwind
            public/ lleva el service worker, los iconos y la pantalla sin conexión
scripts/    simulación de balance, backup y prueba de restauración
```

### El lockfile del frontend se regenera en Linux

`npm install` en macOS descarta del `package-lock.json` las dependencias opcionales de los
paquetes wasm de sharp y Tailwind (`@emnapi/*`), que en Linux sí hacen falta. El resultado
es un lockfile que funciona en el portátil y que `npm ci` rechaza en CI con
`Missing: @emnapi/runtime from lock file`.

Si añades o actualizas una dependencia del frontend desde macOS, regenera el lockfile con
**`make lockfile`**, que lo hace dentro de un contenedor Linux, y súbelo con el cambio. El
que produce ese contenedor vale en las dos plataformas; el que produce macOS, solo en una.

### Cómo funciona la sesión en el frontend

Los tokens viven en cookies `httpOnly` y **nunca llegan al JavaScript del navegador**: el frontend
habla con la API desde Server Components y Server Actions. `src/proxy.ts` corre antes de cada
navegación, renueva el access token caducado con el refresh y decide quién puede ver qué. El detalle
está en [ADR-010](ARCHITECTURE.md#adr-010--sesión-en-cookies-httponly-gestionada-en-el-servidor).

### Por dónde entra la evidencia

El fichero va navegador → servidor de Next → API → bucket, y no directo al bucket con una URL
firmada. El motivo son tres cosas que solo se pueden hacer con el fichero delante y antes de
guardarlo: calcular la huella perceptual, **borrar el EXIF** —donde el móvil escribe las coordenadas
GPS— y comprobar la duración del vídeo.
Está razonado en [ADR-015](ARCHITECTURE.md#adr-015--la-evidencia-se-sube-a-través-de-la-api-no-directa-al-bucket).

El detalle de cada capa y el porqué de cada elección están en [ARCHITECTURE.md](ARCHITECTURE.md).
Lo que queda por hacer, ordenado por lo que cuesta no hacerlo, en [PENDIENTES.md](PENDIENTES.md).

## Cómo se trabaja aquí

- Una rama y un PR por unidad de trabajo; el CI (lint, tipos, tests, migraciones reversibles y build
  de la imagen) debe estar en verde para mezclar.
- La lógica de HP, XP y racha es pura y determinista (`backend/app/core/scoring.py`): se prueba con
  tests unitarios, incluidos los casos de cambio de zona horaria, día parcialmente cumplido y worker
  ejecutado dos veces. Si un cambio de cifras de balance no rompe ningún test, es que esa cifra no
  significaba nada.
- El frontend se prueba en dos entornos y un navegador (`frontend/tests/`, [ADR-039](ARCHITECTURE.md#adr-039--la-suite-del-frontend-dos-entornos-en-vitest-y-un-navegador-de-verdad-para-lo-que-solo-se-ve-ahí)):
  Node para lo que corre en el servidor, jsdom para los componentes y Playwright contra el build de
  producción para lo que solo se ve en un navegador —que la política de contenido deja ejecutar los
  scripts de Next y no lo inyectado—. Los tests de navegador levantan un backend de mentira: no hace
  falta tener la API ni la base de datos en marcha.
- Los valores de balance viven en `backend/app/core/game.py`, nunca incrustados en la lógica.
  Simulación reproducible: `python3 scripts/balance_sim.py`.
- Toda decisión de arquitectura relevante se anota como ADR en [ARCHITECTURE.md](ARCHITECTURE.md).
