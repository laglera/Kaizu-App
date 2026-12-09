# ARCHITECTURE.md — Kaizu

> Decisiones de arquitectura tomadas y su porqué. [PROJECT.md](PROJECT.md) es la visión,
> [DECISIONS.md](DECISIONS.md) el balance y las correcciones de producto, y este documento
> el registro técnico: qué se eligió, contra qué, y qué haría falta para cambiarlo.
>
> **Estado**: Fase 8 cerrada · **Última revisión**: 2026-12-09

> **Sobre la numeración**: hay dos ADR con el número 019 —el del Route Handler de descarga
> y el del estado derivado—, ambos de fases anteriores. Se deja constancia en vez de
> renumerar: los enlaces de este documento y de los comentarios del código apuntan al
> título, que sí es único, y cambiar un número ya citado rompería más de lo que arregla.
> El siguiente ADR es el 048.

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
│   ├── app/core/     configuración, logging, seguridad, tiempo local, balance,
│   │                 aritmética del juego (`scoring`) y tratamiento de media (`media`)
│   ├── app/models/   tablas
│   ├── app/api/      dependencias de FastAPI (usuario autenticado / verificado)
│   ├── app/routers/  endpoints
│   ├── app/services/ lógica de negocio: identidad, perfil, hábitos, registro diario,
│   │                 cierre de día, compañero, moderación, boleta, export, retención,
│   │                 dificultad adaptativa, integraciones, analítica, propuestas
│   ├── app/integrations/ servicios externos de actividad (Strava)
│   ├── app/identity/ proveedores de identidad de terceros (Google)
│   ├── app/storage/  evidencia en S3/R2
│   ├── app/analytics/eventos de producto
│   ├── app/worker/   scheduler y jobs
│   └── tests/
├── frontend/         Next.js (App Router), TypeScript, Tailwind
│   ├── src/lib/      cliente de la API, sesión, acceso a datos, Server Actions
│   ├── src/app/.well-known/  verificación de dominio de la app de Google Play
│   ├── src/proxy.ts  renovación de sesión y guardas de ruta
│   └── public/       service worker, iconos y la pantalla sin conexión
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

## ADR-014 · La aritmética del juego vive en un módulo puro

**Decisión**: `app/core/scoring.py` contiene todo el cálculo de HP, XP, nivel y racha como
funciones puras: reciben números y devuelven números, sin sesión, sin reloj y sin modelos.
`app/core/game.py` guarda las constantes; ningún otro módulo repite una cifra de balance.

**Por qué**: es la lógica que decide cuánto duele fallar, la que más caro sale equivocar y
la única del sistema que se puede probar exhaustivamente sin levantar nada. La tabla de
balance de DECISIONS.md §2.1 se comprueba entera en `tests/test_scoring.py`, incluida la
promesa de que **cumplir dos de cada tres no sangra** —que es la frase del onboarding— y
que el nivel 50 cuesta 26.950 XP.

**Consecuencia práctica**: recalibrar el balance es cambiar `game.py` y ver qué tests se
rompen. Si un cambio de cifras no rompe ningún test, es que esa cifra no significaba nada.

**El HP es `Decimal`, no `float`**: el daño por hábito es `20 / n`, y con 3 hábitos son
6,666… En coma flotante ese resto se acumula día tras día sobre el mismo saldo; hay un test
que recorre 30 días y exige que el saldo vuelva exactamente a 100,00.

---

## ADR-015 · La evidencia se sube a través de la API, no directa al bucket

**Decisión**: el fichero viaja navegador → servidor de Next → API → bucket. Se descarta la
subida directa con URL firmada de escritura que la Fase 0 dejaba apuntada.

**Por qué**: hay tres cosas que solo se pueden hacer con el fichero delante, y las tres
tienen que ocurrir **antes** de guardarlo:

1. **El pHash** (DECISIONS.md §4.4). La detección de fotos reutilizadas es de Fase 3, pero
   la huella se calcula ahora porque la evidencia se borra a los 90 días: cuando la función
   llegue, no habría histórico contra el que comparar. Es el dato que no se puede
   retrofittear.
2. **Borrar el EXIF.** El móvil escribe las coordenadas GPS en la foto. Guardar la
   ubicación exacta del gimnasio o de la casa de alguien junto a una evidencia que su
   compañero puede ver es un dato que nadie ha pedido publicar. `normalizar_foto()`
   reencodea a JPEG, lo que borra los metadatos y de paso comprime.
3. **La duración del vídeo.** El límite de 30 s de §6.2 no se puede comprobar por tamaño:
   un vídeo de dos minutos a baja calidad pesa menos que uno de diez segundos en 4K.
   `duracion_mp4()` lee la caja `mvhd` recorriendo solo las cajas de primer nivel, en lugar
   de meter `ffmpeg` en la imagen de la API para leer un número.

**Coste asumido**: el cuerpo de la petición pasa por el proceso web, con el límite de vídeo
(50 MB) como techo. Es asumible en el MVP y tiene salida conocida: cuando el volumen lo
pida, la subida se vuelve directa y el pHash pasa a una cola que lee el objeto ya subido.
El esquema no cambia.

---

## ADR-016 · Un día se cierra una vez y no se reabre

**Decisión**: `services/dayclose.py` aplica HP, racha, bonus, monedas y bloqueo en un solo
commit junto a la fila de `DayClose`. Ni la moderación posterior, ni editar un hábito, ni
archivarlo reabren un día ya cerrado.

**Por qué no se reabre**: la racha y el nivel dependen de la *secuencia* de días. Recalcular
el martes obliga a recalcular en cascada todo lo posterior, y un usuario al que se le mueve
el nivel una semana después no entiende qué ha pasado. Cuando se rechaza una evidencia se
revierte su XP y se avisa al autor; el HP y la racha de aquel día quedan como quedaron.

**Doble idempotencia**: la clave `(job_name, run_key)` de `scheduler_run` y el índice único
`(user_id, fecha_local)` de `day_close`. Con una bastaría en teoría; con dos, un fallo a
mitad de transacción tampoco produce daño doble al reintentarse.

**La ventana de recuperación está acotada** a 30 días (`MAX_DAY_CLOSE_BACKLOG_DAYS`). Quien
lleva dos meses sin aparecer está bloqueado desde el quinto día: seguir restando no cambia
su estado y sí obliga al worker a recorrer sesenta días por usuario. Los días fuera de la
ventana **no se cierran**, y la boleta los presenta como lo que son —días sin datos—, no
como días fallados.

**El bloqueo no cierra el camino de salida.** `UnblockedUser` no guarda el registro de
hábitos, y es deliberado: la salida del bloqueo es completar un día entero (DECISIONS.md
§2.1). Lo que sí se cierra es lo accesorio —tienda, modo descanso, invitaciones de
compañero—. Perder el acceso a lo accesorio es lo que hace que el bloqueo se note; perderlo
a lo esencial es lo que hace que la app se desinstale.

---

## ADR-017 · Moderación: el pHash se implementa, el clasificador se deja enchufado

**Decisión**: la detección de evidencia reutilizada funciona (dHash de 64 bits, distancia
de Hamming ≤ 10 contra el propio histórico). La clasificación de contenido explícito queda
como una función con backend `noop` y su punto de conexión escrito
(`MODERATION_BACKEND`).

**Por qué esa división**: los tres proveedores que DECISIONS.md §6.3 propone —Rekognition,
Cloudflare Images, Hive— son de pago por volumen, ninguno se puede probar sin cuenta
contratada, y elegir mal significa reescribir la integración. Lo que sí es irreversible es
guardar la huella desde el primer día, y eso está hecho.

**Por qué dHash y no SHA-256**: la pregunta no es "¿es el mismo archivo?" sino "¿es la
misma foto?". Recomprimir un JPEG cambia todos los bytes y no cambia la imagen: un hash
criptográfico no detectaría la reutilización más obvia, que es volver a subir la misma foto
desde la galería.

**Se compara solo contra el histórico del propio usuario.** Dos personas fotografiando la
misma portada de libro no están haciendo trampa, y comparar contra la tabla entera haría
que el coste de cada subida creciera con el número de usuarios registrados.

**La evidencia en revisión sigue contando para el día.** La cola existe para proteger a los
demás de la evidencia falsa, no para castigar por adelantado al que da un falso positivo —y
la foto legítima repetida del mismo rincón del gimnasio entra en esa cola con toda
naturalidad.

---

## ADR-018 · El permiso de moderación se concede desde la base de datos

**Decisión**: `User.es_admin` es un booleano que se activa con
`python -m app.db.grant_admin <email>` (o `make admin email=…`). No hay endpoint que lo
otorgue.

**Por qué un booleano y no roles**: en el MVP hay una sola capacidad extra —entrar en la
cola de moderación— y un sistema de permisos con un solo permiso es andamiaje.

**Por qué sin endpoint**: un endpoint que otorga administradores es una superficie que se
puede llamar por error o forzar. El coste de no tenerlo es ejecutar un script las dos veces
al año que haga falta.

**La suspensión por moderación es distinta del bloqueo por HP 0**: aquel se resuelve solo,
cumpliendo un día; esta la levanta otra persona. Suspender revoca además todas las
sesiones, o no surtiría efecto hasta que caducara el access token.

---

## ADR-019 · La descarga de datos pasa por un Route Handler de Next

**Decisión**: `frontend/src/app/api/export/[fichero]/route.ts` —el único Route Handler de
la aplicación— añade la cabecera de autorización y retransmite la respuesta de la API.

**Por qué existe una excepción a "todo por Server Actions"**: una descarga la inicia el
navegador siguiendo un enlace, y el navegador no tiene el token —vive en una cookie
`httpOnly` que solo el servidor lee (ADR-010)—. Una Server Action puede devolver datos pero
no una respuesta con `Content-Disposition` que el navegador guarde como fichero.

**La lista de ficheros es cerrada.** Sin ella, el segmento de ruta se concatenaría a la URL
de la API y este endpoint sería un proxy autenticado a cualquier ruta del backend.

**El CSV lleva BOM.** Sin él, Excel en Windows abre un CSV UTF-8 y muestra "hábitos" como
"hÃ¡bitos" — la mitad de los usuarios de una app en español.


---

## ADR-019 · El estado derivado se calcula, no se acumula

**Contexto.** La Fase 3 introduce cuatro marcadores que dependen del XP y de la evidencia:
la clasificación semanal, el progreso de un reto, las métricas de las insignias y el
recuento del jurado. El camino corto para todos ellos es un contador que se incrementa
cuando pasa algo.

**Decisión.** Ninguno acumula. Los cuatro se calculan al leer, consultando `habit_log`,
`day_close` y `peer_vote`.

**Por qué.** Hay cinco sitios que suman o restan XP, y dos de ellos lo **revocan**: el
rechazo de moderación y el del jurado. Un contador habría que corregirlo desde todos, y el
primero que se olvidara dejaría una clasificación premiando una trampa ya retirada o un
reto ganado con evidencia que ya no existe. Calcular al leer hace que retirar una foto
descuente su efecto en todas partes sin que nadie tenga que acordarse.

**Coste que se acepta.** Consultas agregadas en el camino de lectura. Se paga con los
índices que ya existían (`ix_habit_log_user_fecha`), y las cifras son de decenas de filas
por persona y semana, no de millones.

**Excepción deliberada.** Al cerrar una temporada, el XP final **sí** se congela en
`season_entry.xp_final`. Eso ya no es estado derivado sino histórico: un resultado pasado
que no debe cambiar aunque cambie lo que lo produjo.

---

## ADR-020 · La validación por pares vive detrás de un interruptor por clan

**Retirado (14 de septiembre de 2026).** La validación por pares se ha eliminado. El
interruptor que este ADR defendía acertó en lo que temía —que el jurado no es para todos
los grupos— y la conclusión se ha llevado hasta el final: tampoco hacía falta para
ninguno. La evidencia que estaba esperando voto se aprobó al migrar, por el mismo
criterio que ya tenía el plazo de 48 horas.


**Contexto.** El jurado (Fase 3, tarea 2) cambia el estado de la evidencia, que es del que
cuelgan XP, HP y racha. Es el cambio más invasivo de la fase sobre el núcleo del juego.

**Decisión.** `Clan.jurado_activo`, apagado por defecto. La autoaprobación sigue siendo el
camino normal; un clan lo enciende si quiere jugar así, y apagarlo devuelve el
comportamiento anterior sin migrar nada ni reabrir lo ya juzgado.

**Por qué.** No sabemos todavía si el jurado motiva o si es fricción, y esa pregunta se
responde con gente usándolo, no discutiéndola. Un interruptor por clan permite que
convivan las dos formas de jugar y que apagarlo sea una decisión de producto y no un
despliegue de emergencia.

**Lo que el interruptor no toca**: el XP se otorga al subir la evidencia, no al validarla.
Si dependiera del voto, el marcador de una persona dependería de a qué hora abren la
aplicación sus compañeros, y el cierre de día encontraría sin recompensa un trabajo hecho.
Y la evidencia que espera voto cuenta como cumplida, igual que la que espera a un
administrador: castigar por adelantado a quien espera el veredicto ajeno sería peor que no
tener jurado.

**Y el silencio no es un veredicto.** A las 48 horas la evidencia sin votos se aprueba
sola, porque la inactividad de los compañeros es lo único del sistema sobre lo que una
persona no puede hacer nada.

---

## ADR-021 · La boleta compartida es una copia, no una consulta

**Contexto.** La tarea 6 pide una boleta compartible en redes: la primera superficie de
Kaizu que se ve sin sesión.

**Decisión.** Al compartir se congela un snapshot en `shared_card.datos` y el enlace sirve
esa copia. No consulta al usuario.

**Por qué.** Un enlace que consultara en vivo iría enseñando cada día lo que la persona
hace hoy. Compartir una vez no puede convertirse en publicar para siempre, y quien pulsa
"compartir" está enseñando cómo le fue ese mes, no abriendo una ventana permanente.

**Qué entra**: nombre visible, porcentaje, días perfectos, rachas, nivel y número de
pruebas. **Qué no**: los nombres de los hábitos —describen a la persona más de lo que
espera—, la evidencia, el correo y cualquier forma de contactar con ella. El slug es un
token opaco de 43 caracteres porque con ids correlativos cualquiera recorrería las boletas
de todo el mundo, y se puede retirar en cualquier momento.

---

## ADR-022 · El push es Web Push con VAPID, sin servicio contratado

**Contexto.** La tarea 7 pide notificaciones push. El camino habitual es Firebase Cloud
Messaging o un servicio de terceros.

**Decisión.** Web Push con VAPID, el estándar del navegador. `pywebpush` en el servidor y
un service worker de cuarenta líneas en el cliente.

**Por qué.** No hay cuenta que abrir, ni SDK propietario, ni factura, ni un intermediario
que vea el contenido de los avisos —van cifrados con las claves que da el navegador—.
Funciona en Chrome, Firefox y Edge, y en Safari con la aplicación añadida a la pantalla de
inicio, que es el motivo de que exista el manifiesto.

**Inerte sin claves**, como Sentry sin DSN: el aviso in-app se crea siempre y el push es un
extra que puede no estar configurado. Rotar las claves invalida todas las suscripciones
vivas, así que no se rotan a la ligera.

**No todo aviso se empuja.** La lista de tipos empujables es corta, explícita y con un
criterio escrito: "¿esto pierde valor si se lee dentro de tres horas?". Un clan de seis
personas genera decenas de avisos al día, y empujarlos todos es la forma más rápida de que
alguien apague las notificaciones y deje de enterarse también de lo que importa.

---

## ADR-023 · La dificultad adaptativa propone; aplicar lo decide la persona

**Contexto.** La tarea 1 de la Fase 4 pide que el sistema ajuste el reto según el
histórico: "si lleva 60 días corriendo 30 min, sugerir subir a 45". El camino corto es que
el sistema lo suba solo.

**Decisión.** El sistema **nunca cambia un hábito por su cuenta**. Genera una propuesta
—`habit_suggestion`— y el hábito solo se mueve cuando alguien pulsa "aplicarlo".

**Por qué.** La dificultad es un multiplicador de XP y el criterio de éxito es lo que la
persona se comprometió a hacer. Subir cualquiera de los dos de madrugada, sin avisar,
significa que un día el usuario abre la aplicación, hace lo de siempre y recibe otra cifra
—o un fallo— sin haber cambiado nada. El sistema ve números; no sabe que esta semana hay
una lesión, un examen o un viaje de por medio.

**Dos palancas, en este orden.** Si el hábito mide algo, se mueve **la meta de la
métrica**, que no toca el balance. Solo cuando no hay nada que medir se propone mover **la
dificultad**, que sí cambia el XP, y siempre un escalón, nunca dos.

**Y también hacia abajo.** El hábito que se falla dos de cada tres días resta HP a diario y
no enseña nada. Proponer bajarlo es lo que evita que la única salida sea archivarlo.

**Tres frenos contra el sistema pesado**: una propuesta pendiente por hábito, veintiún días
de espera antes de volver a opinar sobre el mismo —se acepte o se descarte— y una sola
pasada por semana y persona en el worker. Descartar no es un "no" definitivo sino un "ahora
no": la fila se guarda, y las aceptadas y descartadas juntas son el único dato que puede
decir si los umbrales del 90% y el 40% están bien puestos.

**La ventana es de 21 días y el mínimo, 10 observaciones.** Menos días y una semana de
gripe decide; menos observaciones y el porcentaje de cumplimiento es ruido con forma de
estadística.

---

## ADR-024 · Wearables: Strava sí, Apple Health y Google Fit no (todavía)

**Retirado (14 de septiembre de 2026).** Las integraciones de actividad se han
eliminado del producto: ya no hay ningún servicio que conectar, y con ellas se va la
evidencia de tipo `dispositivo`. El ADR se conserva porque su análisis sigue siendo el
correcto el día que alguien vuelva a plantearlo — empezando por que Apple Health y
Google Fit siguen sin poder leerse desde un servidor web.


**Contexto.** La tarea 2 de la Fase 4 pide integraciones con Apple Health, Google Fit y
Strava para verificar hábitos de ejercicio sin foto. Dos de las tres no se pueden hacer.

**Lo que hay de verdad, a septiembre de 2026:**

- **Apple Health** no tiene API de servidor. HealthKit solo se lee desde una aplicación
  nativa instalada en el iPhone de la persona: no existe un `https://` al que pedirle los
  datos con un token. La única vía desde web es que el usuario exporte a mano un fichero
  de cientos de megas con su historial médico completo, y pedir el historial clínico de
  alguien para comprobar que ha corrido media hora es exactamente lo contrario de la
  minimización que exige el art. 5 del RGPD.
- **Google Fit** ha retirado sus APIs REST. Su sustituto, Health Connect, también vive en
  el dispositivo —Android— y no en un servidor. Construir contra la API vieja sería
  construir contra algo ya apagado.
- **Strava** sí: OAuth 2.0, API REST viva y un modelo de permisos por ámbito.

**Decisión.** Se implementa **Strava y solo Strava**, detrás de un contrato de proveedor
(`integrations/base.py`) que Apple Health y Google Fit podrán cumplir el día que exista
por dónde. Ese día natural es la **Fase 6**, cuando haya app nativa: es el único sitio
desde el que los dos se pueden leer.

**Inerte sin credenciales**, como Sentry sin DSN y el push sin VAPID. Y hace falta algo
más: la clave con la que se cifran los tokens. Sin `INTEGRATIONS_SECRET_KEY` la función no
se ofrece aunque Strava esté configurado, porque un `access_token` de Strava abre el
historial deportivo completo de una persona —dónde corre, a qué hora, con qué frecuencia—
y guardarlo en claro convierte una copia de la base de datos en una fuga. Es una variable
propia y no se deriva de `JWT_SECRET_KEY`: rotar el secreto de las sesiones ante un
incidente no puede llevarse por delante las conexiones de todo el mundo.

**Qué se guarda de cada actividad**: deporte, comienzo, duración y distancia. **Qué no**:
el recorrido. Strava entrega el GPS completo y Kaizu no tiene ninguna razón para saber por
dónde corre nadie.

**La actividad importada es evidencia de pleno derecho.** Se registra con
`EvidenceType.DISPOSITIVO` y da el XP de siempre, sin descuento: es la única evidencia del
sistema que su autor no puede fabricar, porque la aporta un tercero con marca de tiempo.
No pasa por el jurado del clan ni por la detección de fotos repetidas —no hay foto—, y el
aviso al usuario **no es opcional**: el sistema puede marcar un hábito por ti, pero no en
silencio.

**Solo se registra el día en curso.** Una carrera de hace tres días llega cuando ese día ya
se cerró, y reabrirlo reescribiría HP y racha hacia atrás
([ADR-016](#adr-016--un-día-se-cierra-una-vez-y-no-se-reabre)). La actividad se guarda
igual, y la pantalla dice que no ha marcado nada: sin eso, "por qué mi carrera no cuenta"
no tendría respuesta.

**Sin webhooks.** Strava los ofrece, pero exigen una URL pública verificada y un endpoint
sin autenticar; mientras no haya despliegue, un `pull` cada hora da el mismo resultado con
una pieza menos que asegurar. Se revisa cuando la aplicación esté en producción.

---

## ADR-025 · El PDF lo imprime el navegador, no lo genera el servidor

**Contexto.** La tarea 3 de la Fase 4 pide exportación en CSV y PDF. El CSV ya existía
desde la Fase 2 y se le añade el agregado semanal. El PDF es la pregunta.

**Decisión.** No hay generador de PDF en el backend. Hay una **página imprimible**
(`/boleta/imprimir`) con su hoja de estilos de impresión, y el navegador la guarda como
PDF con el diálogo de siempre.

**Por qué.** Las dos alternativas son peores:

- **Un Chrome sin cabeza en el servidor** (Playwright, Puppeteer) son ~400 MB en la imagen,
  un proceso más que vigilar y una superficie de ejecución de contenido en el backend, todo
  para reproducir lo que el navegador que ya tiene el usuario hace de fábrica.
- **Una librería de composición** (ReportLab, WeasyPrint) es un segundo renderizador: la
  boleta habría que maquetarla dos veces y mantenerla sincronizada, y la del PDF se
  quedaría atrás a la primera semana.

Imprimiendo desde la página, el PDF sale con la tipografía, las cifras y el idioma reales
de la aplicación, y cualquier cambio en la boleta llega al PDF sin tocar nada.

**Lo que sí hay que escribir**: la hoja de impresión. Fuerza tinta sobre papel blanco —el
modo oscuro impreso gasta un cartucho y no se lee—, esconde navegación, botones y pie
(`.no-imprimir`), y evita que una tabla se parta por la mitad de una fila.

**Qué entra en el papel.** Solo agregados: cumplimiento, días perfectos, racha, XP, el
desglose por hábito y las semanas. Ni una foto, ni el nombre de ningún compañero. Un PDF se
manda por correo y se sube a un grupo, y lo que sale de la aplicación en un fichero ya no
vuelve — el mismo criterio que la boleta compartible
([ADR-021](#adr-021--la-boleta-compartida-es-una-copia-no-una-consulta)).

**Coste que se acepta.** Quien quiera el PDF pasa por el diálogo de impresión, con un clic
más que un botón de descarga. A cambio no hay una segunda maqueta que mantener ni medio
giga de navegador en el servidor.

---

## ADR-026 · La IA juzga plausibilidad, no identidad, y nunca decide sola

**Contexto.** La tarea 4 de la Fase 4 pide "exploración de IA para verificación de
plausibilidad de la evidencia, sin ser invasivo con la privacidad". Es la tarea con más
formas de salir mal de toda la fase.

**Decisión.** Un modelo de visión mira la foto y el **criterio de éxito del hábito**, y
responde a una sola pregunta: ¿es plausible como prueba de eso? Cuatro reglas la hacen
aceptable, y ninguna es opcional:

1. **Consentimiento explícito, separado y revocable** (`consent_ia_en`), apagado por
   defecto. Mandar una foto personal a un tercero es un tratamiento distinto de guardarla
   en un bucket propio, y no puede ampararse en la casilla del consentimiento de evidencia
   ([ADR-007](#adr-007--privacidad-por-defecto), art. 9 del RGPD si es dato de salud).
   Quien no dice nada, no manda nada.
2. **Solo viajan la imagen y el criterio.** Ni nombre, ni correo, ni id, ni racha, ni clan.
   El modelo no necesita saber de quién es la foto para decir si en ella hay unas
   zapatillas embarradas. El prompt le prohíbe además describir o identificar a las
   personas que aparezcan: el motivo se guarda en la base de datos y lo lee un moderador.
3. **La IA no rechaza nada.** Como mucho manda la evidencia a la cola humana con
   `ModerationFlag.IMPLAUSIBLE`, y **el día sigue contando** mientras tanto. Quitar XP por
   un veredicto automático convierte cada falso positivo en una desinstalación.
4. **Ante la duda, plausible.** Está escrito en el prompt. Dejar pasar una foto tramposa
   cuesta una trampa; marcar una legítima cuesta que alguien tenga que defender ante un
   desconocido que sí salió a correr.

**Es otra pregunta distinta de la de ADR-017.** Aquella —"¿esto es contenido que no
debería estar aquí?"— sigue con backend `noop` y su decisión de proveedor pendiente. Esta
—"¿esto demuestra lo que dice?"— es la que la Fase 4 pedía, y son dos colas y dos
umbrales distintos.

**Fuera del camino de la petición.** Corre en el worker, cada hora, sobre la evidencia con
foto del día en curso. Una llamada de visión son segundos, y el bucle central del producto
—hacer la foto y ver la recompensa— no puede esperar a un tercero que además puede estar
caído. Un proveedor que no contesta deja la evidencia como `NO_EVALUADA` y se reintenta:
un fallo nunca se traduce en sospecha.

**Inerte por defecto**, como Sentry sin DSN: con `PLAUSIBILITY_BACKEND=noop` —el valor de
fábrica— no se llama a nadie y no cuesta nada. El modelo (`claude-opus-5`) y la clave son
configuración, y el módulo `services/plausibilidad.py` es lo único que sabe de un
proveedor concreto.

**Coste que se acepta.** Una llamada por evidencia con foto de quien haya dado su
consentimiento, con tope de cien por pasada. Si el volumen lo hace caro, la palanca es el
tope o el modelo, no el diseño.

---

## ADR-027 · El voto ordena la cola del catálogo; aprobar es una decisión humana

**Retirado (14 de septiembre de 2026).** El catálogo comunitario se ha eliminado: ya
no se proponen hábitos ni se votan. El catálogo de 49 predefinidos sigue ahí, y quien
quiera algo que no está lo crea como hábito propio, que era la otra mitad de la
respuesta desde el principio.


**Contexto.** La tarea 5 de la Fase 4 pide que la comunidad proponga y vote hábitos para
el catálogo. La forma corta es un umbral: veinte votos y entra solo.

**Decisión.** Los votos **ordenan** la cola de revisión. Una propuesta entra al catálogo
cuando un administrador la aprueba, tenga dos votos o doscientos.

**Por qué.** El catálogo es lo primero que ve alguien que se registra: es la cara del
producto y lo que enseña qué cuenta como un hábito demostrable. Con un umbral automático,
el ranking pasa a ser el objetivo y basta un grupo coordinado —o un solo grupo de clase—
para meter cualquier cosa. Con revisión humana, el voto sigue sirviendo para lo único que
de verdad hace falta cuando hay cien propuestas y un rato libre: decir cuál mirar primero.

**Una propuesta abierta por persona.** No es tacañería sino el freno más simple contra el
ruido: quien tiene diez ideas manda la mejor y espera respuesta. Al resolverse, su autor
puede volver a proponer.

**Rechazar exige motivo**, y el motivo se le enseña a quien propuso. Un "no" sin
explicación es la forma más rápida de que esa persona no vuelva a escribir nada. Por lo
mismo, la pantalla pública enseña también las propuestas ya resueltas: un buzón donde solo
se ven las peticiones pendientes parece un buzón sin nadie al otro lado.

**Los votos no se acumulan en un contador**, se cuentan sobre `proposal_vote`, igual que
el resto del estado derivado ([ADR-019](#adr-019--el-estado-derivado-se-calcula-no-se-acumula)).
La excepción es `HabitTemplate.votos`, donde el recuento se **congela** al aprobar: eso ya
no es estado derivado sino el histórico de con cuánto apoyo entró, como el XP final de una
temporada cerrada.

**Dos colas, no una.** Las propuestas no entran en la cola de moderación de evidencia.
Aquella protege a la plataforma de contenido que no debería existir y tiene consecuencias
legales; esta decide si un hábito entra en un menú. Mezclarlas ahogaría la primera bajo el
volumen de la segunda, que es exactamente lo que
[ADR-017](#adr-017--moderación-el-phash-se-implementa-el-clasificador-se-deja-enchufado)
evita también con el jurado.

**Y el catálogo sembrado crece a mano.** Pasa de 28 a 49 hábitos con esta fase, todos con
su meta por defecto para que la dificultad adaptativa ([ADR-023](#adr-023--la-dificultad-adaptativa-propone-aplicar-lo-decide-la-persona))
tenga una cifra que mover desde el primer día. El criterio de admisión no cambia: **tiene
que poder demostrarse**. "Ser más positivo" no entra; "escribir tres cosas que agradezco",
sí.

---

## ADR-028 · El modo sin evidencia existe, cuesta la mitad y no sale de tu lista

**Contexto.** La tarea 6 de la Fase 4 no pide implementar nada: pide **evaluar** si un modo
"sin evidencia obligatoria" para hábitos de bajo riesgo mantiene la integridad del sistema.
El tipo `CHECKBOX` estaba en el modelo desde la Fase 1 y deliberadamente sin ofrecer.

**La evaluación.** Hay hábitos reales que no se pueden fotografiar sin montar un teatro:
dejar de fumar, no picar entre horas, no morderse las uñas. Lo que existe hoy para ellos es
la evidencia de texto, que es una declaración con un paso más — y para algunos ni eso tiene
sentido escribirse a diario. Al mismo tiempo, si marcar una casilla vale lo mismo que subir
una foto, la elección racional es poner todos los hábitos en casilla, y el producto se
convierte en la lista de tareas de la que se diferencia.

**Decisión.** Se ofrece, con tres condiciones que son las que lo hacen sostenible:

1. **Como mucho uno activo** (`MAX_ACTIVE_SIN_EVIDENCIA`), se lleven los que se lleven:
   uno es una válvula; dos es la norma.
2. **La mitad de XP** (`XP_RATIO_SIN_EVIDENCIA`). No es un castigo: es la definición del
   producto escrita como cifra. Lo que se recompensa es demostrar el hábito. La rebaja es
   proporcional, así que la dificultad y el bonus de racha siguen contando.
3. **Fuera de donde afecta a otros.** No puede ser el hábito de un reto —el reto compara
   días cumplidos entre dos personas y una casilla que nadie contrasta lo convierte en un
   concurso de pulsar un botón— y
   no cuenta para las insignias de evidencia, que se llaman así por algo.

**Lo que no cambia: HP y racha.** Fallar duele lo mismo se demuestre o no, y cumplir cuenta
igual para la racha. Penalizar dos veces la misma elección convertiría la válvula en una
trampa, y quien la usa para dejar de fumar no está haciendo trampa: está usando la
aplicación para lo que sirve.

**Y se ve.** El hábito lleva su etiqueta en la lista, y en el clan y en la pareja el día
marcado sin prueba se enseña como tal. No es delación: es que ver el día de otro como
cumplido significa una cosa distinta según haya una foto detrás o no, y esconderlo haría
que la mitad social del producto contase algo que no es.

**El catálogo no lo ofrece.** Lo que la aplicación recomienda se demuestra: la válvula es
para hábitos propios, y un test lo comprueba sobre las 49 entradas sembradas.

---

## ADR-029 · Premium no compra ventaja de juego

**Retirado (14 de septiembre de 2026).** Kaizu ya no cobra: la suscripción, la
pasarela y todo lo que se desbloqueaba pagando se han eliminado del producto. Este ADR
se conserva porque explica por qué el juego nunca estuvo en venta, que sigue siendo
cierto — ahora porque no hay nada en venta.


**Contexto.** La tarea 1 de la Fase 5 pide definir el tier premium, y PROJECT.md deja una
lista de candidatos: clanes ilimitados o más grandes, analítica avanzada, escudos de racha
extra, personalización visual y soporte prioritario. Cuatro de esos cinco tocan el juego.

**Decisión.** Premium no puede comprar nada que mueva un número del juego: ni XP, ni HP, ni
racha, ni puesto en la liga, ni resultado de un reto, ni una insignia. La regla no es
moral, es de producto: la liga, la racha y las insignias solo significan algo porque miden
lo que alguien hizo. El día en que la clasificación se pueda mejorar pagando, deja de
significar nada **también para quien paga**, y lo que se ha vendido es un número que ya no
cuenta nada. PROJECT.md descartó el modelo de apuestas para no tener esta discusión; sería
absurdo reintroducirla por la puerta de atrás.

**Lo que queda cuando se aplica la regla** es corto, y decirlo corto es parte de la
decisión: mirar tu propia historia más atrás (la analítica de 90 días y de un año, cuando
el mes es de todos), cambiar el color de la interfaz y un distintivo en el perfil que los
compañeros de clan ven. Nada más. `core/premium.py` es un módulo puro con esas tres cosas.

**Y lo rechazado se enseña, con su motivo.** La lista de lo que premium *no* incluye viaja
al frontend con el mismo peso visual que la de beneficios, y también a quien ya paga: una
promesa que hay que buscar en los términos del servicio no la ha leído nadie. Los motivos
son concretos —los escudos de racha serían pagar por no fallar; un clan más grande lo
compraría una persona para cambiárselo a las otras cinco; más hábitos activos es más XP con
otro nombre; el soporte prioritario sería vender una cola que no existe— y dos de ellos son
además principios que no se negocian: **exportar los datos es un derecho del RGPD** y
**cobrar por conservar fotos personales más tiempo** invierte la retención de
[ADR-007](#adr-007--privacidad-por-defecto) en lugar de respetarla.

**Consecuencia asumida.** Es un tier flaco, y el precio tiene que reflejarlo. Se vende
apoyo y adorno, no ventaja; si eso no sostiene el producto, lo que hay que cambiar es qué
más se puede ofrecer sin tocar el juego, no la regla.

**Coste medido**: los cuatro temas cumplen los mismos umbrales de contraste que el de
siempre en claro y en oscuro, y solo redefinen la familia de la marca — el naranja de la
racha y el rojo del HP son idénticos en los cuatro, porque el HUD tiene que leerse de un
vistazo y un semántico que cambia de color deja de ser una señal.

---

## ADR-030 · El pago ocurre en Stripe, y el precio lo dice Stripe

**Retirado (14 de septiembre de 2026).** Kaizu ya no cobra: la suscripción, la
pasarela y todo lo que se desbloqueaba pagando se han eliminado del producto. Este ADR
se conserva porque explica por qué el juego nunca estuvo en venta, que sigue siendo
cierto — ahora porque no hay nada en venta.


**Contexto.** La tarea 2 pide integrar una pasarela. Hay dos decisiones dentro: dónde se
introduce la tarjeta y quién es la fuente de verdad del importe.

**Decisión, primera parte: páginas alojadas.** Checkout para darse de alta y el portal de
facturación para el plan, la tarjeta, las facturas y la baja. Ni un número de tarjeta, ni
un IBAN, ni una dirección de facturación pasan por este servidor. Un formulario propio
obligaría a mantenerse al día con prorrateos, impuestos, SCA y reintentos, y a defender un
alcance de PCI que hoy simplemente no existe. Lo único que Kaizu guarda del cobro son dos
identificadores opacos (`cus_...`, `sub_...`) en la tabla `subscription`.

**La excepción, deliberada**: apagar y encender la renovación sí se hace desde la
aplicación ([ADR-031](#adr-031--el-webhook-es-la-única-fuente-que-enciende-premium)).
Cancelar tiene que costar lo mismo que suscribirse, y esconder la baja detrás de un enlace
a un dominio ajeno es la forma educada de esconderla.

**Decisión, segunda parte: el importe no se escribe en ningún sitio nuestro.** Se lee de
la API de Stripe en cada consulta, con una caché de una hora. La alternativa —una variable
de entorno con el precio para pintarlo— crea dos sitios donde el mismo número puede
discrepar, y anunciar un precio distinto del que se cobra no es un fallo de interfaz sino
un problema legal. Si Stripe no contesta, la pantalla enseña la oferta sin la cifra y el
botón sigue llevando a Checkout, donde el precio aparece igual.

**El SDK del proveedor, no un módulo propio sobre `httpx`.** Es lo contrario de lo que se
decidió para Strava ([ADR-024](#adr-024--wearables-strava-sí-apple-health-y-google-fit-no-todavía)),
y el motivo es que aquí hay una pieza que no se parece a nada de lo otro: la verificación de
la firma del webhook. Es el único trozo del sistema donde un error sutil se traduce en
suscripciones regaladas, y ahí no se ahorra una dependencia. Se importa de forma diferida y
queda inerte sin claves, igual que `anthropic` en la plausibilidad.

**La versión de la API va clavada** (`API_VERSION` en `billing/client.py`). Stripe mueve
cosas de sitio entre versiones: en las recientes, el final del periodo dejó de estar en la
suscripción y pasó a sus líneas. Una versión que cambia sola el día del despliegue es un
fallo en producción sin ningún commit detrás. `normalizar()` es el único punto del proyecto
que conoce la forma de sus objetos, y ahí es donde se absorben esos cambios.

---

## ADR-031 · El webhook es la única fuente que enciende premium

**Retirado (14 de septiembre de 2026).** Kaizu ya no cobra: la suscripción, la
pasarela y todo lo que se desbloqueaba pagando se han eliminado del producto. Este ADR
se conserva porque explica por qué el juego nunca estuvo en venta, que sigue siendo
cierto — ahora porque no hay nada en venta.


**Contexto.** Tras pagar, el navegador vuelve a `/premium?pago=ok`. Es la ocasión evidente
de marcar la cuenta como premium, y es exactamente donde no hay que hacerlo.

**Decisión.** El estado de una suscripción lo mueve **solo** el webhook verificado. Volver
de Checkout significa que el navegador volvió, no que el cobro saliera bien: cualquiera
puede escribir esa URL a mano. La pantalla de retorno dice "estamos confirmando tu pago" en
lugar de "ya eres premium", que es más lento de leer y no obliga a desdecirse.

**Tres barreras, en este orden**, en `routers/facturacion.py`:

1. **Firma.** Sin ella, la ruta sería un endpoint público donde cualquiera declara haber
   pagado. Se rechaza con un 400 sin detalle: quien esté probando firmas no necesita pistas.
2. **Idempotencia.** El identificador del aviso se anota en `billing_event` con un
   `INSERT` —no con un `SELECT` previo, que dos reintentos simultáneos pasarían los dos—
   antes de aplicar nada. Stripe reintenta durante tres días si no le contestan. Hoy
   reprocesar sería inofensivo porque escribir dos veces el mismo estado deja la fila
   igual; es inofensivo por accidente, y en cuanto un aviso haga algo que se acumule
   dejaría de serlo.
3. **Aplicación.** Y se responde 200 a todo lo que no sea una firma inválida, incluidos los
   tipos que no interesan: un error devuelto a Stripe hace que reintente tres días y marque
   el endpoint como caído.

**El estado no se guarda, se calcula.** La tabla conserva lo que dice Stripe —estado y
hasta cuándo está pagado— y `es_premium` mira el reloj al leer. Es
[ADR-019](#adr-019--el-estado-derivado-se-calcula-no-se-acumula) aplicado a la
suscripción: un booleano `user.es_premium` sería falso a partir de la medianoche del último
día pagado sin que nadie lo tocara, y nadie se acuerda de repasarlo.

**Un cobro fallido no es una baja.** `IMPAGADA` conserva el acceso hasta `periodo_fin`:
Stripe reintenta durante días, y cortar en el primer intento fallido trata una tarjeta
caducada como si fuera una decisión. Un estado de Stripe que no conocemos se traduce a
`CANCELADA`, que es el lado seguro del error: premium apagado se ve y se arregla; premium
encendido para siempre no lo nota nadie.

---

## ADR-032 · La conversión se mide contra la base de datos, además de en PostHog

**Retirado (14 de septiembre de 2026).** Kaizu ya no cobra: la suscripción, la
pasarela y todo lo que se desbloqueaba pagando se han eliminado del producto. Este ADR
se conserva porque explica por qué el juego nunca estuvo en venta, que sigue siendo
cierto — ahora porque no hay nada en venta.


**Contexto.** La tarea 4 pide métricas de conversión y ajustar la propuesta con datos
reales de uso. El embudo bueno —cuánta gente vio la oferta y no pulsó— es de PostHog, que
existe desde la Fase 0 ([ADR-006](#adr-006--analítica-posthog-con-hosting-ue)).

**Decisión.** Los dos. En PostHog el **camino** (`premium_viewed`,
`premium_checkout_started`, `premium_started`, `premium_cancel_scheduled`, `premium_ended`,
`premium_payment_failed` y `premium_wall_hit`); en la base de datos el **estado**, servido
por `/admin/conversion`. El motivo de duplicar es que `ANALYTICS_ENABLED` está apagado por
defecto y puede estarlo el día en que haga falta mirar: "¿cuánta gente paga?" tiene que
tener respuesta en cualquier despliegue, con o sin proveedor contratado.

**Dos tasas de conversión y no una**: sobre el total de cuentas y sobre las que han cerrado
algún día en los últimos treinta. La segunda es la honesta —quien se registró y no volvió
nunca no es alguien que haya decidido no pagar— y enseñar solo la primera es la forma
habitual de convencerse de que un producto no interesa.

**`premium_wall_hit`** se emite cuando alguien pide una ventana de analítica que no le
corresponde, justo antes de negarla. Es la señal de demanda más honesta del embudo: no "ha
visto la oferta" sino "ha querido usar esto".

**Lo que no se ha podido hacer.** Ajustar la propuesta con datos reales exige usuarios
reales, y no los hay: el despliegue a producción sigue pendiente desde la Fase 2. Lo que se
entrega son los umbrales que dispararán ese ajuste, escritos ahora que no hay ninguna cifra
que justificar y detallados en `services/conversion.py`: por debajo del 1 % de conversión
sobre activas se cambia **qué** incluye la oferta —no el precio, y desde luego no la regla
de [ADR-029](#adr-029--premium-no-compra-ventaja-de-juego)—; por encima del 8 % hay que
sospechar antes de celebrar; por encima del 10 % de bajas mensuales no se está entregando
lo prometido.

---

## ADR-033 · La app móvil es la web instalada, no una segunda base de código

**Contexto.** La tarea 1 de la Fase 6 pide evaluar React Native, Flutter y "PWA reforzada".
El propio título de la fase pone la condición: *a evaluar tras validar la web*. Esa
validación no ha ocurrido —el despliegue sigue pendiente desde la Fase 2 y no hay un solo
usuario—, así que la evaluación se hace igual, pero sabiendo que decide sobre una hipótesis
y no sobre datos.

**La pregunta que plantea la tarea tiene una respuesta incómoda.** PROJECT.md apunta a
React Native por el "reuso de lógica de negocio". Esa lógica ya no está en el cliente: XP,
HP, racha, cierre de día, ligas y jurado viven en el backend, y la aritmética entera está
en un módulo puro de Python ([ADR-014](#adr-014--la-aritmética-del-juego-vive-en-un-módulo-puro)).
Lo que hay en `frontend/` es Next.js App Router: Server Components que leen por el DAL,
Server Actions y una sesión en cookies httpOnly que gestiona el navegador
([ADR-010](#adr-010--sesión-en-cookies-httponly-gestionada-en-el-servidor)). A React Native
no viaja **nada** de eso: no hay Server Components, no hay Server Actions, y la sesión
pasaría al llavero del dispositivo, que es otro modelo de seguridad y otro flujo de
`refresh`. Se reutilizarían los tipos de `lib/types.ts` y el criterio de diseño. A Flutter,
ni los tipos.

| | React Native | Flutter | PWA reforzada |
|---|---|---|---|
| Qué se reutiliza | los tipos TS | nada | todo |
| Coste de entrada | reescribir 30 pantallas | reescribir 30 pantallas en Dart | ajustes sobre lo que hay |
| Cámara | nativa | nativa | `capture="environment"` abre la cámara del sistema |
| Push | APNs + FCM (cuentas, certificados) | ídem | Web Push con VAPID, ya funcionando ([ADR-022](#adr-022--el-push-es-web-push-con-vapid-sin-servicio-contratado)) |
| Apple Health / Health Connect | sí | sí | **no** |
| App Store | sí | sí | no |
| Google Play | sí | sí | sí, envuelta en una TWA |
| Dos frontends que mantener | sí | sí | no |

**Decisión.** **PWA reforzada.** Y el día que haga falta plataforma nativa, **carcasa, no
reescritura**: una TWA para Play y, si llega a hacer falta el App Store, un contenedor tipo
Capacitor con puentes nativos concretos —empezando por el de salud— sobre la misma web. La
decisión que se toma hoy no es "nunca nativo", es "ninguna segunda base de código mientras
no haya nadie usando la primera".

**Lo que ya funciona en el móvil y no hay que portar**: la cámara se abre desde el
formulario de evidencia, el push llega por Web Push, la foto se comprime y se le quitan los
datos de ubicación en el servidor, y el HUD es la misma pantalla que en escritorio. El
"port de las features clave" que pide la tarea 2 no es un port: es hacer que la aplicación
se instale, se vea como una app instalada y no se rompa sin red.

**Lo único que la web no puede dar hoy**, y conviene tenerlo escrito para no descubrirlo
tarde: Apple Health y Health Connect, que solo se leen desde el dispositivo
([ADR-024](#adr-024--wearables-strava-sí-apple-health-y-google-fit-no-todavía)); los
widgets y las alarmas exactas del sistema; y el App Store. Nada de eso es el núcleo del
juego, y las tres cosas se resuelven con una carcasa el día que pesen más que su coste.

**Qué dispararía la revisión.** Se escriben ahora, que no hay ninguna cifra que justificar:

1. **Instalación**: si más de la mitad del uso móvil se queda en el navegador sin instalar,
   la PWA no está entregando lo que se le supone y el problema es de plataforma, no de
   copy.
2. **Push**: si la entrega en iOS instalada baja del 90%, la vía de aviso de Kaizu está
   rota, y el aviso es lo que sostiene la racha.
3. **Salud**: si la verificación automática por Apple Health o Health Connect entra en las
   tres peticiones más repetidas, el puente nativo deja de ser opcional.

**Riesgo aceptado, y es real.** En iOS la PWA depende de que Apple mantenga las web apps de
pantalla de inicio: en marzo de 2024 anunció retirarlas en la UE al hilo de la DMA y dio
marcha atrás tras la reacción. Si ese anuncio vuelve, Kaizu pierde el push en iPhone de un
día para otro. La mitigación no es escribir una app nativa por si acaso: es que la salida
—envolver esta misma web— esté documentada y sea de semanas, no de meses
([MOVIL.md](MOVIL.md)).

---

## ADR-034 · El service worker guarda una pantalla, y ninguna más

**Contexto.** El service worker que llegó con el push en la Fase 3 declaraba en su primera
línea que no cachea nada, y el motivo sigue siendo bueno: una aplicación cuyo estado es
vida, racha y nivel no puede servir una copia guardada, porque la copia enseña el día de
ayer y quien la mira cree que va bien.

Instalada en la pantalla de inicio, sin embargo, aparece un problema que en una pestaña no
existía: **no hay barra de direcciones**. Una navegación sin red deja la pantalla de error
del navegador dentro de una ventana sin botón de recarga y sin URL que tocar. De ahí solo
se sale cerrando la aplicación, y quien la cierra a las 23:50 con un hábito por registrar
pierde el día.

**Decisión.** El service worker guarda **`/offline.html` y el icono, y nada más**. Solo
responde con esa página cuando una **navegación** `GET` falla. Todo lo demás —la API, los
datos que pide el enrutador, las Server Actions, cualquier `POST`— sigue yendo a la red sin
pasar por él.

Un `POST` no se contesta nunca con una página: el navegador daría por hecho que se envió, y
en esta aplicación lo que se envía es el registro de un hábito.

**Por qué es un fichero HTML suelto y no una ruta de Next.** Una página del producto
arrastra su hoja de estilos y sus chunks de JavaScript, con hash de compilación y sin red
para descargarlos: se vería un texto negro sin formato sobre fondo blanco. `offline.html`
lleva los estilos dentro y la tipografía del sistema. Es la única duplicación de tokens de
color que hay en el proyecto y está declarada como tal en el propio fichero.

**El worker se registra al cargar la aplicación, no al activar los avisos.** Antes lo hacía
el botón de `/notificaciones`, lo que dejaba la pantalla sin red sin servir precisamente a
quien acaba de instalar la app y todavía no ha pasado por ahí. Registrarlo no pide ningún
permiso ni enseña ninguna notificación: eso lo sigue decidiendo un botón con una
explicación delante.

**Lo que sigue sin haber, a propósito: no hay modo sin conexión.** No se guardan registros
para enviarlos luego. Una cola de evidencias pendientes chocaría de frente con dos reglas
del juego: un día se cierra una vez y no se reabre
([ADR-016](#adr-016--un-día-se-cierra-una-vez-y-no-se-reabre)), y un hábito se registra una
sola vez por día. Una foto hecha a las 23:58 que se sincroniza a las 00:03 tendría que
entrar en un día ya cerrado, o reabrirlo y reescribir hacia atrás la vida y la racha. Vale
más decir "no hay red, inténtalo cuando la tengas" que aceptar algo que después no se sabe
dónde poner.

**Coste aceptado.** Una pantalla más que mantener y un puñado de colores repetidos. Se
revisa si alguna vez hay una razón de peso para funcionar sin conexión, y esa razón traería
antes la conversación del párrafo anterior que la del tamaño de la caché.

---

## ADR-035 · Entrar con Google: solo identidad, y la cuenta sigue siendo de Kaizu

**Contexto.** El OAuth de Google lo apuntó la Fase 2 como objetivo opcional y lo fueron
aplazando cinco fases seguidas, siempre por el mismo motivo: no estuvo entre las tareas de
ninguna. [ADR-002](#adr-002--autenticación-jwt-propio) ya lo había contado entre el coste
asumido de no usar un proveedor gestionado, y `User.password_hash` es nullable desde la
primera migración justo para esto.

**Decisión.** Se implementa OpenID Connect contra Google, con el flujo de código
autorizado, pidiendo `openid email profile` y nada más. Kaizu **no guarda ninguna
credencial de Google**: canjea el código, lee quién es la persona y lo tira. No se pide
token de refresco porque no hay ninguna API de Google que consultar después.

Es la diferencia con [ADR-024](#adr-024--wearables-strava-sí-apple-health-y-google-fit-no-todavía):
allí el token se conserva —cifrado— porque hay que volver a preguntar cada hora. Aquí no
hay nada que volver a preguntar, así que no hay nada que cifrar ni que rotar. Por eso el
proveedor vive en `app/identity/` y no en `app/integrations/`: son dos cosas distintas.

**La cuenta sigue siendo de Kaizu.** Google es una forma de entrar, no el sitio donde vive
el usuario. El identificador que se guarda es el `sub` del `id_token` y no el correo,
porque el correo de una cuenta de Google puede cambiar y el `sub` no; y se guarda en una
columna de `user_account`, no en una tabla de identidades federadas. **Cuándo dejaría de
ser correcto**: el día que haya un segundo proveedor, o que una cuenta pueda tener dos
identidades del mismo. Hasta entonces, una tabla con como mucho una fila por usuario es un
JOIN en el camino del login a cambio de nada.

**Lo que se comprueba del `id_token`, y por qué se comprueba entero.** Firma contra el
JWKS de Google —cacheado una hora, que es lo que tarda en notarse una rotación—, emisor
(los dos que Google usa indistintamente), destinatario, caducidad y `nonce`. El código se
canjea de servidor a servidor, así que la especificación permitiría saltarse la firma; no
se hace, porque entonces la corrección de esto dependería de que nadie mueva nunca el flujo
a un sitio donde el token llegue por el navegador, y esa clase de suposición no sobrevive a
un refactor. El `nonce` viaja dentro del `state` firmado, así que no hay nada que guardar
en servidor entre la ida y la vuelta.

**El `state` se compara contra una cookie, no solo contra su firma.** Va firmado para que
no se pueda inventar, pero eso por sí solo no impide el CSRF: quien te manda un enlace
puede mandarte uno con *su* `state` legítimo dentro. Lo que ata la vuelta al navegador que
empezó es que el frontend lo guarde en una cookie `httpOnly` y lo devuelva; el backend
exige que los dos sean el mismo. Es la comprobación que en Strava hace la sesión —allí ya
hay una—, y aquí no puede hacerla nadie porque todavía no hay usuario.

**Un correo que Google no ha confirmado no entra.** El `id_token` trae `email_verified`, y
hay cuentas de Workspace donde es falso. Aceptarlas sería dejar que alguien reclame una
dirección que no ha demostrado tener, que es exactamente lo que el enlace de verificación
de la Fase 1 existe para impedir.

**Si el correo ya tiene cuenta, se vincula en vez de fallar.** No abre ninguna puerta
nueva: quien controla ese buzón ya podía entrar pidiendo un restablecimiento de contraseña.
Lo que evita es una pantalla sin salida —"ese correo ya existe"— delante de alguien que
acaba de demostrar que es suyo. La cuenta conserva su contraseña, y el correo pasa a contar
como verificado porque Google acaba de verificarlo.

**Una cuenta nueva no se crea sola, y esto es lo que más forma le da al flujo.** Google no
dice la edad ni acepta los términos por nadie, y Kaizu exige las dos cosas
([DECISIONS.md §6.1](DECISIONS.md)): 16 años y consentimiento explícito, con la casilla de
la evidencia aparte porque puede ser dato de salud. Así que el vaivén no termina en una
sesión sino en un **token de registro** de vida corta, firmado, con el `sub` y el correo ya
verificados dentro; la persona rellena lo que falta en `/crear-cuenta/google` y la cuenta se
crea entonces. El correo no viaja en ese formulario: si viajara, cualquiera podría darse de
alta con la dirección de otro.

**Dos tipos de token nuevos.** `oauth_state` y `registro`, en vez de reutilizar el de
acceso como hace el `state` de Strava. El motivo es concreto: el `sub` de Google es una
cadena de dígitos, igual que un id de usuario, y `decode_token` distingue por tipo. Sin
esa distinción, un token de registro presentado como `Bearer` abriría la cuenta cuyo id
coincidiera. Hay un test que lo intenta.

**Desvincular exige tener contraseña**, y por eso existe `set-password`: una ruta aparte de
"cambiar contraseña" —que pide la actual— y que se niega si ya hay una, para no ser el
atajo que salta esa comprobación. Sin contraseña, quitar Google es cerrarse la puerta desde
dentro, y el perfil ni siquiera pinta el botón.

**Lo que no se guarda.** La foto de perfil que Google ofrece. El avatar de Kaizu vive en su
bucket y se firma en cada lectura ([ADR-003](#adr-003--evidencia-en-almacenamiento-s3-compatible-región-ue)),
y una URL de terceros en la interfaz le cuenta a Google cada vez que alguien mira su propio
perfil. Por lo mismo, el logotipo del botón es un SVG en línea: pedirle la imagen a Google
en la pantalla de acceso le diría quién está a punto de entrar antes de que la persona lo
decida.

**Inerte sin credenciales**, como Sentry sin DSN: sin `GOOGLE_CLIENT_ID` y
`GOOGLE_CLIENT_SECRET` el botón no se pinta —lo dice el backend en `/auth/metodos`, no una
variable del frontend— y los endpoints responden que el método no está configurado.

**Coste asumido.** Google es ahora una dependencia de disponibilidad para quien entre por
ahí: si Google no responde, esa persona no entra. La mitigación es que nadie está obligado
a usarlo y que cualquiera puede ponerse una contraseña desde el perfil. Y una nota para el
día que exista la app de iOS: la App Store exige ofrecer "Iniciar sesión con Apple" a
quien ofrezca login social de terceros, así que ese día habrá que añadir un segundo
proveedor — que es, justamente, el disparador que convierte `google_sub` en una tabla.

**Lo que sigue sin estar.** No hay PKCE: con el flujo de código y `client_secret` en
servidor no aporta nada contra el ataque que previene, que es la interceptación del código
en un cliente público. Se añade el día que este flujo lo use un cliente que no pueda
guardar un secreto.

---

## ADR-036 · El límite de peticiones se cuenta en memoria, por IP, y solo por correo donde el daño es el correo

**Contexto.** Kaizu tenía frenos desde la Fase 3 —seis mensajes por hora en el tablón, un
cierre de día por día, un voto por propuesta— pero todos comparten un supuesto: que hay una
sesión detrás y una fila en la base de datos contra la que contar. Los endpoints que más
importa proteger son justo los que no la tienen. `login`, `signup` y `forgot-password` se
llaman sin credenciales, y hasta la Fase 8 no había nada delante: un script podía probar
diez mil contraseñas, o hacer que el servidor de correo de Kaizu mandase diez mil mensajes
a un buzón ajeno.

**Decisión.** Un contador de ventana deslizante en `app/core/ratelimit.py`, con una
dependencia por endpoint para los límites finos y un middleware con un techo general para
que ninguna ruta quede sin contador por olvido.

**En memoria del proceso, no en Redis.** Es la misma postura del resto del proyecto —no
contratar lo que todavía no hace falta— y tiene una consecuencia que conviene decir en voz
alta en lugar de descubrirla: con N procesos web el límite efectivo es N veces el
configurado, porque cada uno cuenta lo suyo. Sigue sirviendo para lo que se pone; nadie
prueba contraseñas a mano a doscientas por minuto. **Cuándo dejaría de ser correcto**: el
día que el número tenga que ser exacto entre réplicas, o que se quiera que el contador
sobreviva a un despliegue. Entonces se implementa un `_ContadorRedis` con la misma
interfaz y se cambia `RATE_LIMIT_BACKEND`, igual que con la moderación
([ADR-017](#adr-017--moderación-el-phash-se-implementa-el-clasificador-se-deja-enchufado)).

**Por IP, y no por cuenta.** Limitar el login por dirección de correo parece más fino y es
peor: le regala a cualquiera la forma de dejar fuera de su cuenta a otra persona sin más
que fallar su contraseña unas cuantas veces. Un bloqueo de cuenta que puede disparar un
extraño es una denegación de servicio con formulario. Hay un test que lo fija: agotar los
intentos desde una IP no impide que la dueña entre desde la suya.

**Salvo en `forgot-password`, donde sí se cuenta por dirección.** Ahí lo que se raciona no
es el acceso de nadie —quien tiene contraseña sigue entrando igual— sino cuántos mensajes
puede provocar un extraño hacia un buzón que no es suyo. Contar solo por IP dejaría que
una red de máquinas llenase una bandeja de entrada gastando cada una su propio cupo. Y no
revela nada de quién tiene cuenta: la respuesta neutra y el límite son los mismos exista o
no la dirección.

**`X-Forwarded-For` solo se lee contando saltos desde la derecha.** Esa cabecera la
escribe cualquiera. Creérsela entera es dejar que cada petición declare desde qué IP viene,
que es tanto como no tener límite; ignorarla detrás de un proxy es meter a todo internet en
un único contador y dejar a todo el mundo fuera a la vez. Los últimos
`TRUSTED_PROXY_HOPS` valores los ha escrito infraestructura propia, y el anterior es el
primero que el cliente no ha podido falsificar. Con **0 —el valor por defecto— la cabecera
no se mira en absoluto**, que es lo correcto en local y lo seguro si alguien despliega sin
leer esto. Poner un número mayor del real es peor que dejarlo a 0.

**La memoria está acotada.** Un diccionario que crece con cada IP nueva es el mismo ataque
que se quiere evitar, solo que contra el servidor. Al llegar al tope se purga lo caducado
y, si aún no baja, se vacía entero: un hueco de segundos en el conteo es preferible a un
proceso muerto por memoria.

**Lo que queda fuera del techo general**: `/health` y el webhook de Stripe. Los dos son
tráfico automático de alta frecuencia donde un 429 no protege de nada y sí apaga la
aplicación —el balanceador daría la réplica por muerta— o regala una suscripción, porque un
aviso de pago rechazado es un pago que Stripe reintenta y acaba dando por perdido
([ADR-031](#adr-031--el-webhook-es-la-única-fuente-que-enciende-premium)).

**Coste asumido.** Los tests corren con el contador apagado (`RATE_LIMIT_BACKEND=ninguno`)
y solo `test_ratelimit.py` lo enciende. Diez logins por cinco minutos es un número pensado
para una persona, y la suite entra y sale cientos de veces en un segundo; dejarlo puesto
haría fallar media suite por un motivo que no es el suyo. El riesgo —que se apague en
producción sin querer— se cubre con que el valor por defecto sea el contrario y con que
esté escrito aquí.

---

## ADR-037 · Las cabeceras de seguridad, y una CSP con nonce que se genera en el proxy

**Contexto.** Hasta la Fase 8 no había ni una cabecera de seguridad, ni en la API ni en la
web. Nada impedía empotrar Kaizu en un marco ajeno, ni que un navegador decidiera que una
respuesta "en realidad parece HTML" y la ejecutara.

**Decisión.** Cabeceras fijas en las dos mitades —middleware en FastAPI, `headers()` en
Next— y una política de contenido con nonce que genera `src/proxy.ts`.

**En la API la lista es corta a propósito.** Devuelve JSON y no ejecuta nada en el
navegador, así que lo que aporta es `nosniff`, `DENY` de marcos, una política de referente
que no filtre a un tercero URLs con códigos de invitación dentro, y `Cache-Control:
no-store` porque son datos personales. Va en un middleware y no endpoint a endpoint por un
motivo práctico: una cabecera que hay que acordarse de poner se olvida en la primera ruta
nueva. Envuelve también los errores.

**La CSP vive en su propio fichero, comentada directiva a directiva.** Es la única cabecera
de seguridad que puede romper la aplicación: dice qué se permite cargar y todo lo que no
esté declarado deja de funcionar sin avisar. Escondida como una cadena larga en la
configuración, el día que alguien añada una fuente o un iframe no sabrá dónde mirar.

**El nonce se genera en el proxy porque es el único sitio donde se puede.** Tiene que ser
distinto en cada petición, y `proxy.ts` es el punto por el que pasan todas las navegaciones
antes de que se pinte nada. La cabecera se escribe **dos veces**, y no es un descuido: en
la petición, para que Next lea el nonce de ahí y se lo ponga a sus propios scripts, y en la
respuesta, para que el navegador la haga cumplir. Sin la primera, con `strict-dynamic` no
se ejecutaría ningún script y la pantalla saldría en blanco. Está comprobado contra el
build de producción: el nonce de la cabecera es el mismo que llevan los scripts del HTML, y
no queda ninguno inline sin él.

**`strict-dynamic` en lugar de una lista de rutas.** Mantener a mano la lista de ficheros
de script que Next genera es mantener algo que cambia en cada build. Con `strict-dynamic`
se confía en lo que lleva nonce y en lo que eso cargue: los chunks los pide el propio
bootstrap de Next, así que heredan la confianza sin declararlos.

**Dos concesiones, y qué cuesta cada una.** `style-src 'unsafe-inline'`: React escribe los
`style={{…}}` de los componentes como atributos inline y no hay forma de darles un nonce;
sin esto, media interfaz se pinta sin colores. Quien solo puede inyectar CSS puede afear la
página o tapar un botón, no ejecutar código ni leer la sesión. Y `img-src … https:`
mientras no haya `NEXT_PUBLIC_MEDIA_ORIGIN`: la evidencia llega por URL firmada de un
bucket cuyo origen no existe hasta que haya proveedor contratado
([ADR-003](#adr-003--evidencia-en-almacenamiento-s3-compatible-región-ue)), y cerrar la
directiva a ciegas dejaría la evidencia sin verse en el primer despliegue. Declarada la
variable, la política se cierra a ese origen y a ninguno más.

**Lo que la CSP compra de verdad** no es tapar un agujero conocido —React escapa lo que
pinta— sino que `connect-src 'self'` convierta un futuro XSS en un incordio en vez de en
una fuga: el script inyectado no tiene a dónde mandar lo que robe. Y `form-action 'self'`,
que impide reapuntar el formulario de la contraseña a un servidor ajeno.

**HSTS apagado fuera de producción**, en las dos mitades. El navegador recuerda esa
cabecera por dominio, y un `localhost` marcado como solo-HTTPS es una tarde perdida en el
siguiente proyecto que use ese puerto. Sin `preload`: entrar en la lista de los navegadores
es fácil y salir tarda meses, y no se pide para un dominio hasta saber que ningún
subdominio va a necesitar HTTP.

**Comprobado automáticamente desde la Fase 9.** Lo que aquí se verificó a mano tiene ahora
suite propia en las dos mitades: `tests/test_cabeceras.py` en la API, y en el frontend
`tests/servidor/csp.test.ts` —directiva a directiva— más
`tests/e2e/politica-de-contenido.spec.ts`, que corre contra el build de producción y
comprueba en un navegador de verdad lo que ningún test unitario puede: que los scripts de
Next se ejecutan con su nonce, que un manejador inyectado no, y que `connect-src` corta la
salida hacia cualquier servidor que no sea la API
([ADR-039](#adr-039--la-suite-del-frontend-dos-entornos-en-vitest-y-un-navegador-de-verdad-para-lo-que-solo-se-ve-ahí)).
El runbook de [DEPLOY.md](DEPLOY.md) sigue recogiendo la comprobación del despliegue real,
que es la que depende de las variables que aquí no se conocen.

---

## ADR-038 · Borrar la cuenta se confirma con la credencial que esa cuenta tenga

**Contexto.** [ADR-007](#adr-007--privacidad-por-defecto) hizo que borrar la cuenta borre
de verdad: filas y objetos del bucket. Por eso pedía la contraseña, que es lo correcto para
una acción irreversible. La Fase 7 abrió las cuentas que se crean con Google y **no tienen
contraseña ninguna** ([ADR-035](#adr-035--entrar-con-google-solo-identidad-y-la-cuenta-sigue-siendo-de-kaizu)),
y nadie ató los dos cabos: para borrarse había que ponerse antes una contraseña. Un derecho
del RGPD detrás de un trámite que existía por un descuido.

**Decisión.** El borrado exige volver a demostrar la identidad, y se acepta la prueba que
esa cuenta tenga: la contraseña si la hay, y si no, otro vaivén con Google. Son la misma
prueba —que quien está delante controla la credencial con la que se entra aquí— y protegen
de lo mismo, que no es un desconocido en internet sino el portátil que se ha quedado
abierto.

**Cuál toca lo decide la cuenta, no quien pide el borrado.** Con contraseña se pide la
contraseña, y solo si no hay ninguna vale Google. Dejar elegir sería dejar que quien tiene
las dos se salte la que no conoce.

**El vaivén de confirmación vuelve por la pantalla de vincular**, `/perfil/google`, y no
por una propia. No es por ahorrar código: cada URI de redirección hay que declararla una a
una en la consola de Google, exacta, y la que se olvide falla solo en producción. Lo que
distingue un vaivén del otro viaja **firmado dentro del `state`** en el backend y en una
cookie `httpOnly` en el frontend, nunca en la URL: ahí lo podría cambiar quien pegase el
enlace, y convertir un "vincular" en un "borrar la cuenta" es exactamente el ataque que el
`state` existe para impedir.

**Se compara el `sub`, no el correo**, por lo mismo que en ADR-035: el correo de una cuenta
de Google puede cambiar y el `sub` no. Quien pasa por Google con **otra** cuenta —el caso
del ordenador compartido, donde la sesión de Google que hay puesta no es la suya— no
confirma nada, aunque el correo cuadre.

**La confirmación escrita se pide antes de salir hacia Google.** Al volver ya no habría
dónde pedirla, y encadenar "escribe BORRAR" después de un redirect externo es pedirle a
alguien que confirme dos veces algo que ya decidió.

**Lo que no cambia.** El caso "ni contraseña ni Google" no debería existir —toda cuenta se
crea con una de las dos— y si aparece se registra como error y **no** se borra: una cuenta
que no se puede confirmar es un dato corrupto, y lo que no se hace con un dato corrupto es
borrar sin comprobar nada.

---

## ADR-039 · La suite del frontend: dos entornos en Vitest y un navegador de verdad para lo que solo se ve ahí

**Contexto.** Al cerrar la Fase 8 el backend tenía cuarenta y pico suites y el frontend
ninguna. No era un descuido de una fase: se arrastraba desde la Fase 0. Y no era un
problema abstracto, porque las dos piezas más delicadas que se habían escrito hasta
entonces —la política de contenido con nonce y el vaivén de borrado de cuenta— quedaron
verificadas **a mano**, y las dos fallan en silencio: una CSP rota deja la aplicación en
blanco solo en el build de producción, y una relajada sigue funcionando exactamente igual.

**Decisión.** Vitest con dos proyectos —Node para lo que solo corre en el servidor, jsdom
para los componentes— y Playwright con un solo navegador para lo que ningún simulador
puede decir.

**Dos entornos y no uno, aunque cueste una línea de configuración más.** El proxy, el
cliente de la API y la sesión en cookies corren en Node en producción, con el `fetch`, los
`Headers` y el `Response` de Node. Probarlos dentro de jsdom es probarlos contra otras
implementaciones de las mismas interfaces, y lo que se acaba afirmando es que el test pasa,
no que el código funciona. El corte no es "servidor y cliente" en abstracto: es qué runtime
tiene delante cada fichero.

**Los tests de navegador corren contra `next start`, nunca contra `next dev`.** En
desarrollo la política lleva `unsafe-eval` y `strict-dynamic` no apreta; una CSP rota en
producción pasaría el test sin enterarse. Cuesta un build de dos minutos en CI y es la
única versión de la comprobación que significa algo.

**Un backend de mentira en un puerto, no interceptación desde el navegador.** Es la
consecuencia de [ADR-002](#adr-002--sesión-jwt-en-cookies-httponly-no-en-localstorage): el
frontend habla con la API desde el servidor —Server Components y Server Actions— y lo que
Playwright puede interceptar es solo lo que sale del navegador. Así que se levanta un
servidor de verdad, en JavaScript plano y sesenta líneas, y se arranca Next apuntándole.

**Ese doble no imita las reglas de negocio, y es deliberado.** Contesta lo mínimo para que
cada pantalla se pinte. Qué contraseña vale, cuándo caduca un token y cuánta vida se pierde
son preguntas del backend y ya tienen sus suites allí; duplicarlas aquí sería mantener dos
versiones de lo mismo, y la de mentira siempre acaba discrepando de la de verdad sin que
nadie se entere. Lo único que el doble distingue son dos cuentas —una con contraseña y otra
que solo tiene Google—, porque esa diferencia es justo lo que el frontend tiene que tratar
distinto ([ADR-038](#adr-038--borrar-la-cuenta-se-confirma-con-la-credencial-que-esa-cuenta-tenga)).

**Un solo navegador.** Lo que se prueba es la aplicación y su política, no las diferencias
entre motores. Firefox y WebKit triplicarían el paso de CI para volver a comprobar lo mismo;
el día que aparezca un fallo específico de un motor, ese día se añade.

**Qué se prueba y qué no.** Se prueba lo que falla en silencio: la CSP directiva a
directiva y contra un navegador que la hace cumplir; el proxy —a dónde deja llegar, cuándo
renueva el token, qué peticiones ni siquiera ve—; qué significa cada código de error en el
DAL, que es la diferencia entre una pantalla vacía y echar a alguien fuera; y los dos
caminos del borrado de cuenta. No se prueba que un componente pinte el `div` que pinta: los
tests de componente miran lo que no se ve en una captura —que la etiqueta esté atada al
campo, que un error se anuncie con `alert` y un aviso con `status`, que las barras del HUD
digan su valor y no solo un ancho en porcentaje— porque eso es lo que un refactor de
estilos rompe sin que nadie lo note.

**Lo que no se puede afirmar desde aquí, y se dice en el test.** `cache()` de React solo
deduplica dentro del render de Next, así que un test fuera de ese contexto no puede
comprobar que el layout raíz y el de la aplicación comparten la llamada al perfil. Lo que
sí se comprueba es su condición: que las dos piden la misma URL con el mismo token. Es
menos de lo que uno querría y más honesto que una aserción que pasa por el motivo
equivocado.

---

## ADR-040 · La dirección de la API se resuelve en un sitio, y sin ella el build de producción se para

**Contexto.** Un formulario de acceso enseñando *"No se pudo contactar con la API en
http://localhost:8000: TypeError: fetch failed"* con la API levantada y escuchando. El
`.env` del proyecto la tenía en otro puerto; el frontend no leyó la variable y cayó en un
valor por defecto escrito a mano. Dos fallos distintos con el mismo síntoma, y ninguno de
los dos daba señal hasta que alguien intentaba entrar.

**Decisión.** `lib/entorno.ts` resuelve la dirección una vez; el cliente, la CSP y el proxy
la leen de ahí. En desarrollo sigue habiendo un valor por defecto, con aviso por consola.
En producción no lo hay: si falta la variable, el build falla.

**Tres copias del mismo valor por defecto eran tres formas de divergir.** Y la peor no es
la obvia. El cliente decide a qué servidor se llama y la CSP decide a cuál *se puede*
llamar ([ADR-037](#adr-037--las-cabeceras-de-seguridad-y-una-csp-con-nonce-que-se-genera-en-el-proxy)):
si esas dos copias dejan de coincidir, la aplicación arranca, se pinta entera y el
navegador bloquea todas las peticiones sin más rastro que una línea en su consola. Leerlo
de un solo sitio lo hace imposible por construcción y no por que nadie se despiste.

**En producción no hay valor por defecto razonable.** `localhost` allí es la garantía de
que nada funciona, y como la variable se incrusta al compilar, el fallo aparecería en el
navegador de la primera persona que entrase y no en el despliegue. Es el mismo criterio
que ya se aplica a las variables del §6 pre de [DEPLOY.md](DEPLOY.md), con una diferencia
a favor: esta sí se puede detectar desde el repositorio, así que se detecta.

**El error que ve la persona y el que ve quien lo puede arreglar son distintos.** El
mensaje de pantalla no lleva `TypeError: fetch failed` —no le dice nada a quien lo lee— ni
la URL de la API, que en producción es un detalle interno que se le estaría contando a
cualquiera capaz de provocar el fallo. El detalle técnico va al log del servidor, que es
donde sirve. En desarrollo sí va en pantalla, con la causa más probable dicha en voz alta,
porque ahí quien lo lee es quien puede arreglarlo.

**`make dev` como parte del arreglo, no como comodidad.** El fallo original era arrancar la
web sin la API, y eso era fácil porque cada una vivía en su terminal. Un target que levanta
las dos junto a Postgres y MinIO quita la ocasión de olvidarlo; `make api` y `make web`
siguen existiendo para quien quiera los procesos separados.

---

## ADR-041 · Sin proceso en segundo plano, el worker se dispara desde fuera, y el tick recupera las horas perdidas

**Contexto.** El primer despliegue real se hizo en el plan gratuito de Render, que no
ofrece background workers. `app.worker.scheduler` necesita un proceso vivo, así que no
corría en ninguna parte y **el cierre de día no ocurría**: nadie perdía vida por fallar,
nadie la ganaba por cumplir y las rachas no avanzaban. La aplicación se abría, se navegaba
y parecía sana. Es el peor fallo posible de este sistema, porque no produce ningún error:
simplemente no pasa nada.

**Decisión.** `POST /api/v1/cron/tick`, protegido por una clave de 32 caracteres mínimo,
ejecuta lo que el planificador haría en una hora. Un cron de GitHub Actions lo llama cada
hora (`.github/workflows/cron.yml`). **No sustituye al worker**: donde hay proceso propio,
ese sigue siendo el camino y el endpoint queda inerte —sin `CRON_SECRET_KEY` responde 404—.

**Lo que hace que esto no sea un worker de mentira es la recuperación de huecos.** Los jobs
de barrido deciden a quién tocan mirando qué zonas horarias cruzan *ahora* su hora local
(DECISIONS.md §3), y un cron externo no es puntual: el de GitHub Actions se retrasa con
frecuencia y a veces se salta una ejecución entera. Llamarlos con el reloj de ahora dejaría
sin cerrar el día de quien cruzó su corte durante el hueco, y —esto es lo grave— sin nada
que lo señalase. Por eso cada tick lee hasta dónde llegó el anterior, en la fila de
`heartbeat` que ya existía desde la Fase 0, y repite el barrido hora a hora hasta ponerse al
día. La idempotencia de `record_run` es lo que permite hacerlo sin miedo a duplicar daño.

**Con tope, porque una petición HTTP no es un backfill.** Volver de una caída de tres días
no puede ser un barrido de setenta horas dentro de una petición: se cubren las últimas
`CRON_MAX_CATCHUP_HOURS` (seis por defecto) y lo que quede más atrás lo arrastra el propio
`close_day`, que ya recorre los días pendientes de cada usuario la siguiente vez que cruza
su corte.

**Síncrono aunque tarde.** Responder 202 y seguir por detrás dejaría al cron sin forma de
saber si el cierre llegó a ocurrir, que es exactamente el fallo que esta pieza existe para
evitar. La respuesta lleva el detalle de qué hizo cada job y no un `{"ok": true}`, por lo
mismo: un 200 sin ningún día cerrado teniendo usuarios activos es un worker roto que por
fuera parece sano, y ese detalle es lo único que permite notarlo desde el registro de
Actions. El workflow falla —y GitHub avisa por correo— cuando la respuesta no es 200, lo
que cubre además la alerta que pide [DEPLOY.md §8](DEPLOY.md).

**La clave se pide larga y se compara en tiempo constante.** Detrás de esta ruta está el
cierre de día: quien la tenga puede provocar daño, curación y avance de rachas a destiempo
para todo el mundo a la vez. Con menos de 32 caracteres la ruta no se habilita y el arranque
lo deja dicho en el log — una clave de conveniencia aquí es peor que no tener la función.

**Lo que este ADR no arregla.** GitHub apaga los cron de los repositorios sin actividad
durante 60 días, y la API gratuita se sigue durmiendo entre ticks. Las dos cosas son
razones para pasar al worker de `render.yaml` en cuanto haya alguien usando esto; esta
pieza es lo que sostiene el juego mientras tanto, no el destino.


---

## ADR-042 · El reto empieza el día siguiente a aceptarlo

**Contexto.** PROJECT.md decía que el plazo de un reto arranca al aceptar, y el código lo
hacía literal: `inicio` era el día en curso de quien acepta. Probándolo como usuario salen
tres formas de que el primer día no sea igual para los dos:

- El retador puede tener registrado su hábito de esta mañana, de antes de que existiera el
  reto. Cuenta, y empieza con un día hecho sin haber competido.
- Quien acepta a las once de la noche tiene un primer día de una hora.
- Un hábito elegido hoy cuenta desde mañana (DECISIONS.md §2.4). Si alguno de los dos compite
  con uno recién activado, el primer día es imposible para él: el máximo real de un reto de
  siete días era seis, y el marcador decía «0 / 7».

**Decisión.** `inicio` es el día siguiente, en el calendario de quien acepta. Es la misma
regla que ya rige el resto del juego: los cambios en la lista de hábitos entran en vigor al
día siguiente y el descanso se pide con un día de antelación, por el mismo motivo — que nada
de lo que se decide hoy pueda cambiar el resultado de hoy.

**Lo que cuesta.** Un día de espera entre aceptar y empezar, que la pantalla explica al
aceptar. A cambio, los dos arrancan el mismo día, desde cero y con el día entero por delante.


---

## ADR-043 · El día de juego termina a la hora de corte, no a medianoche

**Contexto.** DECISIONS.md §3 pone el corte a las 04:00 locales para que quien registra su
lectura a la 01:30 no sea penalizado: lo vive como «anoche». El cierre se hacía a las 04:00,
pero `local_today` cambiaba de día a las 00:00, y todo lo que decide «qué día es» —registrar,
deshacer, «Hoy», el día de la pareja y del clan, la fecha de una actividad de Strava— lo usa.
El registro de la 01:30 caía en el día siguiente y el de la noche se cerraba como fallado dos
horas y media después. El corte retrasaba el daño, pero no daba ninguna gracia; comprobado
con un test a las 01:30 de Madrid: 0 de 1 y −20 de vida por un hábito hecho.

**Decisión.** El día de juego de un instante es su día local restando `DAY_CLOSE_HOUR_LOCAL`
horas de reloj de pared (`local_game_date`), y `local_today` es el día de juego de ahora. El
invariante sale por construcción: el día termina exactamente cuando se cierra, sea cual sea
la hora de corte configurada. `local_date` sigue siendo el día de calendario, para lo que de
verdad es de calendario.

**Lo que se nota.** Entre las 00:00 y las 04:00, «Hoy» enseña todavía el día anterior, que es
lo que dice el perfil («el corte es a las 4 de la madrugada»). Los tests que calculaban «hoy»
con `date.today()` o con la fecha UTC fallaban en esa franja; usan ahora el día de juego, y la
suite se ha pasado con el reloj congelado a varias horas de madrugada.

---

## ADR-044 · Una sola pantalla con sesión, y todo en cristal sobre una escena

**Contexto.** Tras ir retirando piezas (pago, economía, Strava, catálogo comunitario, jurado,
aplausos), la web seguía teniendo diecisiete pantallas con sesión para algo que se usa de una
forma: abrirla, ver qué toca hoy, marcarlo y ver cómo va el año. El diseño nuevo pide eso y nada
más —un resumen anual como el de GitHub, la fecha y las tareas de hoy, y un calendario— y una
pantalla de acceso con cuatro fondos pintados y un panel de cristal.

**Decisión.**

- **El panel (`/dashboard`) es la única pantalla con sesión.** Se borran del frontend hábitos,
  catálogo, boleta, analítica, compañero, clan, liga, retos, logros, avisos, moderación, perfil,
  la boleta pública `/b/<slug>` y la pantalla de bloqueo. **El backend no se toca**: sus rutas
  siguen vivas y probadas, y volver a poner una pantalla no exige rehacer nada debajo.
- **Las tareas se crean en el propio panel** con dos datos: nombre y cómo se demuestra (solo
  marcarla, nota, foto o vídeo). El criterio de éxito que el backend exige se deduce de eso, y
  el resto —días, métrica, dificultad— va con los valores por defecto. Cuentan desde mañana,
  como siempre, y el panel lo dice.
- **El historial sale de la boleta de 365 días más `/dia`.** La serie de la boleta solo tiene
  días cerrados; hoy se añade en vivo para que marcar una tarea mueva el resumen y el
  calendario sin esperar al cierre. Si la boleta falla, el panel se pinta con hoy solo.
- **Lo que no se puede quitar sin dejar a alguien atrapado vive en un desplegable de cuenta**:
  salir, descargar los datos, borrar la cuenta (ADR-038, mismas dos rutas) y dar o retirar el
  consentimiento de evidencia, que sin él una tarea con foto no se puede completar. La vuelta
  de Google sigue en `/perfil/google` porque es la URI declarada en la consola de Google; ahora
  devuelve al panel.
- **Sistema visual: cristal sobre escena** (sustituido por
  [ADR-047](#adr-047--papel-tinta-y-un-solo-color-en-lugar-de-cristal-sobre-una-escena)). Cuatro imágenes (`public/escenas/`), cada una con
  su velo de color medido para que el texto blanco se lea encima. La escena es una por sesión:
  `proxy.ts` la sortea cuando no hay ninguna y la guarda en la cookie `kaizu_escena` (30
  días, como el refresh), el layout raíz la lee, y salir la cambia por otra distinta. Al
  principio se sorteaba en cada render, y como añadir una tarea refresca la página, cada
  tarea nueva cambiaba el fondo. No hay modo claro ni oscuro; los tokens
  de `globals.css` conservan sus nombres y cambian de valor, de modo que los componentes no
  se han enterado del cambio.
- **La pantalla sin red sigue siendo una** (ADR-034), pero ya no va sola: el service worker
  guarda también una copia ligera de la escena del cielo, que es su fondo, y la sirve desde la caché cuando la
  red falla. Es la única petición que no es una navegación y que contesta él.

**Lo que cuesta.** Lo que el backend sabe hacer y ya no tiene pantalla: editar o desactivar una
tarea, el catálogo, la métrica, la boleta imprimible y compartida, la analítica, toda la capa
social, cambiar la zona horaria o la contraseña y vincular Google. Los originales de las escenas
son pequeños (735–960 px de ancho) y a pantalla completa se veían borrosos. Se han escalado
×4 con Real-ESRGAN (modelo general `x4plus`: el de ilustración aplanaba la textura de óleo
en manchas) y se guardan a 2560 px; el optimizador de Next las reduce a cada pantalla a
calidad 85. Son detalle reconstruido, no fotografiado: si aparecen los originales a más
resolución, sustituyen a estos. La pantalla sin red lleva su propia copia a 1280 px, para no
precachear un megabyte al instalar el service worker. El cielo, además, está recortado por la derecha para que el
torii caiga en el centro exacto de la imagen: en el original estaba al 47,6 % y quedaba
descolgado detrás del panel, que sí está centrado. Las páginas que Next compila como estáticas
(recuperar la contraseña, el 404) llevan la escena que tocó al compilar.

---

## ADR-045 · Agenda por días: tareas sueltas con fecha, fuera del juego

**Contexto.** El panel enseñaba el calendario, pero tocar un día solo decía cómo había ido.
Se pide poder elegir un día y agendar en él tareas que aparezcan en el panel de al lado. Lo
único que existía eran las tareas de cada día —hábitos—, que se repiten a diario, empiezan
a contar mañana y piden evidencia.

**Decisión.**

- **Una tabla nueva, `tarea_agendada`**: persona, fecha, texto (120 caracteres) y cuándo se
  tachó. Nada de recurrencia, evidencia ni dificultad: es una agenda.
- **No entra en el juego.** Ni XP, ni vida, ni racha, ni el resumen del día que cierra el
  worker. El juego descansa en la evidencia y en que la lista no se cambie a última hora
  (DECISIONS.md §2.4); una tarea que se escribe y se tacha en el mismo minuto, para el día
  que se quiera, rompería las dos cosas. Por lo mismo, quedarse sin vida no la bloquea.
  *Sin juego desde ADR-046, el resumen anual y el calendario sí las cuentan
  ([ADR-048](#adr-048--el-año-y-el-calendario-cuentan-también-las-agendadas)).*
- **Reglas mínimas, todas del backend y con el día de juego (ADR-043)**: no se agenda en un
  día pasado ni a más de un año, no se tacha lo que aún no ha llegado, veinte por día como
  mucho, y quitar se puede siempre.
- **En el panel, el día elegido manda.** `PanelDia` guarda el día y el mes del calendario y
  los comparte con el panel de la izquierda, que enseña la fecha, las tareas agendadas y el
  formulario. Hoy enseña además las de cada día y cuenta las dos clases juntas. El
  formulario es uno solo: «solo este día» agenda; las opciones de «cada día» crean un
  hábito y solo se ofrecen mirando hoy, porque empiezan mañana sea cual sea el día elegido.
  La agenda llega entera en la carga (un año atrás y un trimestre adelante, lo que el
  calendario deja recorrer), así que cambiar de día no pide nada al servidor.
- **Es de la persona**: se borra con la cuenta (`ON DELETE CASCADE`) y sale en la
  exportación JSON bajo `agenda`. Es una clave nueva, no un cambio de las existentes, así que
  la versión del formato no sube.

**Lo que cuesta.** Dos clases de tarea con reglas distintas en la misma lista: una pide
evidencia y cuenta para la vida, la otra se tacha con un toque y no cuenta. La interfaz lo
dice con una línea bajo cada una («Con una foto», «Agendada»), pero la diferencia existe.
Las agendadas no se pueden editar ni mover de día: se quitan y se agendan otra vez.

---

## ADR-046 · Fuera el juego: sin vida, XP, niveles, rachas, ligas, retos ni insignias

**Contexto.** Kaizu nació como app de hábitos gamificada: vida que bajaba al fallar y
bloqueaba la cuenta a 0, XP con multiplicador de dificultad, 50 niveles en 5 ligas, rachas,
temporadas semanales, retos entre dos, insignias y propuestas de ajuste de dificultad. Con el
panel como única pantalla (ADR-044) y la agenda por días (ADR-045), se pide quitar todo lo que
haga que parezca un juego.

**Decisión.** Se retira de punta a punta, no solo de la pantalla:

- **Backend.** Fuera `core/scoring.py`, las insignias, la dificultad adaptativa, las ligas y
  los retos, con sus routers, servicios, esquemas, avisos y trabajos del worker. Fuera
  `/progreso` y `/meta/game-rules`. La dependencia `UnblockedUser` desaparece: sin vida no
  hay bloqueo, y lo que protegía pasa a pedir solo el correo confirmado (`VerifiedUser`).
- **Base de datos** (migración `c6f19a7d2e48`): se borran `user_achievement`, `challenge`,
  `season`, `season_entry` y `habit_suggestion`; las columnas de vida, XP, nivel, racha y
  bloqueo del usuario; la vida, racha y bonus del cierre de día; el XP de cada registro y la
  dificultad de hábitos y plantillas. Los avisos de tipos retirados se borran. El
  `downgrade` recrea el esquema, no los datos.
- **El cierre de día se queda**, pero solo anota cuántos hábitos tocaban y cuántos se
  cumplieron: es lo que pintan el resumen anual y el calendario.
- **La evidencia se queda.** No es juego sino verificación —el principio «evidencia sobre
  intención» de PROJECT.md §1 no dependía del XP—, y con ella la moderación.
- **La exportación** pierde las claves del juego y sube a la versión 2 del formato.
- **En la pantalla**, el resumen anual enseña días completos, tareas hechas y porcentaje de
  cumplimiento en lugar de racha, mejor racha, vida y nivel.

**Lo que sigue en pie y nació por el juego.** Tres reglas de la lista de hábitos se escribieron
para que no se pudiera hacer trampa con la puntuación: una tarea diaria nueva empieza a contar
mañana, activar o desactivar tiene un cooldown de 7 días, y solo una tarea diaria puede ir sin
evidencia. Se mantienen porque protegen que el historial diga la verdad —un día no cambia
mientras está en marcha— y la última, la identidad de producto de ADR-028. Si estorban sin
puntuación detrás, quitarlas es cambiar `core/game.py` y `services/habits.py`.

**Lo que cuesta.** Lo que se borra no vuelve: el XP, los niveles, las rachas y la vida de cada
cuenta desaparecen en la migración. DECISIONS.md §2 se conserva como registro de un balance
que ya no se aplica.

---

## ADR-047 · Papel, tinta y un solo color en lugar de cristal sobre una escena

**Contexto.** El cristal sobre escena de ADR-044 no ha convencido. Cuatro pinturas detrás de
todo obligaban a texto blanco, velos de color medidos a ojo, sombras de texto y una escala del
año hecha de opacidades del blanco, porque cualquier color propio chocaba con alguna de las
cuatro. El resultado era bonito en la pantalla de acceso y cansado en el panel, que es donde se
pasa el rato. Se pide rehacer el diseño; la propuesta gráfica se aprobó antes de tocar código.

**Decisión.**

- **Papel, tinta y un solo color.** Fondo cálido `#f4f2ec`, tarjetas blancas con un borde de
  1 px, texto en tinta `#17181c` con dos grises que pasan 4,5:1 sobre las dos superficies, y
  un índigo `#2c4a9a` reservado para lo que significa progreso: la casilla marcada, el día
  completo, la barra del día y el botón que suma. Sin sombras salvo en el menú de la cuenta,
  que va encima de las tarjetas. Los nombres de los tokens de `globals.css` no cambian; la
  utilidad `cristal` pasa a llamarse `tarjeta`.
- **La escala del año es índigo** (`--nivel-0` … `--nivel-4`), mezclas del índigo con el gris
  del papel. La comparten el resumen y el calendario. En el calendario los dos niveles más
  densos llevan el número en blanco; los días por llegar van con borde y sin relleno.
- **El panel se reordena por uso.** A la izquierda, hoy: «Hoy», el día de la semana y el número
  en grande, y una barra con un tramo por tarea. A la derecha, el año y debajo el mes. En el
  móvil, el mismo orden de arriba abajo. El panel pasa a `max-w-7xl` para que la rejilla del
  año quepa entera sin desplazarse.
- **Botones:** el primario es tinta (entrar, dar por hecha una tarea); el de marca, índigo, se
  usa para añadir. Los controles tienen radio de 12 px y 44 px de alto como mínimo; las
  casillas son cuadradas, con un borde `--borde-control` que da 3:1 sobre el blanco.
- **La pantalla de acceso se parte en dos** en escritorio: un bloque índigo con el lema y una
  rejilla decorativa a la izquierda, el formulario sobre el papel a la derecha. En el móvil
  queda solo el símbolo encima. Las etiquetas de los campos van a la vista, encima.
- **Fuera las escenas de punta a punta:** las imágenes de `public/escenas/`, `lib/escenas.ts`,
  `Fondo.tsx`, la cookie `kaizu_escena` del proxy y de `borrarSesion`, y la copia del cielo que
  guardaba el service worker (la caché sube a `kaizu-v5`). La pantalla sin red vuelve a ser
  una página sola, con los colores nuevos copiados dentro.
- **El símbolo es macizo** y toma el color del texto: tinta en el panel, blanco sobre el
  índigo. El contorno oscuro que llevaba era para despegarlo de las fotos.

**Lo que cuesta.** La cookie `kaizu_escena` de quien ya tenía sesión no se borra: nadie la lee
y caduca sola a los 30 días. Los iconos de la app instalada (`icono-*.png`) no se han
rehecho; el color de la barra y de la pantalla de arranque sí cambia, y Android lo toma del
manifiesto la próxima vez que lo actualice. No hay modo oscuro: es lo siguiente que pediría
este sistema, y cabe cambiando los valores de `:root` bajo `prefers-color-scheme`.

---

## ADR-048 · El año y el calendario cuentan también las agendadas

**Contexto.** En la QA del 9 de diciembre de 2026, con una tarea de cada día y una agendada
hechas, el panel decía «2 de 7 hechas» y, al lado, el resumen del año «1 tarea hecha · 33 %».
El panel de hoy cuenta las dos clases juntas desde ADR-045; el año y el calendario leían solo
la boleta, que guarda las de cada día. ADR-045 dejó fuera las agendadas porque se escriben y
se tachan en el mismo minuto y eso habría roto la puntuación. ADR-046 quitó la puntuación.

**Decisión.** El historial que pintan el año y el calendario suma a cada día las agendadas
de ese día: tocaban todas, y cuentan como hechas las tachadas. Se hace en el frontend
(`construirHistorial`), con la agenda que el panel ya pide entera al cargar; el backend y la
boleta no cambian. Solo hasta hoy: lo agendado para días que no han llegado aún no ha podido
hacerse, y contarlo bajaría el cumplimiento. El resumen de un día pasado dice «hiciste 1 de 3
tareas» en lugar de «de las de cada día».

**Lo que cuesta.** El cumplimiento ya no mide solo la constancia con las tareas de cada día:
un día con muchas agendadas pesa más. Y la agenda llega con un tramo fijo (trece meses atrás),
así que el año depende de que ese tramo cubra las 53 semanas de la rejilla; si se acorta, los
días más viejos dejarían de contar las suyas.

---

## Decisiones que siguen abiertas

Las de producto siguen en [DECISIONS.md §9](DECISIONS.md#9-decisiones-abiertas). Técnicas
pendientes tras la Fase 8:

- **Contador de peticiones compartido entre réplicas** — hoy vive en memoria de cada
  proceso, con la consecuencia dicha en
  [ADR-036](#adr-036--el-límite-de-peticiones-se-cuenta-en-memoria-por-ip-y-solo-por-correo-donde-el-daño-es-el-correo):
  el límite efectivo se multiplica por el número de procesos. La interfaz está lista para
  un backend Redis; hace falta el día que haya más de una réplica y el número tenga que ser
  exacto.
- **`TRUSTED_PROXY_HOPS` en el despliegue real** — el valor por defecto es 0 y solo se sabe
  el correcto cuando se sepa qué hay delante de la API. Está en el runbook de
  [DEPLOY.md](DEPLOY.md) como paso obligatorio: con el número mal, el límite por IP cuenta
  a todo el mundo junto o se cree lo que diga el cliente.
- **`NEXT_PUBLIC_MEDIA_ORIGIN`** — mientras no esté, la política de contenido acepta
  cualquier origen `https:` para imágenes y vídeo. Se cierra en cuanto se sepa el dominio
  del bucket ([ADR-037](#adr-037--las-cabeceras-de-seguridad-y-una-csp-con-nonce-que-se-genera-en-el-proxy)).
- **Cobertura del frontend más allá del núcleo** — la Fase 9 cubrió lo que falla en
  silencio ([ADR-039](#adr-039--la-suite-del-frontend-dos-entornos-en-vitest-y-un-navegador-de-verdad-para-lo-que-solo-se-ve-ahí)):
  la política de contenido, el proxy, la sesión, el DAL, las acciones de identidad y perfil
  y los dos caminos del borrado. Las pantallas de comunidad, integraciones y premium siguen
  sin tests propios; se cubren cuando se toquen, no de golpe.

- **Proveedor de hosting** — **resuelto el 8 de septiembre de 2026**: frontend en Vercel,
  API en Render (gratuito, Frankfurt) y Postgres en Neon (gratuito permanente, Frankfurt).
  El Postgres es de Neon y no de Render porque el gratuito de Render se borra a los 90
  días. El worker que el plan gratuito no da lo cubre el disparador externo
  ([ADR-041](#adr-041--sin-proceso-en-segundo-plano-el-worker-se-dispara-desde-fuera-y-el-tick-recupera-las-horas-perdidas));
  lo que sigue abierto es el paso a un plan que no duerma
  ([DEPLOY.md §6 quinquies](DEPLOY.md)).
- **R2 vs S3** — la decisión de región ya está tomada; el proveedor concreto se confirma al crear el
  bucket de producción.
- **Proveedor de clasificación de contenido** — el punto de conexión está escrito
  ([ADR-017](#adr-017--moderación-el-phash-se-implementa-el-clasificador-se-deja-enchufado));
  falta elegir entre Rekognition, Cloudflare Images y Hive, que es una decisión de coste.
  No lo resuelve la verificación de plausibilidad de Fase 4
  ([ADR-026](#adr-026--la-ia-juzga-plausibilidad-no-identidad-y-nunca-decide-sola)): son dos
  preguntas distintas.
- **Credenciales de Strava y clave de la API de visión** — el código de las dos funciones
  está escrito y probado contra un proveedor de mentira, e inerte sin configurar. Falta
  registrar la aplicación en Strava y decidir si se enciende la verificación de
  plausibilidad, que sí tiene coste por uso.
- **Webhooks de Strava** — descartados de momento: exigen una URL pública verificada y un
  endpoint sin autenticar, y mientras no haya despliegue un `pull` cada hora da el mismo
  resultado con una pieza menos que asegurar ([ADR-024](#adr-024--wearables-strava-sí-apple-health-y-google-fit-no-todavía)).
- **Apple Health y Health Connect** — no es una decisión pendiente sino una imposibilidad
  actual: los dos solo se leen desde el dispositivo. La Fase 6 no los ha desbloqueado, y
  ahora se sabe por qué: la app móvil es esta misma web instalada
  ([ADR-033](#adr-033--la-app-móvil-es-la-web-instalada-no-una-segunda-base-de-código)),
  que tampoco los alcanza. Llegan con el puente nativo de una carcasa, y esa carcasa se
  construye cuando la petición pese más que su coste. El contrato de
  `integrations/base.py` los sigue esperando.
- **Cuentas de tienda y publicación en Google Play** — el runbook está entero en
  [MOVIL.md](MOVIL.md) y la pieza de código que hace falta en la web —la verificación de
  dominio— está escrita e inerte sin las dos variables. Falta la cuenta de Play, el
  paquete, la ficha y, antes que todo eso, el despliegue.
- **La suscripción dentro de la app de Play** — la política de pagos de Google choca con
  cobrar por Stripe. La recomendación escrita es que la app de la tienda no venda nada y
  premium se contrate en la web ([MOVIL.md §2.3](MOVIL.md)), lo que exige distinguir en el
  frontend si se está dentro de la app empaquetada. No está implementado a propósito: no
  hay contenedor contra el que probarlo.
- **Cuenta de Stripe** — el código de la pasarela está escrito y probado contra un
  proveedor de mentira, e inerte sin claves
  ([ADR-030](#adr-030--el-pago-ocurre-en-stripe-y-el-precio-lo-dice-stripe)). Falta crear
  la cuenta, dar de alta los dos precios y el endpoint del webhook, y publicar las
  condiciones de la suscripción; el runbook está en [DEPLOY.md §6 bis](DEPLOY.md).
- **El precio concreto** — no está decidido y no se escribe en el código a propósito: lo
  fija Stripe. La conversación que falta es cuánto vale un tier que no vende ventaja
  ([ADR-029](#adr-029--premium-no-compra-ventaja-de-juego)), y no se puede tener sin
  usuarios a los que preguntar.
- **Dominio y marca "Kaizu"** — la identidad visual ya tiene forma: cristal sobre cuatro
  escenas y el símbolo de los cuatro sellos
  ([ADR-044](#adr-044--una-sola-pantalla-con-sesión-y-todo-en-cristal-sobre-una-escena)).
  Lo que sigue abierto es el registro del nombre y el dominio. Los tokens de
  `frontend/src/app/globals.css` siguen siendo el único sitio donde se toca el color.
- **Credenciales de Google** — el OAuth de Google **ya está implementado** (Fase 7,
  [ADR-035](#adr-035--entrar-con-google-solo-identidad-y-la-cuenta-sigue-siendo-de-kaizu)) y
  probado contra un proveedor de mentira, e inerte sin configurar. Falta crear el ID de
  cliente de OAuth en la consola de Google y declarar allí las dos URIs de redirección
  exactas; el runbook está en [DEPLOY.md](DEPLOY.md). Como todo lo demás de esta lista,
  espera al despliegue: las URIs de producción no existen hasta que haya dominio.
- **Subida directa al bucket** — descartada en Fase 2 por los tres motivos de
  [ADR-015](#adr-015--la-evidencia-se-sube-a-través-de-la-api-no-directa-al-bucket). Se revisa cuando
  el volumen de vídeo haga notar el paso por el proceso web.
- **Transcodificación de vídeo** — §6.2 la pide y no está: exige `ffmpeg` en la imagen y una cola de
  trabajo. Lo que sí se hace es rechazar el vídeo que se pasa de duración, que es lo que protege el
  coste. Va con la migración a Celery de Fase 3.
