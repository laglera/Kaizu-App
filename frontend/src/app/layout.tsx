import type { Metadata, Viewport } from "next";
import { Geist, Geist_Mono } from "next/font/google";

import { ServiceWorker } from "@/components/ServiceWorker";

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
 * `themeColor` pinta la barra de estado. Va con el valor de `--superficie` y no con el de
 * la marca porque debajo de la barra hay una navegación de ese color: cualquier otro tono
 * dibuja una raya. Se declara en los dos esquemas y el sistema elige.
 *
 * No se toca `maximumScale` ni `userScalable`: impedir el zoom deja fuera a quien necesita
 * ampliar para leer, y ninguna pantalla de Kaizu se rompe al hacerlo.
 */
export const viewport: Viewport = {
  viewportFit: "cover",
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#ffffff" },
    { media: "(prefers-color-scheme: dark)", color: "#181b1a" },
  ],
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="es" className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}>
      <body className="bg-fondo text-texto flex min-h-full flex-col font-sans">
        {children}
        <ServiceWorker />
      </body>
    </html>
  );
}
