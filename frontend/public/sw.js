/**
 * Service worker de Kaizu: solo notificaciones push.
 *
 * No cachea nada ni intercepta peticiones a propósito. Un service worker que sirve
 * respuestas guardadas es la forma más rápida de que alguien vea el HUD de ayer —vida,
 * racha y nivel congelados— y crea que la aplicación está rota. Aquí el único trabajo es
 * recibir el aviso y abrir la pantalla correcta al tocarlo.
 */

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
