# PENDIENTES.md — lo que queda por hacer

> Estado a 8 de septiembre de 2026, con Kaizu ya desplegado en
> [kaizuapp.vercel.app](https://kaizuapp.vercel.app).
>
> **Este fichero es un índice, no una fuente.** El porqué de cada decisión sigue en
> [ARCHITECTURE.md](ARCHITECTURE.md), el runbook en [DEPLOY.md](DEPLOY.md) y las fases en
> [PROJECT.md](PROJECT.md). Lo que aporta esto es el orden: qué hay que hacer antes de
> qué, y qué pasa si no se hace.
>
> El orden importa más que la lista. Los cuatro primeros bloques están ordenados por lo
> que cuesta *no* hacerlos.

---

## 1. Lo que está roto ahora mismo en producción

La aplicación se abre, se crea una cuenta y se navega. Estas tres cosas no funcionan, y
las tres se notan solo cuando alguien intenta usarla de verdad.

### 1.1 · El cierre de día no corre — **el juego está parado**

Render no ofrece background workers en el plan gratuito, así que
`app.worker.scheduler` no se ejecuta en ninguna parte. Consecuencia: **nadie pierde vida
por fallar, nadie la gana por cumplir, y las rachas no avanzan**. Es la mecánica central
del producto, y ahora mismo está quieta.

Dos salidas, en [DEPLOY.md §6 quinquies](DEPLOY.md):

- Un cron de GitHub Actions contra un endpoint protegido por clave. Gratis, y suficiente
  para una tarea diaria. Hay que escribir el endpoint: hoy no existe.
- Pasar la API al plan de pago y añadir el worker de `render.yaml`, que ya está escrito.

> Es lo primero de esta lista. Todo lo demás es una app incompleta; esto es una app que
> parece funcionar y no lo hace, que es peor.

### 1.2 · No se puede subir evidencia — falta el bucket

Sin `STORAGE_*` configurado no hay dónde guardar fotos ni vídeos, y registrar un hábito
con prueba es la mitad del producto. Hace falta contratar S3 o R2 **en región UE**
(DECISIONS.md §6.1) y rellenar las cuatro variables. La decisión R2 vs S3 sigue abierta y
es de coste, no técnica.

Cuando haya bucket, declarar también `NEXT_PUBLIC_MEDIA_ORIGIN` en Vercel: mientras esté
vacía, la política de contenido acepta cualquier origen `https:` para imágenes
([ADR-037](ARCHITECTURE.md)).

### 1.3 · No se recupera una contraseña olvidada — falta el correo

`EMAIL_BACKEND=console` en producción significa que los correos se escriben en el log del
servidor y no salen a ninguna parte. No hay verificación de correo —por eso
`REQUIRE_VERIFIED_EMAIL` está en `false`, que es lo correcto mientras no haya proveedor— y
tampoco recuperación de contraseña. Quien olvide la suya se queda fuera sin remedio.

---

## 2. Lo que hay que ajustar en el despliegue actual

### 2.1 · `TRUSTED_PROXY_HOPS`

Por defecto es 0 y **no da error si está mal: simplemente deja de proteger**. Con el valor
incorrecto, el límite de peticiones cuenta a todo el mundo junto o se cree lo que diga el
cliente. Cómo elegirlo y cómo comprobarlo ya desplegado, en [DEPLOY.md §6 pre](DEPLOY.md).

### 2.2 · La API se duerme

Plan gratuito de Render: 15 minutos sin visitas y el servicio se apaga; la siguiente
petición tarda cerca de un minuto. Para quien entra por primera vez, eso es una pantalla
de acceso que parece rota. Es la razón principal para pasar al plan de pago en cuanto haya
alguien usando esto.

### 2.3 · Contador de peticiones compartido entre réplicas

Hoy vive en memoria de cada proceso, así que con varias réplicas el límite efectivo se
multiplica por el número de procesos ([ADR-036](ARCHITECTURE.md)). La interfaz está lista
para un backend Redis. Hace falta el día que haya más de una réplica, no antes.

---

## 3. Producto y diseño

### 3.1 · Rediseñar la imagen de redes sociales

`frontend/src/app/b/[slug]/opengraph-image.tsx` — la imagen que se ve en WhatsApp, Twitter
o LinkedIn sin abrir el enlace. Funciona y se genera bien; lo que falla es la composición.
Revisado el 8 de septiembre de 2026 sobre el render real:

- **Sobra la mitad derecha.** Todo el contenido vive en la mitad izquierda y quedan unos
  400 px vacíos. En un chat la imagen se ve a un tercio de su tamaño, así que ese hueco se
  paga en legibilidad: el porcentaje podría ser bastante mayor.
- **El dato que más vende está en pequeño.** La racha —"19 días"— probablemente diga más
  que el porcentaje de cumplimiento, porque es lo que cuesta y lo que se presume, y va en
  cuerpo 40 frente al 120 del porcentaje.
- **La variante de enlace retirado es muda.** Dice "Esta boleta ya no se comparte" sobre un
  fondo vacío, sin marca ni nada que invite a entrar. Y es la que verá gente que llegó por
  el enlace de un amigo: el sitio con más tráfico frío de todo Kaizu.

Restricción a tener en cuenta al rediseñar: `ImageResponse` no es un navegador. Acepta un
subconjunto de CSS —flexbox sí, grid no—, todo elemento con más de un hijo necesita
`display: flex` explícito, y los colores van en hexadecimal porque no hay hoja de estilos
que resolver.

### 3.2 · Criterio de moderación de evidencia

Definirlo **antes** de escalar. Que el sistema se llene de evidencia falsa desde el
principio arruina la integridad del juego, y eso importa para la retención aunque no haya
dinero de por medio.

### 3.3 · Dominio y marca

El sistema visual sigue siendo deliberadamente neutro: cuando la marca se cierre, se
cambian los tokens de `frontend/src/app/globals.css` y no los componentes. Antes de
registrar nada, lo anotado en [PROJECT.md §9](PROJECT.md): "Kaizu" es una ciudad japonesa
real, hay una marca de moda en kaizu.co y una cadena de restaurantes, y los handles
`@kaizu` están cogidos.

### 3.4 · El precio de premium

No está decidido y no se escribe en el código a propósito: lo fija Stripe
([ADR-030](ARCHITECTURE.md)). La conversación que falta es cuánto vale un tier que no vende
ventaja de juego, y no se puede tener sin usuarios a los que preguntar.

---

## 4. Funciones escritas que esperan credenciales

Todas están implementadas y probadas contra un proveedor de mentira. Están **inertes**, no
a medias: sin configurar, la aplicación funciona igual y la función no se ofrece.

| Función | Qué falta | Dónde |
|---|---|---|
| Entrar con Google | Crear el ID de cliente OAuth y declarar las dos URIs de redirección exactas | [DEPLOY.md §6 quater](DEPLOY.md) |
| Premium / Stripe | Crear la cuenta, dar de alta los dos precios y el webhook, publicar condiciones | [DEPLOY.md §6 bis](DEPLOY.md) |
| Importar de Strava | Registrar la aplicación en Strava | [ADR-024](ARCHITECTURE.md) |
| Verificación de plausibilidad | Decidir si se enciende: tiene coste por uso | [ADR-026](ARCHITECTURE.md) |
| Clasificación de contenido | Elegir entre Rekognition, Cloudflare Images y Hive | [ADR-017](ARCHITECTURE.md) |
| Notificaciones push | Nada: funciona con claves VAPID generadas, sin cuenta que abrir | — |

---

## 5. Deuda técnica

### 5.1 · Cobertura del frontend más allá del núcleo

La Fase 9 cubrió lo que falla en silencio: la política de contenido, el proxy, la sesión,
el acceso a datos, las acciones de identidad y perfil y los dos caminos del borrado. Las
pantallas de comunidad, integraciones y premium siguen sin tests propios. **Se cubren
cuando se toquen, no de golpe**: una suite escrita a posteriori sobre código que nadie va a
tocar es trabajo que envejece sin haberse usado.

### 5.2 · Transcodificación de vídeo

`DECISIONS.md §6.2` la pide y no está: exige `ffmpeg` en la imagen y una cola de trabajo.
Lo que sí se hace es rechazar el vídeo que se pasa de duración, que es lo que protege el
coste. Va con la migración a Celery.

### 5.3 · Subida directa al bucket

Descartada en Fase 2 por los tres motivos de [ADR-015](ARCHITECTURE.md). Se revisa cuando
el volumen de vídeo haga notar el paso por el proceso web.

---

## 6. Móvil

El runbook entero está en [MOVIL.md](MOVIL.md) y la pieza de código que hace falta en la
web —la verificación de dominio— está escrita e inerte sin dos variables. Falta la cuenta
de Play, el paquete y la ficha.

Y una decisión sin resolver: la política de pagos de Google choca con cobrar por Stripe. La
recomendación escrita es que la app de la tienda no venda nada y que premium se contrate en
la web ([MOVIL.md §2.3](MOVIL.md)), lo que exige distinguir en el frontend si se está
dentro de la app empaquetada. No está implementado a propósito: no hay contenedor contra el
que probarlo.

**Apple Health y Health Connect no son un pendiente sino una imposibilidad actual**: los
dos solo se leen desde el dispositivo, y la app móvil es esta misma web instalada
([ADR-033](ARCHITECTURE.md)). Llegan con el puente nativo de una carcasa, y esa carcasa se
construye cuando la petición pese más que su coste.

---

## Cómo mantener este fichero

Cuando algo de aquí se haga, se borra de aquí y se cuenta donde corresponda: un ADR si fue
una decisión, el cierre de fase en `PROJECT.md` si fue una fase, el runbook en `DEPLOY.md`
si cambia el despliegue. **Este índice no es el sitio donde se explican las cosas**; si una
entrada empieza a crecer, es que su contenido pertenece a otro fichero.
