import type { MetadataRoute } from "next";

/**
 * Manifiesto de la aplicación instalable.
 *
 * No es un capricho de PWA: **en iPhone las notificaciones push solo funcionan si la app
 * está añadida a la pantalla de inicio**, y para poder añadirla hace falta esto. Sin
 * manifiesto, Safari guarda un marcador con una captura de la página y el push nunca llega.
 *
 * Desde la Fase 6 este fichero es también la fuente que lee el empaquetador de Google Play:
 * la TWA saca de aquí el nombre, los iconos, el color y el ámbito
 * ([ADR-033](../../../ARCHITECTURE.md), runbook en [MOVIL.md](../../../MOVIL.md)). Un campo
 * que se cambie aquí cambia la app publicada, así que conviene tratarlos como contrato.
 */
export default function manifest(): MetadataRoute.Manifest {
  return {
    // La identidad de la app instalada. Se fija explícitamente al valor que hasta ahora
    // era implícito —el `start_url`— porque cambiar el `id` no actualiza la app: instala
    // otra distinta al lado de la que ya está en la pantalla de inicio.
    id: "/dashboard",
    name: "Kaizu",
    short_name: "Kaizu",
    description: "Hábitos que se demuestran, no que se marcan.",
    start_url: "/dashboard",
    // Todo el producto vive bajo la raíz, incluidas las pantallas sin sesión: sin esto,
    // el ámbito implícito sería el del `start_url` y cerrar sesión sacaría a la persona
    // de la app instalada al navegador. Es además obligatorio para la TWA de Play.
    scope: "/",
    display: "standalone",
    // La orientación no se bloquea a propósito. Un móvil sujeto a un soporte fijo o en
    // horizontal es un caso de accesibilidad real, y forzar el retrato lo rompe para
    // ganar una coherencia visual que aquí no hace falta: no hay ninguna pantalla que
    // dependa de la forma del dispositivo.
    // Los dos colores son los tokens reales de `globals.css` y no un verde de marca: el
    // fondo del arranque es `--fondo` porque es lo que va a haber debajo cuando termine, y
    // el color de tema es `--superficie` porque la barra de estado tiene que continuar la
    // barra de navegación. Una franja verde encima de un encabezado blanco se lee como una
    // pieza pegada. Ninguno de los cuatro temas premium redefine `--superficie`, así que
    // este valor vale para todos.
    background_color: "#fbfbfa",
    theme_color: "#ffffff",
    lang: "es-ES",
    categories: ["health", "lifestyle", "productivity"],
    // Si la app ya está abierta, el toque en un aviso o en un acceso directo vuelve a esa
    // ventana en vez de abrir otra. Es la misma regla que ya aplica el service worker al
    // pulsar una notificación.
    launch_handler: { client_mode: "navigate-existing" },
    icons: [
      { src: "/icono-192.png", sizes: "192x192", type: "image/png", purpose: "any" },
      { src: "/icono-512.png", sizes: "512x512", type: "image/png", purpose: "any" },
      // El mismo dibujo declarado aparte como `maskable`: Android lo recorta con la forma
      // del lanzador y solo garantiza el 80% central. La "K" cabe de sobra ahí dentro y el
      // fondo es liso, así que no hace falta una segunda imagen. Va en una entrada propia
      // y no como `"any maskable"`: hay navegadores que, con el valor combinado, usan la
      // versión recortada también para el icono normal y la enseñan con margen de más.
      { src: "/icono-512.png", sizes: "512x512", type: "image/png", purpose: "maskable" },
    ],
    // Accesos directos al mantener pulsado el icono. Son los tres sitios a los que se
    // entra con una intención concreta ya formada; el resto de la aplicación se navega
    // desde dentro.
    shortcuts: [
      { name: "Completar un hábito", short_name: "Hoy", url: "/dashboard" },
      { name: "Mi clan", short_name: "Clan", url: "/clan" },
      { name: "Mi boleta", short_name: "Boleta", url: "/boleta" },
    ],
  };
}
