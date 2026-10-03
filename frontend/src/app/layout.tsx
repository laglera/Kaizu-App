import type { Metadata, Viewport } from "next";
import { Geist, Geist_Mono } from "next/font/google";

import { Fondo } from "@/components/Fondo";
import { ServiceWorker } from "@/components/ServiceWorker";
import { cookies } from "next/headers";

import { escenaAlAzar, escenaPorId } from "@/lib/escenas";
import { COOKIE_ESCENA } from "@/lib/session";

import "./globals.css";

const geistSans = Geist({ variable: "--font-geist-sans", subsets: ["latin"] });
const geistMono = Geist_Mono({ variable: "--font-geist-mono", subsets: ["latin"] });

export const metadata: Metadata = {
  title: "Kaizu",
  description: "Hábitos con evidencia real, progresión y compañía. Sin dinero de por medio.",
};

/**
 * Cómo se comporta la ventana en el móvil (Fase 6).
 *
 * `viewportFit: "cover"` deja que la página llegue hasta los bordes físicos de la pantalla
 * —debajo de la muesca y del indicador de inicio— y es lo que activa las variables
 * `env(safe-area-inset-*)`. Sin él, iOS deja dos franjas del color de fondo del navegador
 * arriba y abajo, que es exactamente el aspecto de una web abierta dentro de una app.
 * Quien lo usa es `globals.css`, que aparta el contenido de esas zonas.
 *
 * `themeColor` pinta la barra de estado. Es el negro de reserva de `--fondo`: debajo de la
 * barra va la escena, que cambia de color en cada visita, y un tono oscuro es el único que
 * no choca con ninguna de las cuatro (ADR-044).
 *
 * No se toca `maximumScale` ni `userScalable`: impedir el zoom deja fuera a quien necesita
 * ampliar para leer, y ninguna pantalla de Kaizu se rompe al hacerlo.
 */
export const viewport: Viewport = {
  viewportFit: "cover",
  themeColor: "#0e0f12",
};

export default async function RootLayout({ children }: LayoutProps<"/">) {
  // La de la sesión, que pone el proxy. El azar solo cubre lo que no pasa por él.
  const escena = escenaPorId((await cookies()).get(COOKIE_ESCENA)?.value) ?? escenaAlAzar();

  return (
    <html lang="es" className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}>
      <body className="bg-fondo text-texto flex min-h-full flex-col font-sans">
        {/* En el layout raíz y no en cada pantalla, y leída de la cookie de la sesión: así
            es la misma en la pantalla de acceso, en el panel y después de cada refresco. */}
        <Fondo escena={escena} />
        {children}
        <ServiceWorker />
      </body>
    </html>
  );
}
