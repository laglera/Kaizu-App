# ARCHITECTURE.md — Kaizu

> Decisiones de arquitectura tomadas y su porqué. [PROJECT.md](PROJECT.md) es la visión,
> [DECISIONS.md](DECISIONS.md) el balance y las correcciones de producto, y este documento
> el registro técnico: qué se eligió, contra qué, y qué haría falta para cambiarlo.
>
> **Estado**: Fase 1 cerrada · **Última revisión**: 2026-08-27

---

## Mapa del sistema

```
                  ┌──────────────────┐
   navegador ───▶ │  Next.js (web)   │
                  └────────┬─────────┘
                           │ HTTPS · JSON
                  ┌────────▼─────────┐        ┌──────────────────┐
                  │  FastAPI (api)   │───────▶│  PostgreSQL      │
                  └────────┬─────────┘        └────────▲─────────┘
                           │ URLs firmadas             │
                  ┌────────▼─────────┐        ┌────────┴─────────┐
                  │  S3/R2 evidencia │        │ Worker (cierre   │
                  │  (bucket UE)     │        │ de día, jobs)    │
                  └──────────────────┘        └──────────────────┘
```

El worker escribe en la misma base de datos que la API pero es un proceso aparte
(ver [ADR-004](#adr-004--scheduler-propio-en-proceso-separado)).

---

## Estructura del repositorio

```
Kaizu-App/
├── backend/          FastAPI, SQLModel, Alembic, worker
│   ├── app/core/     configuración, logging, seguridad, tiempo local, balance
│   ├── app/models/   tablas
│   ├── app/api/      dependencias de FastAPI (usuario autenticado / verificado)
│   ├── app/routers/  endpoints
│   ├── app/services/ lógica de negocio: identidad, perfil, hábitos (HP/XP/racha en Fase 2)
│   ├── app/storage/  evidencia en S3/R2
│   ├── app/analytics/eventos de producto
│   ├── app/worker/   scheduler y jobs
│   └── tests/
├── frontend/         Next.js (App Router), TypeScript, Tailwind
│   ├── src/lib/      cliente de la API, sesión, acceso a datos, Server Actions
│   └── src/proxy.ts  renovación de sesión y guardas de ruta
├── scripts/          simulación de balance, backup y prueba de restauración
├── .github/workflows/ CI
└── docker-compose.yml  Postgres + MinIO + api + worker
```

---

## ADR-001 · Monorepo

**Decisión**: un solo repositorio con `backend/` y `frontend/`.

Cierra la decisión abierta de PROJECT.md §9. Alternativa descartada: dos repos separados.

**Por qué**: los cambios de la Fase 1 y la Fase 2 cruzan la frontera constantemente —un campo nuevo
en `Habit` toca modelo, schema, endpoint y formulario a la vez—. Con dos repos cada uno de esos
cambios son dos PRs que hay que mezclar en orden, y una ventana en la que producción tiene un lado
desplegado y el otro no. Con un desarrollador, la coordinación entre repos es coste puro.

**Coste asumido**: el CI construye ambos lados en cada PR. Se mitiga con jobs separados y caché;
si crece, se filtra por rutas modificadas.

**Cuándo revisarlo**: si la Fase 6 trae una app móvil nativa, el cliente móvil sí puede vivir aparte
—su ciclo de release lo marcan las tiendas, no este repo—.

---

## ADR-002 · Autenticación: JWT propio

**Decisión**: autenticación propia con JWT (access de 30 min + refresh de 30 días), `bcrypt` para las
contraseñas. Los endpoints llegan en Fase 1; la Fase 0 deja las primitivas y sus tests.

Cierra la decisión abierta de PROJECT.md §9. Alternativas descartadas: Clerk, Auth0.

**Por qué**:
- El usuario es el centro del modelo de datos (HP, racha, zona horaria, clan, compañero). Con un
  proveedor externo el usuario vive en dos sitios y hay que sincronizarlos con webhooks; cada estado
  del juego que se toca en un webhook es un punto de fallo nuevo.
- El coste por usuario activo de los proveedores gestionados escala mal en un producto gratuito cuya
  monetización no llega hasta la Fase 5.
- **RGPD**: delegar la autenticación mete los datos de usuario en un tercero, con su propio DPA y su
  propia región. Con evidencia que puede ser dato de salud (art. 9), cuantos menos encargados de
  tratamiento, mejor.
- La experiencia previa del desarrollador con FastAPI hace que el coste de implementarlo sea bajo.

**Coste asumido**: recuperación de contraseña, verificación de email, rotación de refresh tokens y
OAuth de Google hay que escribirlos. Es trabajo conocido y acotado, todo en Fase 1.

**Bcrypt y el límite de 72 bytes**: `bcrypt` ignora en silencio lo que pase de 72 bytes, de modo que
dos contraseñas distintas con el mismo prefijo validarían igual. `hash_password` lo rechaza
explícitamente en lugar de truncar.

**Cómo quedó implementado en Fase 1** (`app/services/auth.py`):

- **El access token es JWT y el refresh es opaco.** El access se valida sin tocar la base de datos,
  que es lo que lo hace barato en cada request; el refresh se consulta y puede revocarse, que es lo
  que lo hace seguro. Un refresh en JWT seguiría siendo válido tras cerrar sesión.
- **Nada se guarda en claro**: de los refresh y de los tokens de un solo uso se almacena su SHA-256.
  Un backup filtrado o un acceso de soporte no puede convertirse en sesiones ajenas. Se usa SHA-256
  y no bcrypt porque son 256 bits de aleatoriedad —no hay diccionario que los ataque— y la búsqueda
  por igualdad tiene que usar el índice.
- **Rotación con detección de reuso**: cada refresh usado se revoca y emite otro de la misma
  familia. Si vuelve a llegar uno ya revocado, se revoca la familia entera: o lo robaron o el
  cliente reintentó, y no hay forma de distinguirlo desde el servidor. Al legítimo le cuesta un
  login; al ladrón, la sesión.
- **Ninguna respuesta revela si un correo existe**: ni el login, ni el alta con un email repetido,
  ni la petición de recuperación. El login verifica contra un hash de descarte cuando el usuario no
  existe, para que ambos casos tarden lo mismo. Al titular real del correo sí se le avisa por email
  de que alguien intentó registrarse con su dirección — es quien tiene derecho a saberlo.
- **Cambiar o restablecer la contraseña revoca todas las sesiones.** Quien pudo pedir el reset pudo
  ser un atacante con acceso al correo.

---

## ADR-003 · Evidencia en almacenamiento S3-compatible, región UE

**Decisión**: bucket privado S3-compatible con jurisdicción UE. **Cloudflare R2** como opción
preferente por no cobrar salida de datos; AWS S3 (`eu-central-1`) como alternativa. En local,
**MinIO** en Docker Compose.

**Por qué la región se decide ahora**: mover terabytes de vídeo de usuarios activos entre regiones es
una migración, no un ajuste de configuración (DECISIONS.md §6.1).

**Por qué R2**: el patrón de uso es escribir una vez y leer muchas —cada evidencia la ve su autor y,
desde la Fase 2, su compañero—. El egreso es el coste que crece con el uso, y en R2 es cero.

**Reglas que el código hace cumplir** (`backend/app/storage/client.py`):
- se guarda la **clave** del objeto (`evidencia_key`), nunca una URL pública;
- toda lectura pasa por una URL firmada de 5 minutos;
- cifrado en reposo en la subida;
- la clave lleva prefijo por usuario (`evidence/{user_id}/...`) para que el borrado de cuenta pueda
  borrar objetos de verdad, no solo filas;
- validación de tipo y tamaño antes de subir: 10 MB foto, 50 MB vídeo, 30 s de duración.

---

## ADR-004 · Scheduler propio, en proceso separado

**Decisión**: **APScheduler** en un proceso independiente (`python -m app.worker.scheduler`), que
comparte imagen Docker con la API.

**Por qué separado y no embebido en el proceso web**: con más de una réplica de la API, un scheduler
embebido ejecutaría cada job una vez por réplica. En un sistema que resta HP, ejecutar dos veces es
daño doble.

**Diseño del cierre de día** (DECISIONS.md §3, implementado como esqueleto en `app/worker/jobs.py`):
- barrido **horario** de zonas horarias, no un job a medianoche: `timezones_at_cutoff()` devuelve las
  zonas cuya hora local es la de corte;
- **corte a las 04:00 locales**, no a las 00:00: quien registra su lectura a la 01:30 lo vive como
  "anoche";
- **idempotencia** por clave única `(job_name, run_key)` en la tabla `scheduler_run`, con
  `run_key = "{user_id}:{fecha_local}"` en Fase 2;
- `coalesce=True` y `misfire_grace_time`: tras una caída se ejecuta una sola recuperación, no una por
  cada hora perdida.

La tabla `scheduler_run` y sus tests existen desde la Fase 0 precisamente porque la idempotencia es
lo que no se puede añadir después sin reconstruir el histórico.

**Cuándo revisarlo**: en Fase 3, con notificaciones push, migrar a Celery + Redis. Si el hosting
ofrece cron jobs gestionados, evaluarlos antes de mantener un proceso propio.

---

## ADR-005 · PostgreSQL + SQLModel + Alembic

**Decisión**: PostgreSQL 16, SQLModel sobre SQLAlchemy 2, migraciones con Alembic.

**Por qué SQLModel**: los modelos de tabla y los schemas de la API comparten definición de tipos, lo
que evita mantener dos descripciones del mismo dato. Debajo sigue siendo SQLAlchemy, así que nada
impide bajar a su API cuando una consulta lo requiera.

**Convenciones que el CI verifica**:
- todo modelo se importa en `app/db/base.py`, o Alembic no lo ve al autogenerar;
- `alembic check` en CI falla si un modelo cambió sin su migración;
- `alembic downgrade base` en CI falla si una migración no es reversible;
- **todo instante se guarda `timestamptz`**. En un producto cuyo día depende de la zona horaria del
  usuario, un `timestamp without time zone` es una ambigüedad esperando a ocurrir.

---

## ADR-006 · Analítica: PostHog con hosting UE

**Decisión**: PostHog (`eu.i.posthog.com`), deshabilitado por defecto y activable por variable de
entorno. El catálogo de eventos se fija en Fase 0 (`app/analytics/events.py`) aunque los emisores
lleguen en fases posteriores.

**Por qué ahora**: instrumentar es trivial al principio y doloroso después (DECISIONS.md §7). Los
nombres de evento son contrato: cambiarlos rompe los embudos ya construidos.

`capture()` no lanza nunca: un fallo de la analítica no puede tumbar un request.

---

## ADR-007 · Privacidad por defecto

Todo lo siguiente queda decidido en Fase 0 porque son decisiones de infraestructura, no de producto
(DECISIONS.md §6.1):

| Punto | Decisión |
|---|---|
| Región de datos | UE (bucket y base de datos) |
| Base legal de la evidencia | Consentimiento explícito y separado (posible dato de salud, art. 9) |
| Cifrado | En reposo en el bucket; buckets privados sin excepción |
| Acceso a evidencia | Solo por URL firmada de 5 minutos |
| Retención de multimedia | 90 días; métricas agregadas indefinidas |
| Borrado de cuenta | En cascada real: filas **y** objetos del bucket (`delete_prefix`) |
| Edad mínima | 16 años, validada en el registro |
| Límites de subida | 10 MB foto · 50 MB vídeo · 30 s |

Pendiente de acción administrativa, no de código: **DPA firmado** con el proveedor de almacenamiento
y registro de actividades de tratamiento.

---

## ADR-008 · Tests contra SQLite, no contra Postgres

**Decisión**: la suite corre sobre SQLite en memoria; el CI valida el esquema real de Postgres
aplicando las migraciones en un servicio Postgres aparte.

**Por qué**: la lógica crítica —HP, racha, XP, idempotencia del cierre— es pura y determinista, y no
necesita un motor concreto para probarse. Una suite que no levanta servicios es una suite que se
ejecuta en cada guardado.

**Coste asumido**: los tipos específicos de Postgres no se ejercitan en los tests. Se mitiga
declarándolos como variantes (`JSON().with_variant(JSONB, "postgresql")`) y con los pasos de
`alembic upgrade` / `check` / `downgrade` del CI, que sí corren contra Postgres real.

---

## ADR-009 · Hosting

**Decisión de partida** (a confirmar al desplegar en Fase 2): Vercel para el frontend, y un único
proveedor —Railway, Render o Fly.io— para API, worker y base de datos gestionada, con región UE.

API y worker comparten la misma imagen Docker y se distinguen solo por el comando de arranque, así
que añadir el worker en cualquiera de esos proveedores es declarar un servicio más, no otra pipeline.

**Backups**: PITR del proveedor gestionado, más el volcado de `scripts/backup_db.sh`. La **prueba de
restauración** (`scripts/restore_test.sh`) debe pasar antes de abrir el MVP al público: un backup que
nunca se ha restaurado no es un backup.

---

## ADR-010 · Sesión en cookies httpOnly, gestionada en el servidor

**Decisión**: el frontend guarda access y refresh en cookies `httpOnly` y habla con la API solo
desde Server Components y Server Actions. `src/proxy.ts` renueva el access caducado en cada
navegación.

**Alternativa descartada**: `localStorage` con un cliente de API en el navegador.

**Por qué**: con los tokens en `localStorage`, cualquier XSS —una dependencia comprometida, un
`dangerouslySetInnerHTML` mal puesto— se lleva la sesión entera. Aquí la sesión da acceso a fotos y
vídeos personales que pueden ser dato de salud, así que el listón es más alto que en una app
cualquiera. Con cookies `httpOnly` el JavaScript de la página no puede leer el token ni aunque
ejecute código ajeno.

**Por qué la renovación vive en el proxy**: un Server Component no puede escribir cookies durante el
render. Sin el proxy, la sesión se caería cada 30 minutos aunque el refresh siga vivo 30 días, o
habría que bajar a `localStorage` para poder renovar desde el cliente.

**Coste asumido**: cada navegación que necesita renovar hace una llamada extra a la API, y las
páginas con sesión no se pueden servir estáticas. Ambas cosas ya eran ciertas: son datos de una sola
persona que cambian en cuanto ella actúa.

---

## ADR-011 · Los enums se guardan como texto, no como `ENUM` nativo

**Decisión**: `StrEnumType` (`app/db/types.py`), un `TypeDecorator` que persiste los `StrEnum` como
`VARCHAR` y devuelve el miembro del enum al leer.

**Por qué**: con un `ENUM` nativo de Postgres, añadir una categoría de hábito —cosa que la Fase 4
prevé explícitamente, con la comunidad proponiendo plantillas— es un `ALTER TYPE ... ADD VALUE`, que
Postgres no deja revertir: para quitar un valor hay que recrear el tipo y reescribir todas las
columnas que lo usan. Eso rompe la regla de que toda migración sea reversible, que el CI verifica.
En texto, el catálogo de valores lo gobierna la aplicación y la migración es un no-op.

**Coste asumido**: la base de datos deja de validar el conjunto de valores. Lo validan los modelos y
los schemas, que es donde ya estaba la única definición del catálogo.

`alembic/env.py` renderiza este tipo como `sa.String(...)` mediante `render_item`: una migración no
puede importar tipos de la aplicación, porque tiene que seguir aplicándose años después con el
modelo ya reescrito.

---

## ADR-012 · Todo instante se lee tz-aware (`UTCDateTime`)

**Decisión**: las columnas de fecha-hora usan `UTCDateTime`, que además de declarar `timestamptz`
convierte a UTC al escribir, rechaza los instantes sin zona y garantiza que lo leído es *aware*.

**Por qué**: la columna era ya `DateTime(timezone=True)` desde la Fase 0, pero SQLite —donde corre
la suite (ADR-008)— no guarda el offset y devolvía datetimes *naive*. Compararlos con
`datetime.now(UTC)` lanza `TypeError`, y ese fallo aparecía solo en los tests: exactamente la
divergencia entre motores que ADR-008 asume no tener. Escribir un instante sin zona se rechaza en
lugar de asumirle una: en un producto cuyo día depende de la zona del usuario, adivinar es cómo se
cuela un error de horas que nadie ve hasta que una racha se rompe sola.

---

## ADR-013 · Un hábito archivado no se borra, y solo se archiva estando inactivo

**Decisión**: `Habit` tiene `archivado_en` en lugar de borrarse, y `archivar()` exige que el hábito
esté fuera de la lista activa.

**Por qué no se borra**: la boleta de 30 días de Fase 2 lee el histórico. Un hábito que desaparece
hace que ese resumen mienta sobre lo que pasó (DECISIONS.md §4.3).

**Por qué exige estar inactivo**: no es una comodidad de implementación. Si se pudiera archivar un
hábito activo, archivar sería la puerta trasera del cooldown de 7 días: bastaría archivar el hábito
difícil a las 23:00 para quitárselo de encima. Hay un test que lo fija.

**Pertenencia a la lista activa**: se modela con `activo_desde` / `inactivo_desde` —fechas locales,
no instantes— y no con una tabla de histórico de activaciones. Solo se guarda el periodo vigente, y
eso basta porque el cooldown garantiza que dos periodos distintos están separados por al menos 7
días, más que cualquier backlog que el worker pueda tener que recuperar.

---

## Decisiones que siguen abiertas

Las de producto siguen en [DECISIONS.md §9](DECISIONS.md#9-decisiones-abiertas) (compañero en Fase 2,
coins, edad mínima, retención). Técnicas pendientes:

- **Proveedor de hosting concreto** — se cierra al desplegar en Fase 2.
- **R2 vs S3** — la decisión de región ya está tomada; el proveedor concreto se confirma al crear el
  bucket de producción.
- **Dominio y marca "Kaizu"** — la Fase 1 se cerró con un sistema visual deliberadamente neutro
  (tokens en `frontend/src/app/globals.css`): estructura y semánticos de juego, sin personalidad de
  marca. Cuando la marca se cierre, se cambian esas variables y no los componentes.
- **OAuth de Google** — pospuesto a Fase 2 (era un *stretch goal* de PROJECT.md). El modelo ya lo
  admite: `User.password_hash` es nullable a propósito, así que añadirlo no es una migración de
  datos.
