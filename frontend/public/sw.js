/**
 * Service worker de Kaizu: avisos push y una sola pantalla para cuando no hay red.
 *
 * **Sigue sin cachear la aplicación.** Un service worker que sirve respuestas guardadas es
 * la forma más rápida de que alguien vea el HUD de ayer —vida, racha y nivel congelados— y
 * crea que está todo bien cuando lleva un día sin registrar nada. Aquí no se guarda ni una
 * pantalla del producto: la única respuesta almacenada es `/offline.html`, que no contiene
 * ningún dato.
 *
 * Lo que cambió en la Fase 6 es el contexto, no el criterio. Instalada en la pantalla de
 * inicio, la aplicación no tiene barra de direcciones: si una navegación falla sin red, lo
 * que queda es la pantalla de error del navegador dentro de una ventana sin botón de
 * recarga, y de ahí solo se sale cerrando la app. Por eso hay una pantalla propia, y por
 * eso no hace nada más.
 */

// Al subir de versión, `activate` borra todo lo anterior. Súbela si cambia `PRECACHE`.
const CACHE = "kaizu-v4";

const RUTA_OFFLINE = "/offline.html";
const FONDO_OFFLINE = "/escenas/cielo-sin-conexion.jpg";

// La pantalla sin red, su icono y su fondo. `offline.html` es HTML con los estilos dentro a
// propósito: es lo único que tiene que poder pintarse sin conexión, y no puede depender de
// una hoja de estilos ni de un chunk de JavaScript con hash de compilación, que cambian en
// cada despliegue y no estarían en esta caché.
const PRECACHE = [RUTA_OFFLINE, "/icono-192.png", FONDO_OFFLINE];

self.addEventListener("install", (evento) => {
  evento.waitUntil(
    caches
      .open(CACHE)
      .then((cache) => cache.addAll(PRECACHE))
      // Sin esto, la pantalla sin red del despliegue nuevo esperaría a que se cierren
      // todas las pestañas abiertas. No hay riesgo de mezclar versiones: no se sirve nada
      // guardado mientras haya red.
      .then(() => self.skipWaiting()),
  );
});

self.addEventListener("activate", (evento) => {
  evento.waitUntil(
    caches
      .keys()
      .then((nombres) =>
        Promise.all(nombres.filter((n) => n !== CACHE).map((n) => caches.delete(n))),
      )
      .then(() => self.clients.claim()),
  );
});

/**
 * Solo las navegaciones, solo cuando fallan.
 *
 * `mode: "navigate"` deja fuera todo lo demás: las peticiones a la API, los datos que pide
 * el enrutador al moverse entre pantallas y las Server Actions siguen yendo a la red sin
 * pasar por aquí. Y el método tiene que ser `GET`: un envío de formulario que falla no se
 * puede contestar con una página, porque el navegador daría por hecho que se envió.
 */
self.addEventListener("fetch", (evento) => {
  const peticion = evento.request;
  if (peticion.method !== "GET") return;

  // El fondo de la pantalla sin red es la única petición que no es una navegación y que
  // se contesta desde aquí: la pide `offline.html`, y sin red no llegaría a ningún sitio.
  // Primero la red, para que con conexión se sirva la imagen del despliegue y no la copia.
  if (peticion.mode !== "navigate") {
    if (new URL(peticion.url).pathname === FONDO_OFFLINE) {
      evento.respondWith(
        fetch(peticion).catch(async () => {
          const guardada = await (await caches.open(CACHE)).match(FONDO_OFFLINE);
          return guardada ?? Response.error();
        }),
      );
    }
    return;
  }

  evento.respondWith(
    fetch(peticion).catch(async () => {
      const cache = await caches.open(CACHE);
      const guardada = await cache.match(RUTA_OFFLINE);
      return guardada ?? Response.error();
    }),
  );
});

self.addEventListener("push", (evento) => {
  if (!evento.data) return;

  let aviso;
  try {
    aviso = evento.data.json();
  } catch {
    // Un push sin JSON válido no debería llegar, pero si llega vale más un aviso escueto
    // que ninguno.
    aviso = { titulo: "Kaizu", cuerpo: evento.data.text(), url: "/dashboard" };
  }

  evento.waitUntil(
    self.registration.showNotification(aviso.titulo ?? "Kaizu", {
      body: aviso.cuerpo ?? "",
      icon: "/icono-192.png",
      badge: "/icono-192.png",
      // Agrupa por destino: tres recordatorios del mismo día no deben apilarse como tres
      // avisos distintos en la bandeja.
      tag: aviso.url ?? "/dashboard",
      data: { url: aviso.url ?? "/dashboard" },
    }),
  );
});

self.addEventListener("notificationclick", (evento) => {
  evento.notification.close();
  const destino = evento.notification.data?.url ?? "/dashboard";

  evento.waitUntil(
    // Si ya hay una pestaña de Kaizu abierta se reutiliza en vez de abrir otra: abrir la
    // quinta pestaña de la misma aplicación es una forma de castigar al que hace caso.
    self.clients.matchAll({ type: "window", includeUncontrolled: true }).then((ventanas) => {
      for (const ventana of ventanas) {
        if (ventana.url.includes(destino) && "focus" in ventana) return ventana.focus();
      }
      for (const ventana of ventanas) {
        if ("navigate" in ventana) return ventana.navigate(destino).then((v) => v?.focus());
      }
      return self.clients.openWindow(destino);
    }),
  );
});
