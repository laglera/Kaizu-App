# Kaizu

App de hábitos gamificada: evidencia real por cada hábito, progresión con riesgo (XP, niveles, HP,
racha) y comunidad como motor de compromiso. Sin dinero ni apuestas de por medio.

- [PROJECT.md](PROJECT.md) — visión, alcance y fases.
- [DECISIONS.md](DECISIONS.md) — balance del juego y correcciones de producto.
- [ARCHITECTURE.md](ARCHITECTURE.md) — decisiones técnicas y su porqué.
- [DEPLOY.md](DEPLOY.md) — runbook de puesta en producción.
- [MOVIL.md](MOVIL.md) — la app en el móvil y el camino a las tiendas.

**Estado**: Fase 8 cerrada. El MVP (Fase 2) funciona de punta a punta —registrar el hábito con
evidencia, ganar XP, subir de nivel, fallar y perder vida, bloquearse y recuperarse—, encima está
la capa social de la Fase 3, la app se adapta y se conecta con la Fase 4, hay una forma de pagarla
en la Fase 5, en la 6 se instala en el móvil, en la 7 se entra con Google y en la 8 se puede abrir
al público sin imprudencia. La regla de la
suscripción cabe en una línea: **premium no compra ventaja de juego**. Ni XP, ni HP, ni racha, ni puesto en la liga. Se vende
mirar tu propia historia más atrás, el color de la interfaz y un distintivo — y lo que **no** se
vende se enseña con su motivo, en la misma pantalla
([ADR-029](ARCHITECTURE.md#adr-029--premium-no-compra-ventaja-de-juego)).

**No hay app nativa, y es una decisión**
([ADR-033](ARCHITECTURE.md#adr-033--la-app-móvil-es-la-web-instalada-no-una-segunda-base-de-código)):
la app es esta misma web instalada desde el navegador, a pantalla completa, con la cámara y con
avisos. La de Google Play será esa web envuelta, cuando haya dominio y cuenta
([MOVIL.md](MOVIL.md)).

**Lo que bloquea todo lo demás es el despliegue**, pendiente desde la Fase 2 por no contratar
hosting: sin él no hay usuarios, sin usuarios no hay precio que fijar (Fase 5) ni tienda a la que
subir nada (Fase 6). Lo que la Fase 8 cambia es que ya no falta nada *dentro* del repositorio para
que abrirlo no sea imprudente: hay límite de peticiones donde se entra sin credenciales, hay
cabeceras de seguridad en las dos mitades, y borrarse la cuenta ya no exige inventarse una
contraseña a quien entró con Google.

### Qué hace la app hoy

| Bloque | Qué incluye |
|---|---|
| Cuenta | Registro, sesión con rotación de refresh, verificación de correo, recuperación de contraseña, borrado en cascada real — confirmado con la contraseña o, si no hay ninguna, con Google ([ADR-038](ARCHITECTURE.md#adr-038--borrar-la-cuenta-se-confirma-con-la-credencial-que-esa-cuenta-tenga)) |
| Entrar con Google | Identidad y nada más: no se guarda ninguna credencial de Google. Vincular y desvincular desde el perfil, y ponerse la primera contraseña. Inerte sin credenciales ([ADR-035](ARCHITECTURE.md#adr-035--entrar-con-google-solo-identidad-y-la-cuenta-sigue-siendo-de-kaizu)) |
| Hábitos | Catálogo de 49 predefinidos y hábitos propios, de 3 a 5 activos, cooldown de 7 días, archivado en vez de borrado |
| Día a día | Completar con foto, vídeo o texto; métrica y objetivo opcionales; un solo hábito puede marcarse sin prueba, a mitad de XP; deshacer lo de hoy |
| Juego | HP con daño normalizado, XP con multiplicador de dificultad y bonus de racha, 50 niveles en 5 ligas, bloqueo a 0 de vida y recuperación en 24 h |
| Cierre de día | Worker propio, por zona horaria, corte a las 04:00 locales, idempotente y con recuperación de atrasos |
| Compañero | Invitación por enlace, su día y su evidencia, aplauso, avisos |
| Válvulas | Escudo de racha comprable con monedas, modo descanso de 7 días al año |
| Integridad | Huella perceptual de cada foto, cola de revisión, reporte, panel de moderación y suspensión |
| Comunidad | Clanes de 3 a 6, validación por pares opcional, ligas semanales, retos, insignias, tablón y avisos push |
| Se adapta | Propuestas de ajuste del listón según tus últimos 21 días: tú decides si se aplican |
| Conectada | Strava opcional: las carreras que ya registras dan por hechos tus hábitos de ejercicio |
| Analítica | Tendencia por semanas, calendario, qué día se te cae y hábito a hábito, contra el periodo anterior |
| Catálogo abierto | La comunidad propone hábitos y los vota: el voto ordena la cola, aprobar es humano |
| Datos | Boleta de 30 días, exportación en JSON y CSV, versión imprimible para PDF, retención de 90 días |
| Premium | Analítica de 90 días y de un año, cuatro temas de color y un distintivo. Nada que toque el juego. Pago con Stripe, cancelación en dos clics dentro de la app |
| En el móvil | Se instala desde el navegador y se abre como una app: pantalla completa, cámara, avisos push y una pantalla propia para cuando no hay red |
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

**Para entrar en el panel de moderación**, concédete el permiso —no hay endpoint que lo haga, a
propósito ([ADR-018](ARCHITECTURE.md#adr-018--el-permiso-de-moderación-se-concede-desde-la-base-de-datos)):

```bash
make admin email=tu@correo
```

**Las notificaciones push necesitan claves** y sin ellas quedan inertes, como Sentry sin DSN. Para
probarlas en local:

```bash
make push-keys   # imprime el par VAPID; pégalo en tu .env y reinicia la API
```

Después, el botón de activar avisos aparece en la pantalla de avisos. En Chrome y Firefox funciona
en `localhost`; en Safari hay que añadir la aplicación a la pantalla de inicio primero.

**Las integraciones y la verificación con IA vienen apagadas.** Las dos son opcionales y la app
funciona igual sin ellas:

```bash
make integration-key   # imprime INTEGRATIONS_SECRET_KEY; pégala en tu .env
```

Con esa clave y un `STRAVA_CLIENT_ID`/`STRAVA_CLIENT_SECRET` de
[una aplicación de Strava](https://www.strava.com/settings/api), la pantalla **Conexiones** deja
enlazar la cuenta y el worker trae las actividades cada hora. La verificación de plausibilidad de
la evidencia se enciende con `PLAUSIBILITY_BACKEND=claude` y `ANTHROPIC_API_KEY`, y solo mira las
fotos de quien lo haya consentido expresamente desde su perfil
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
| `make integration-key` | Genera la clave que cifra los tokens de las integraciones |
| `make lockfile` | Regenera `package-lock.json` dentro de Linux (ver abajo) |
| `make premium email=…` | Concede premium a una cuenta, para desarrollar sin claves de Stripe |

## Variables de entorno

`.env` en la raíz (lo consume el backend) y `frontend/.env.local` (solo `NEXT_PUBLIC_*`). Ambos se
crean desde sus `.example` con `make setup` y **no se versionan**.

Para producción, como mínimo: `JWT_SECRET_KEY` generada de verdad
(`python -c "import secrets; print(secrets.token_urlsafe(48))"`), `DATABASE_URL` del proveedor,
credenciales del bucket **en región UE** y `ENV=production`.

## Estructura

```
backend/    FastAPI · SQLModel · Alembic · worker (APScheduler)
            app/integrations/ y app/billing/ son lo único que habla con una API de terceros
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
