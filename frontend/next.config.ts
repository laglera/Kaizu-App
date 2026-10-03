import path from "node:path";

import type { NextConfig } from "next";

/**
 * Cabeceras de seguridad que no dependen de la petición (Fase 8, ADR-037).
 *
 * La que sí depende —la política de contenido, que lleva un nonce distinto cada vez— la
 * pone `src/proxy.ts`. Estas son fijas, así que se sirven desde aquí y llegan también a
 * lo que el proxy no toca: los estáticos, el service worker y el manifiesto.
 */
const CABECERAS = [
  // Sin esto un navegador puede decidir que un fichero "en realidad parece HTML" y
  // ejecutarlo, aunque se haya servido como otra cosa.
  { key: "X-Content-Type-Options", value: "nosniff" },
  // Duplica lo que hace `frame-ancestors` en la CSP, para los navegadores que aún no la
  // entienden. Cuesta una línea.
  { key: "X-Frame-Options", value: "DENY" },
  // Las URLs de Kaizu llevan códigos de invitación y de restablecimiento: no se manda la
  // ruta completa a un tercero al salir de aquí.
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  // La cámara sí se usa —para la evidencia— y por eso se permite en el propio origen; el
  // resto se cierra para que nada pueda pedirlos en nombre de Kaizu.
  {
    key: "Permissions-Policy",
    value: "camera=(self), microphone=(), geolocation=(), payment=(), interest-cohort=()",
  },
];

// HSTS solo en producción, y por el mismo motivo que en la API: el navegador recuerda
// esta cabecera por dominio, y un `localhost` marcado como solo-HTTPS es una tarde
// perdida en el siguiente proyecto que use ese puerto.
if (process.env.NODE_ENV === "production") {
  CABECERAS.push({
    key: "Strict-Transport-Security",
    value: "max-age=63072000; includeSubDomains",
  });
}

const nextConfig: NextConfig = {
  // El repo es un monorepo (frontend/ + backend/): se fija la raíz de Turbopack aquí
  // para que no la infiera de un lockfile de fuera del proyecto.
  turbopack: {
    root: path.join(__dirname),
  },
  images: {
    // 85 es la de las escenas de fondo (ver `components/Fondo.tsx`); 75 se queda como la de
    // siempre. La lista es cerrada a propósito: Next 16 la exige para que nadie pueda
    // pedirle al optimizador cualquier calidad y gastarle CPU.
    qualities: [75, 85],
  },
  async headers() {
    return [{ source: "/:path*", headers: CABECERAS }];
  },
};

export default nextConfig;
