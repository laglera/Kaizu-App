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
 * `themeColor` pinta la barra de estado. Es el papel de `--fondo` (ADR-047): así la barra
 * se funde con la página en vez de cortarla con una franja de otro color.
 *
 * No se toca `maximumScale` ni `userScalable`: impedir el zoom deja fuera a quien necesita
 * ampliar para leer, y ninguna pantalla de Kaizu se rompe al hacerlo.
 */
export const viewport: Viewport = {
  viewportFit: "cover",
  themeColor: "#f4f2ec",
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
