import type { MetadataRoute } from "next";

/**
 * Manifiesto de la aplicación instalable.
 *
 * No es un capricho de PWA: **en iPhone las notificaciones push solo funcionan si la app
 * está añadida a la pantalla de inicio**, y para poder añadirla hace falta esto. Sin
 * manifiesto, Safari guarda un marcador con una captura de la página y el push nunca llega.
 */
export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "Kaizu",
    short_name: "Kaizu",
    description: "Hábitos que se demuestran, no que se marcan.",
    start_url: "/dashboard",
    display: "standalone",
    background_color: "#faf9f7",
    theme_color: "#2f6f4e",
    lang: "es-ES",
    icons: [
      { src: "/icono-192.png", sizes: "192x192", type: "image/png" },
      { src: "/icono-512.png", sizes: "512x512", type: "image/png", purpose: "any" },
    ],
  };
}
