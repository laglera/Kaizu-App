# MOVIL.md — Kaizu en el móvil y en las tiendas

> Runbook de la Fase 6, tarea 3. Complementa a [DEPLOY.md](DEPLOY.md), que pone la web en
> producción; esto empaqueta esa web y la lleva a una tienda.
>
> **La decisión que hay detrás está en
> [ADR-033](ARCHITECTURE.md#adr-033--la-app-móvil-es-la-web-instalada-no-una-segunda-base-de-código)**:
> no hay una segunda base de código. La app de Android es esta misma web dentro de un
> contenedor, y la de iOS, hoy, es la web instalada en la pantalla de inicio.
>
> **Nada de esto se puede ejecutar todavía.** Falta lo de la sección 1, y lo primero de la
> lista es un despliegue que sigue pendiente desde la Fase 2. El documento está escrito
> ahora para que el día que se pueda, se pueda de un tirón.

---

## 0. Las tres formas de tener Kaizu en el móvil

| | Cómo se instala | Qué hace falta | Estado |
|---|---|---|---|
| **Web instalada (PWA)** | Desde el navegador, en dos toques | Nada más que el dominio | **Hecho** (Fase 6, tarea 2) |
| **Google Play (TWA)** | Desde la tienda | Cuenta de Play, empaquetar, ficha | Bloqueado — sección 1 |
| **App Store** | Desde la tienda | Una app que no sea solo la web | Descartado hoy — sección 3 |

En iPhone, la primera es además la única forma de recibir avisos: Safari no entrega push
desde una pestaña. La aplicación lo explica en `/notificaciones`, con las instrucciones
exactas del menú Compartir.

---

## 1. Lo que hace falta antes de empaquetar nada

1. **La web en producción, con dominio propio y HTTPS.** Una TWA verifica el dominio: sin
   despliegue no hay nada que envolver. Es [DEPLOY.md](DEPLOY.md) entero.
2. **Cuenta de Google Play Console** — 25 USD, pago único. Las cuentas personales nuevas
   tienen que pasar por un periodo de pruebas cerradas antes de poder publicar en
   producción (al escribir esto, 12 personas durante 14 días). Confirma el requisito
   vigente en el panel antes de prometer fechas: son semanas de calendario, no de trabajo.
3. **Política de privacidad publicada en una URL.** Play la exige en la ficha y en el
   formulario de seguridad de los datos. Ya está en la lista de [DEPLOY.md §9](DEPLOY.md).
4. **Capturas de pantalla reales** para la ficha (y, de paso, para el campo `screenshots`
   del manifiesto, que es lo que enriquece el diálogo de instalación en Android). No las
   hay porque no hay datos reales que enseñar.
5. **Una cuenta de prueba para los revisores.** Kaizu no enseña nada sin sesión: sin
   credenciales en el formulario de revisión, la app se rechaza sin llegar a mirarse.

---

## 2. Google Play, paso a paso

### 2.1 Empaquetar

[Bubblewrap](https://github.com/GoogleChromeLabs/bubblewrap) lee el manifiesto y genera el
proyecto Android. Necesita JDK 17 y el SDK de Android; el propio asistente los descarga.

```bash
npm install -g @bubblewrap/cli
bubblewrap init --manifest https://<tu-dominio>/manifest.webmanifest
```

Responde con cuidado a tres preguntas, porque no se pueden cambiar después:

- **Application ID**: el dominio al revés, por ejemplo `app.kaizu.twa`. Es la identidad de
  la app en Play para siempre.
- **Signing key**: guarda el `.keystore` y su contraseña donde guardas los secretos, no en
  el repositorio. Perderla significa no poder volver a publicar bajo esa misma app.
- **Display mode**: `standalone`, el mismo del manifiesto.

```bash
bubblewrap build     # produce app-release-bundle.aab y app-release-signed.apk
```

### 2.2 Verificar el dominio (el paso que se olvida)

Sin esto la app se abre **con la barra de direcciones de Chrome encima**: técnicamente
funciona y visiblemente no es una app.

1. Sube el `.aab` a Play Console y activa **Play App Signing**.
2. Copia las **dos** huellas SHA-256 que aparecen en *Configuración → Integridad de la app*:
   la del certificado de subida y la del de firma de Play.
3. Ponlas en el entorno del frontend (Vercel), separadas por comas, junto al identificador:

   ```
   ANDROID_APP_PACKAGE=app.kaizu.twa
   ANDROID_APP_FINGERPRINTS=AA:BB:...:99,11:22:...:FF
   ```

4. Redespliega y comprueba que el fichero existe de verdad:

   ```bash
   curl -s https://<tu-dominio>/.well-known/assetlinks.json | python3 -m json.tool
   ```

   Sin esas variables el endpoint devuelve 404 a propósito: declarar como propia una app
   que no existe es peor que no declarar nada. El código está en
   `frontend/src/app/.well-known/assetlinks.json/route.ts`.

5. Instala el `.apk` en un móvil y confirma que **no** aparece la barra de direcciones.

### 2.3 La ficha, y una decisión que no es de ingeniería

Play pide, además de textos e imágenes, el formulario de **seguridad de los datos**. Hay
que declararlo como es: correo y nombre de usuario, fotos y vídeos que sube la persona,
datos de actividad física si conecta Strava; cifrado en tránsito; borrado a los 90 días
para la evidencia y cuenta eliminable desde la propia app. Todo eso ya es cierto, así que
el formulario se rellena leyendo [DECISIONS.md §6](DECISIONS.md) y no inventando.

**Y el asunto serio: la suscripción.** La política de pagos de Google Play obliga a vender
los bienes digitales que se consumen dentro de la app con Google Play Billing, con su
comisión. Kaizu cobra con Stripe ([ADR-030](ARCHITECTURE.md#adr-030--el-pago-ocurre-en-stripe-y-el-precio-lo-dice-stripe)),
y una TWA que abre Checkout dentro de la app entra de lleno en ese conflicto. Tres
salidas, por orden de recomendación:

1. **Que la app de Play no venda nada.** Premium se contrata desde la web, y la versión
   empaquetada esconde la pantalla de suscripción. Es lo que se recomienda para la primera
   publicación: la app llega a la tienda sin abrir un frente de políticas, y quien quiera
   premium lo contrata donde ya lo contrata todo el mundo. Requiere distinguir en el
   frontend si se está dentro de la TWA —se puede, por el `start_url` con el que se
   empaqueta— y **no está implementado**: no se escribe código para un contenedor que
   todavía no existe.
2. **Acogerse a las condiciones del EEE**, que tras la DMA permiten enlazar a un pago
   externo o usar facturación alternativa con comisión reducida. Es viable estando en
   España y exige leerse la política vigente y darse de alta en el programa.
3. **Integrar Play Billing**, que significa un segundo proveedor de pago, un segundo
   webhook y dos fuentes de verdad sobre quién es premium. Contradice de lleno
   [ADR-031](ARCHITECTURE.md#adr-031--el-webhook-es-la-única-fuente-que-enciende-premium)
   y solo tiene sentido si Play llega a ser el canal principal.

---

## 3. App Store: por qué no, y qué haría falta

Una TWA no existe en iOS, y una app que solo carga un sitio web se rechaza por la
directriz 4.2 (*Minimum Functionality*) de la revisión de Apple. Envolver esta web tal cual
no es una vía: es una semana de trabajo para un rechazo.

La vía real, cuando toque, es un contenedor tipo **Capacitor** con puentes nativos que
aporten lo que la web no puede:

- **HealthKit** — verificación automática de hábitos de ejercicio sin foto. Es la deuda
  que dejó abierta [ADR-024](ARCHITECTURE.md#adr-024--wearables-strava-sí-apple-health-y-google-fit-no-todavía)
  y, a la vez, la funcionalidad que justifica la app ante la revisión de Apple.
- **Notificaciones nativas** por APNs, sin depender de que la web esté instalada.
- **Cámara nativa** con la captura integrada en el flujo de evidencia.

Coste: 99 USD al año, más el mismo problema de la suscripción pero peor —Apple exige
compra integrada para los bienes digitales—. Por eso la condición para abrir este frente
es el disparador 3 de [ADR-033](ARCHITECTURE.md#adr-033--la-app-móvil-es-la-web-instalada-no-una-segunda-base-de-código):
que la verificación por Apple Health esté entre lo más pedido. Antes de eso, la respuesta
a "¿hay app de iPhone?" es que sí, se instala desde Safari, y hace todo lo que hace la web.

---

## 4. Mantenimiento

- **La app publicada se actualiza sola.** Es la web: un `git push` al frontend cambia lo
  que ve quien la abrió desde Play, sin pasar por revisión. Solo hay que volver a subir un
  paquete si cambia el contenedor —el icono, el nombre, el ámbito o la versión de
  Bubblewrap—, y entonces hay que subir el `versionCode`.
- **Cuidado con el manifiesto.** `frontend/src/app/manifest.ts` deja de ser solo cosa de la
  web en cuanto exista la app: el nombre, el ámbito y los iconos son los que Play ya tiene
  registrados. Cambiar el `id` es publicar una app distinta.
- **El certificado no se pierde.** El `.keystore` de subida y su contraseña van donde los
  demás secretos, con copia. Sin él no hay actualizaciones.

---

## 5. Lo que este documento no puede resolver

- El **despliegue de la web**, que es el requisito de todo lo demás y sigue pendiente desde
  la Fase 2.
- Las **cuentas de tienda** y sus verificaciones de identidad, que llevan días.
- La **decisión sobre la suscripción en Play** (sección 2.3), que es de negocio y no de
  ingeniería, y que además depende del precio, que tampoco está fijado.
- Las **capturas y los textos de la ficha**, que necesitan una aplicación con datos dentro.
