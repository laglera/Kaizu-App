# DEPLOY.md — poner Kaizu en producción

> Runbook del primer despliegue del MVP (PROJECT.md Fase 2, tarea 11). Está escrito para
> ejecutarse de arriba abajo una vez; después, los despliegues son `git push`.
>
> **Lo que este documento no puede hacer por ti**: crear cuentas, contratar servicios,
> firmar el DPA y registrar el dominio. Todo lo demás —imágenes, comandos, variables,
> comprobaciones— está aquí.

---

## 0. Antes de empezar: lo que hay que tener contratado

| Pieza | Servicio | Por qué ese |
|---|---|---|
| Frontend | Vercel | Next.js sin configuración; el plan gratuito cubre el MVP |
| API + worker + base de datos | Railway, Render o Fly.io — **región UE** | Los tres despliegan la misma imagen Docker con dos comandos distintos ([ADR-009](ARCHITECTURE.md#adr-009--hosting)) |
| Evidencia | Cloudflare R2, jurisdicción EU | Egreso cero; el patrón es escribir una vez y leer muchas ([ADR-003](ARCHITECTURE.md#adr-003--evidencia-en-almacenamiento-s3-compatible-región-ue)) |
| Errores | Sentry | Gratis hasta 5.000 eventos/mes |
| Producto | PostHog, `eu.i.posthog.com` | Hosting UE ([ADR-006](ARCHITECTURE.md#adr-006--analítica-posthog-con-hosting-ue)) |
| Correo | Cualquier SMTP transaccional | Verificación de email y recuperación de contraseña |

**La región no es una preferencia.** Base de datos y bucket en la UE. Mover terabytes de
vídeo de usuarios activos entre regiones es una migración, no un ajuste de configuración
(DECISIONS.md §6.1).

---

## 1. Base de datos

1. Crea una Postgres 16 gestionada **en región UE**.
2. Activa **PITR** o backups diarios en el propio proveedor.
3. Copia la `DATABASE_URL`. El código normaliza el driver: `postgresql://` a secas
   también vale (`config.sqlalchemy_url`).

---

## 2. Bucket de evidencia

1. Crea el bucket con **jurisdicción EU**, por ejemplo `kaizu-evidence-prod`.
2. **Privado sin excepción.** Nada de acceso público: toda lectura pasa por una URL
   firmada de cinco minutos.
3. Cifrado en reposo activado.
4. Crea un token con permisos solo sobre ese bucket.
5. Regla de ciclo de vida: **no hace falta**. La purga la ejecuta el worker
   (`purge_evidence`), que además marca la fila como purgada — una regla del bucket
   borraría el objeto y dejaría la base de datos apuntando a algo que ya no existe.

```
STORAGE_ENDPOINT_URL=https://<account>.eu.r2.cloudflarestorage.com
STORAGE_REGION=auto            # para R2; `eu-central-1` si es AWS S3
STORAGE_BUCKET=kaizu-evidence-prod
STORAGE_ACCESS_KEY_ID=...
STORAGE_SECRET_ACCESS_KEY=...
```

---

## 3. API y worker

Los dos servicios usan **la misma imagen** (`backend/Dockerfile`) y se distinguen solo por
el comando de arranque. Es lo que hace que añadir el worker sea declarar un servicio más y
no montar otra pipeline.

### Servicio `api`

```
Comando: alembic upgrade head && python -m app.db.seed && uvicorn app.main:app --host 0.0.0.0 --port $PORT
Health check: /health
```

El seed es idempotente por slug: reiniciar el contenedor no duplica el catálogo ni pisa
los hábitos que la gente ya creó a partir de él.

### Servicio `worker`

```
Comando: python -m app.worker.scheduler
Health check: ninguno (no expone puerto)
```

**Exactamente una réplica.** El scheduler no coordina entre procesos: con dos réplicas,
cada job se ejecutaría dos veces. La idempotencia de `scheduler_run` impediría el daño
doble, pero es la última barrera, no la primera.

### Variables de entorno (los dos servicios)

```
ENV=production
DEBUG=false
DATABASE_URL=...
JWT_SECRET_KEY=<32+ bytes aleatorios; genera con `openssl rand -hex 32`>
FRONTEND_ORIGIN=https://<tu-dominio>
STORAGE_*=...                  # ver §2
EMAIL_BACKEND=smtp
EMAIL_FROM=Kaizu <no-reply@tu-dominio>
SMTP_HOST=... SMTP_PORT=587 SMTP_USER=... SMTP_PASSWORD=...
SENTRY_DSN=...
SENTRY_TRACES_SAMPLE_RATE=0.1
ANALYTICS_ENABLED=true
POSTHOG_API_KEY=...
REQUIRE_VERIFIED_EMAIL=true    # ver §6
GOOGLE_CLIENT_ID=...           # ver §6 quater; sin ellas el método no se ofrece
GOOGLE_CLIENT_SECRET=...
```

`JWT_SECRET_KEY` tiene un valor por defecto que dice `cambiame-en-produccion`. Cambiarlo
más tarde invalida todas las sesiones vivas: hazlo ahora.

---

## 4. Frontend

En Vercel, con **Root Directory** en `frontend/`:

```
NEXT_PUBLIC_API_URL=https://<url-de-la-api>
```

Es la única variable. Todo lo demás lo sirve el backend (`/api/v1/meta/game-rules`), y es
deliberado: recalibrar el balance del juego no debe exigir un despliegue del frontend.

**No pongas secretos en `NEXT_PUBLIC_*`**: van dentro del bundle que descarga el navegador.

---

## 5. CORS y dominios

`FRONTEND_ORIGIN` en la API tiene que ser el origen exacto del frontend, con esquema y sin
barra final. Si hay más de uno (dominio y `*.vercel.app` de previsualización), añade los
demás a `EXTRA_CORS_ORIGINS` separados por comas.

---

## 6. Interruptores que se encienden al abrir al público

| Variable | Valor | Por qué ahora y no antes |
|---|---|---|
| `REQUIRE_VERIFIED_EMAIL` | `true` | En Fase 1 no bloqueaba nada para que el registro no tuviera fricción. Con evidencia multimedia en juego, sí |
| `ANALYTICS_ENABLED` | `true` | Las métricas de PROJECT.md §8 se trackean desde la Fase 2 |
| `DEBUG` | `false` | Con `ENV=production` además desaparece `/docs` |
| `HSTS_ENABLED` | `true` | En las dos mitades. Fuera de producción está apagado porque el navegador la recuerda por dominio, y un `localhost` marcado como solo-HTTPS estropea cualquier otro proyecto en ese puerto |

---

## 6 pre. Lo que hay que ajustar sí o sí en el primer despliegue (Fase 8)

Dos variables cuyo valor **no se puede saber desde el repositorio** y que, mal puestas, no
dan error: simplemente dejan de proteger o rompen algo que nadie mira.

**`TRUSTED_PROXY_HOPS`.** Cuántos proxies **propios** hay entre internet y la API. Decide
de dónde se lee la IP con la que se cuentan las peticiones
([ADR-036](ARCHITECTURE.md#adr-036--el-límite-de-peticiones-se-cuenta-en-memoria-por-ip-y-solo-por-correo-donde-el-daño-es-el-correo)).

| Delante de la API hay… | Valor | Qué pasa si te equivocas |
|---|---|---|
| Nada (local, Docker directo) | `0` | — |
| Render, Fly, un Cloudflare propio | `1` | Con `0`, todas las peticiones llegan con la IP del proxy: el primero que falle diez logins deja fuera a todo el mundo a la vez |
| Cloudflare **y** el proxy del hosting | `2` | Con un número mayor del real, se lee un valor que escribe el cliente y el límite deja de existir |

Cómo comprobarlo, ya desplegado: falla el login once veces seguidas desde tu red. La
undécima tiene que responder `429`. Después, desde otra red o desde el móvil con los datos,
el login correcto tiene que funcionar a la primera. Si la segunda parte también da `429`,
el valor es demasiado bajo.

**`NEXT_PUBLIC_MEDIA_ORIGIN`.** El origen del bucket de evidencia, para cerrar `img-src` y
`media-src` en la política de contenido. Vacío funciona —se acepta cualquier `https:`— así
que esto no rompe nada y por eso se olvida. Se pone en cuanto el paso 2 dé el dominio del
bucket, por ejemplo `https://kaizu.s3.eu-central-1.amazonaws.com`.

---

## 6 bis. La pasarela de pago (Fase 5)

Sin `STRIPE_SECRET_KEY` la aplicación no ofrece suscribirse y todo lo demás funciona
igual, así que esto no bloquea el despliegue: se enciende cuando se quiera cobrar.

1. **Crear los dos precios** en el panel de Stripe (uno mensual y uno anual, producto
   "Kaizu premium"). Lo que va en el `.env` son los `price_...`, no los `prod_...`. El
   importe no se copia a ninguna variable: lo lee la API de Stripe en cada consulta, para
   que no pueda anunciarse un precio distinto del que se cobra (ADR-030).
2. **Dar de alta el endpoint del webhook** en Stripe, apuntando a
   `https://<api>/api/v1/stripe/webhook`, con estos cinco eventos y ninguno más:
   `checkout.session.completed`, `customer.subscription.created`,
   `customer.subscription.updated`, `customer.subscription.deleted` e
   `invoice.payment_failed`. El secreto que devuelve el panel va en
   `STRIPE_WEBHOOK_SECRET`.
3. **Activar el portal de facturación** (Settings → Billing → Customer portal) con el
   cambio de plan, la actualización de tarjeta y la cancelación permitidos. Es lo único
   que hace que la pantalla de gestión tenga contenido: Kaizu no reimplementa nada de eso.

En local, el webhook se prueba sin desplegar nada:

```bash
stripe listen --forward-to localhost:8000/api/v1/stripe/webhook
# imprime el whsec_... que va en STRIPE_WEBHOOK_SECRET
stripe trigger checkout.session.completed
```

**Comprobación de que está bien montado**: darse de alta con la tarjeta de prueba
`4242 4242 4242 4242` y verificar que la fila de `subscription` queda con `periodo_fin` en
el futuro. Si el pago sale bien y `periodo_fin` sigue vacío, el webhook no está llegando:
es lo primero que hay que mirar, porque el estado de premium no lo enciende nada más
(ADR-031).

---

## 6 ter. La app móvil (Fase 6)

No hay nada que desplegar aquí: la aplicación instalable **es** este mismo frontend, y
funciona en cuanto el dominio sirve HTTPS. Quien entre desde el móvil puede añadirla a la
pantalla de inicio desde `/notificaciones`, y en iPhone es además el requisito para que
lleguen los avisos.

Lo que sí depende de este despliegue es la publicación en **Google Play**, que empieza
justo después de esta lista y tiene su propio runbook en [MOVIL.md](MOVIL.md). De ahí
salen las dos únicas variables nuevas del frontend, `ANDROID_APP_PACKAGE` y
`ANDROID_APP_FINGERPRINTS`, que no existen hasta que hay una app subida a Play. Sin ellas,
`/.well-known/assetlinks.json` devuelve 404 a propósito
([ADR-033](ARCHITECTURE.md#adr-033--la-app-móvil-es-la-web-instalada-no-una-segunda-base-de-código)).

---

## 6 quater. Entrar con Google (Fase 7)

Diez minutos de consola y dos variables. Sin ellas el botón no se pinta y todo lo demás
funciona igual, así que esto se puede dejar para después de abrir
([ADR-035](ARCHITECTURE.md#adr-035--entrar-con-google-solo-identidad-y-la-cuenta-sigue-siendo-de-kaizu)).

1. En [console.cloud.google.com](https://console.cloud.google.com), crea un proyecto (o
   usa uno existente) y configura la **pantalla de consentimiento de OAuth**: tipo
   "Externo", nombre de la aplicación, correo de contacto, y el enlace a la política de
   privacidad y a los términos —los mismos que exige §9—. Con los ámbitos `email`,
   `profile` y `openid`, que son los tres que Kaizu pide, la aplicación **no necesita
   pasar la revisión de Google**: son ámbitos no sensibles.
2. **Credenciales → Crear credenciales → ID de cliente de OAuth → Aplicación web.**
3. En "URIs de redirección autorizadas", añade **las dos, exactas**. Google no admite
   comodines y una barra de más es un `redirect_uri_mismatch`:

   ```
   https://<tu-dominio>/entrar/google
   https://<tu-dominio>/perfil/google
   ```

   Añade también las de `http://localhost:3000` si quieres el mismo cliente en local; lo
   limpio es tener un cliente distinto para desarrollo.
4. "Orígenes de JavaScript autorizados" puede quedarse vacío: el código se canjea de
   servidor a servidor y el navegador nunca habla con Google desde nuestro dominio.
5. Copia el ID y el secreto a `GOOGLE_CLIENT_ID` y `GOOGLE_CLIENT_SECRET` **en la API**, no
   en el frontend. Reinicia el servicio y comprueba que `/api/v1/auth/metodos` responde
   `{"password": true, "google": true}`.

**Publicar la pantalla de consentimiento.** Mientras esté "En pruebas", solo entran las
cuentas que añadas a mano a la lista de usuarios de prueba, y el token caduca a los siete
días. Pasarla a "En producción" es un botón, e inmediato con estos ámbitos.

**Si se cambia el dominio**, hay que añadir las URIs nuevas en la consola *antes* de
cambiar `FRONTEND_ORIGIN`: la URI de redirección la calcula el backend a partir de esa
variable, y una que no esté declarada la rechaza Google, no Kaizu.

---

## 7. Antes de abrir: la lista que no se salta

```bash
# 1. El backup se restaura de verdad. Un backup que nunca se ha restaurado no es un backup.
./scripts/restore_test.sh

# 2. El health check responde y la base de datos contesta.
curl -fsS https://<api>/health
curl -fsS https://<api>/health/ready

# 3. El worker está vivo. `heartbeat` escribe una fila por hora.
#    Si esta consulta no devuelve nada, el worker está caído y nadie va a notarlo
#    hasta que alguien pregunte por qué no pierde vida.
psql "$DATABASE_URL" -c \
  "select job_name, run_key, finished_at from scheduler_run order by started_at desc limit 5;"

# 4. El registro completo funciona: crea una cuenta, elige tres hábitos, sube una foto.
#    Comprueba en el bucket que el objeto está bajo `evidence/<user_id>/` y que
#    no es accesible sin firmar.

# 5. Concede moderación a tu cuenta. No hay endpoint para esto, a propósito.
python -m app.db.grant_admin tu@correo

# 6. Las cabeceras de seguridad llegan de verdad (Fase 8, ADR-037). Un proxy o una CDN
#    por delante pueden quitarlas o reescribirlas, y eso solo se ve en producción.
curl -sI https://<api>/health | grep -iE "x-content-type|x-frame|strict-transport"
curl -sI https://<web>/entrar | grep -i "content-security-policy"

# 7. El nonce de la CSP es distinto en cada respuesta y coincide con el de los scripts.
#    Si una caché sirve la misma página a todo el mundo, el nonce se repite y deja de
#    valer para nada: es la única forma de darse cuenta.
for i in 1 2; do curl -sI https://<web>/entrar | grep -io "nonce-[A-Za-z0-9+/=]*"; done

# 8. El límite de peticiones corta. Once logins fallidos seguidos: el último, 429.
#    Ver §6 pre si el valor de TRUSTED_PROXY_HOPS no es el correcto.
```

Y una comprobación que no es un comando: **abre la aplicación con la consola del navegador
abierta y navega por cinco pantallas**. Una CSP mal puesta no da error de servidor; lo que
hace es dejar de cargar algo y anotarlo ahí. Mira sobre todo el dashboard, la subida de
evidencia y una boleta compartida, que son las tres que cargan medios.

> Desde la Fase 9 la política se comprueba sola en cada PR, en un navegador y contra el
> build de producción ([ADR-039](ARCHITECTURE.md#adr-039--la-suite-del-frontend-dos-entornos-en-vitest-y-un-navegador-de-verdad-para-lo-que-solo-se-ve-ahí)).
> Los pasos 6 y 7 de esta lista **no sobran por eso**: lo que CI no puede saber es qué hace
> el proxy o la CDN que se pongan delante, ni con qué valor quedan aquí
> `NEXT_PUBLIC_MEDIA_ORIGIN` y `TRUSTED_PROXY_HOPS`. Eso solo se ve en producción.

---

## 6 quinquies. El despliegue gratuito, y en qué se diferencia del de pago

El primer despliegue real se hace sin pagar nada. Funciona y no caduca, pero no es lo
mismo que el de `render.yaml`, y conviene tener escrito en qué se diferencia antes de que
alguien confíe en ello.

**La base de datos es de Neon, no de Render.** El Postgres gratuito de Render se borra a
los 90 días; el de Neon es gratuito de forma permanente. Se crea el proyecto en Frankfurt
—la jurisdicción no es negociable (DECISIONS.md §6.1)— y su cadena de conexión se
introduce como `DATABASE_URL` en la API, igual que cualquier otro secreto.

**La API se duerme.** El plan gratuito de Render apaga el servicio tras 15 minutos sin
peticiones, y la siguiente tarda cerca de un minuto en contestar mientras arranca. Para
quien entra por primera vez, eso es un primer intento de entrar que tarda un minuto. Es la
razón principal para pasar al plan de pago en cuanto haya alguien usándolo.

Mientras arranca, Render **acepta la conexión y no contesta**, y si el servicio no llega a
arrancar no la suelta nunca. El frontend no espera sin límite a nadie: las pantallas de
acceso se pintan en cinco segundos con o sin API, y cualquier otra llamada se da por
perdida al minuto, con el mensaje de "no hemos podido conectar" en lugar del
`504 FUNCTION_INVOCATION_TIMEOUT` de Vercel. Ese 504 fue lo que se vio el 10 de
septiembre: `/entrar` esperaba a la API sin límite, y la API no contestaba porque la
contraseña de Neon en `DATABASE_URL` había dejado de valer.

Cómo distinguir la API dormida de la caída:

```bash
curl -m 120 -w '\n%{http_code} en %{time_total}s\n' https://kaizu-api.onrender.com/health
# Dormida: 200 en 30-60 s, y la siguiente en menos de un segundo.
# Caída:   se agota el tiempo con 0 bytes recibidos. Mirar los Logs del servicio en el
#          panel de Render: si `arrancar.sh` falla (casi siempre `alembic upgrade head`
#          contra una DATABASE_URL que ya no vale), el contenedor muere y vuelve a empezar.
```

En el log de Vercel las dos se distinguen también: `no ha contestado en N s` es la API
atascada, `no se pudo contactar` es la URL mal puesta o el servicio apagado.

**No hay worker.** Render no ofrece background workers gratis, así que
`app.worker.scheduler` no corre en ninguna parte. Sin nada que lo sustituya **el cierre de
día no ocurre**: nadie pierde vida por fallar, nadie la gana por cumplir, y las rachas no
avanzan. La aplicación se puede abrir y usar, pero el juego no está funcionando, y eso no
produce ningún error: simplemente no pasa nada.

Se recupera de una de estas dos formas:

- **El disparador externo** ([ADR-041](ARCHITECTURE.md)), que es lo que se usa en el
  despliegue gratuito. Se configura en el §6 sexies, justo debajo.
- **Pasar la API al plan de pago** y añadir el worker de `render.yaml`, que es la forma que
  ya estaba escrita y probada. Con el worker corriendo, `CRON_SECRET_KEY` se deja vacía.

**Lo que no está desplegado tampoco.** Sin bucket S3/R2 no se puede subir evidencia —la
mitad del producto— y sin SMTP no salen los correos de verificación ni los de recuperar
contraseña. `REQUIRE_VERIFIED_EMAIL` está en `false` por defecto, así que se puede crear
cuenta y entrar sin ninguna de las dos cosas; lo que no se puede es completar un hábito
con foto ni recuperar una contraseña olvidada.

---

## 6 sexies. El cierre de día sin worker: el disparador externo

Quince minutos, dos secretos y ningún servicio contratado. Es lo que hace que el juego
funcione en un hosting sin proceso en segundo plano ([ADR-041](ARCHITECTURE.md)).

**Salta esta sección si tienes el worker de `render.yaml` corriendo.** Los dos a la vez no
romperían nada —todo es idempotente— pero es una puerta abierta que no hace falta.

1. **Genera la clave.** Larga de verdad: detrás de esta ruta está el cierre de día, y quien
   la tenga puede provocar daño, curación y avance de rachas a destiempo para todo el mundo
   a la vez. Con menos de 32 caracteres la ruta no se habilita.

   ```bash
   openssl rand -hex 32
   ```

2. **Declárala en la API**, en las variables de entorno de Render:

   ```
   CRON_SECRET_KEY=<lo que ha salido>
   ```

   Redespliega y comprueba que la ruta existe. Sin la cabecera tiene que responder `401`;
   con la clave mal, también. Un `404` significa que la variable no ha llegado o es corta:

   ```bash
   curl -s -o /dev/null -w '%{http_code}\n' -X POST https://<api>/api/v1/cron/tick
   ```

3. **Declara los dos secretos en GitHub**, en Settings → Secrets and variables → Actions →
   New repository secret:

   | Secreto | Valor |
   |---|---|
   | `CRON_API_URL` | `https://<api>` — sin barra final |
   | `CRON_SECRET_KEY` | La misma que acabas de poner en la API |

   Sin los dos, el workflow no falla cada hora: no hace nada y lo dice.

4. **Lánzalo a mano una vez** desde la pestaña Actions → "Tick del worker" → "Run
   workflow", y mira la salida. Tiene que imprimir las horas cubiertas y cuántos días se
   han cerrado. A partir de ahí corre solo, en el minuto 5 de cada hora.

5. **Comprueba en la base de datos** que el latido está entrando:

   ```bash
   psql "$DATABASE_URL" -c \
     "select run_key, finished_at from scheduler_run where job_name='heartbeat' \
      order by run_key desc limit 5;"
   ```

**Lo que hay que saber de este montaje, porque se paga en silencio:**

- **Los cron de GitHub Actions no son puntuales.** Se retrasan con frecuencia y a veces se
  saltan una ejecución. El endpoint lo tiene en cuenta: cada tick mira hasta dónde llegó el
  anterior y repite el barrido hora a hora hasta ponerse al día, con un tope de
  `CRON_MAX_CATCHUP_HOURS`. Si en el registro aparece el aviso de que se han recuperado
  varias horas, es que el tick anterior no corrió.
- **GitHub apaga los cron de los repositorios sin actividad durante 60 días.** Lo avisa por
  correo. En un repositorio parado, esto deja de correr solo.
- **El workflow falla cuando la API no responde 200**, y GitHub manda un correo. Eso cubre
  la alerta que pide §8 —"si no ha habido ningún `close_day` en 26 horas, avisa"— sin
  montar nada más.
- **La API se sigue durmiendo entre ticks.** Esto sostiene el juego; no arregla el arranque
  en frío de quien entra por primera vez. Para eso hace falta el plan de pago.

---

## 6 septies. Las notificaciones push (Fase 3)

**Es la única función opcional de Kaizu que no depende de nadie**: Web Push con VAPID es el
estándar del navegador, sin servicio contratado detrás, sin cuenta que abrir y sin coste.
Lo único que hace falta es generar un par de claves. Sin ellas el push queda inerte y la
aplicación funciona igual, como Sentry sin DSN — que es la razón de que sea fácil olvidarlo.

1. **Genera el par**, una vez por entorno:

   ```bash
   make push-keys          # o: python -m app.push_keys
   ```

   Imprime las dos líneas listas para pegar. No las escribe en ningún fichero a propósito:
   la privada es un secreto y decidir dónde vive un secreto no es trabajo de un script.

2. **Declara las tres variables en la API y en el worker**, que son los dos que envían
   avisos —el worker manda el recordatorio de hábitos pendientes—:

   ```
   VAPID_PUBLIC_KEY=...
   VAPID_PRIVATE_KEY=...
   VAPID_SUBJECT=mailto:tu@correo-real
   ```

   `VAPID_SUBJECT` tiene que ser un buzón que alguien lea: es por donde el servicio de push
   del navegador avisa si hay un problema con los envíos.

3. **Comprueba que está encendido.** El frontend no lleva la clave: la pide a la API, así
   que esto es lo único que hay que mirar.

   ```bash
   curl -s https://<api>/api/v1/push/clave-publica
   ```

**Las claves no se rotan a la ligera.** Cambiarlas invalida todas las suscripciones vivas:
cada navegador tendría que volver a pedir permiso, y quien no vuelva a entrar deja de
recibir avisos para siempre. Se generan una vez y se guardan como cualquier otro secreto.

En iPhone hay un requisito más, y no es de servidor: los avisos solo llegan si la persona
ha añadido la aplicación a la pantalla de inicio. Eso ya se explica dentro de la app, en
`/notificaciones`.

---

## 8. Qué vigilar la primera semana

| Señal | Dónde | Qué significa si falla |
|---|---|---|
| `scheduler_run` con `job_name='close_day'` cada día | Base de datos | El cierre no corre: nadie pierde ni gana vida, y el juego no existe |
| `ok = false` en `scheduler_run` | Base de datos | Un cierre falló a mitad; el usuario afectado tiene el día sin cerrar |
| Errores de `logs.registrar` | Sentry | La subida de evidencia es el camino crítico: si falla, la app no sirve para nada |
| Tamaño del bucket | Proveedor | La retención de 90 días la ejecuta `purge_evidence`; si el bucket solo crece, ese job no está corriendo |
| `evidence_submitted` y `day_closed` | PostHog | Sin estos dos eventos no hay embudo de retención que medir |

Alerta mínima recomendada: **si no ha habido ningún `close_day` en 26 horas, avisa.** Es
el único fallo del sistema que no produce ningún error visible —simplemente no pasa nada—
y el que más caro sale descubrir tarde.

Con el disparador externo (§6 sexies) esa alerta ya existe sin montar nada: el workflow
falla cuando la API no responde 200 y GitHub manda un correo. Con el worker de
`render.yaml` hay que montarla, porque un worker caído no avisa a nadie.

---

## 9. Pendiente de acción administrativa, no de código

Esto no lo resuelve ningún despliegue y bloquea la apertura al público:

- **DPA firmado** con el proveedor de almacenamiento y con el de analítica.
- **Cuenta de Stripe verificada** y datos fiscales dados de alta, si se va a cobrar. Sin
  eso Stripe acepta pagos de prueba y ninguno real.
- **Condiciones de la suscripción** publicadas: precio con impuestos, renovación
  automática, cómo se cancela y el derecho de desistimiento de 14 días. La cancelación ya
  está resuelta en producto —el portal de Stripe, en dos clics desde `/premium`—, pero
  tiene que estar además escrita.
- **Registro de actividades de tratamiento** (art. 30 RGPD).
- **Política de privacidad** publicada, que explique la retención de 90 días, la base
  legal del consentimiento separado para la evidencia y el derecho de portabilidad —que
  la app ya cumple con la exportación de `/perfil`.
- **Dominio y marca "Kaizu"**: sigue abierto (DECISIONS.md §9). El sistema visual es
  neutro a propósito; cuando la marca se cierre se cambian las variables de
  `frontend/src/app/globals.css` y no los componentes.
- **Pantalla de consentimiento de Google publicada**, si se ofrece entrar con Google: en
  modo "En pruebas" solo entran las cuentas de la lista y la sesión caduca a los siete
  días (§6 quater). Con los ámbitos que Kaizu pide no hace falta revisión de Google, pero
  sí una política de privacidad publicada — la misma de esta lista.
- **Cuenta de Google Play Console** (25 USD, pago único) si se va a publicar en la tienda,
  con su verificación de identidad y el periodo de pruebas cerradas que Play exige a las
  cuentas personales nuevas. Son semanas de calendario, no de trabajo: conviene abrirla
  antes de necesitarla ([MOVIL.md §1](MOVIL.md)).

---

## 10. Vuelta atrás

```bash
# El frontend: en Vercel, "Promote to Production" sobre el despliegue anterior.

# La API: redespliega la imagen anterior. Si la migración hay que revertirla,
# es reversible por contrato —el CI lo verifica en cada PR—:
alembic downgrade -1
```

**Orden importante**: revierte primero el frontend y después la base de datos. Al revés,
hay una ventana en la que la interfaz nueva pide columnas que ya no existen.
