"use client";

import { useEffect } from "react";

/**
 * Registra el service worker en cuanto la página termina de cargar.
 *
 * Hasta la Fase 6 el registro solo ocurría al activar los avisos, en el perfil. Eso dejaba
 * la pantalla sin red (`/offline.html`) sin servir para nadie que no hubiera pasado por
 * ahí, que es justo quien más la necesita: alguien que acaba de instalar la aplicación y
 * entra por primera vez en el metro. Registrarlo aquí no activa ninguna notificación —el
 * permiso se sigue pidiendo con un botón y una explicación delante— solo deja el worker
 * listo.
 *
 * Se espera al evento `load` para no competir por el ancho de banda con la primera
 * pantalla: el worker no hace falta hasta la siguiente navegación.
 *
 * No devuelve nada visible y no falla ruidosamente: en un navegador sin soporte, o servido
 * sin HTTPS, `register` rechaza y la aplicación funciona igual que antes.
 */
export function ServiceWorker() {
  useEffect(() => {
    if (!("serviceWorker" in navigator)) return;

    const registrar = () => void navigator.serviceWorker.register("/sw.js").catch(() => {});

    if (document.readyState === "complete") {
      registrar();
      return;
    }

    window.addEventListener("load", registrar, { once: true });
    return () => window.removeEventListener("load", registrar);
  }, []);

  return null;
}
