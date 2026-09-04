import type { Metadata, Viewport } from "next";
import { Geist, Geist_Mono } from "next/font/google";

import { ServiceWorker } from "@/components/ServiceWorker";
import { getTema } from "@/lib/dal";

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
 * dibuja una raya. Se declara en los dos esquemas —el sistema elige— y no depende del tema
 * premium elegido, que solo redefine la familia de la marca.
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

/**
 * `data-tema` va en `<html>` y no en un contenedor de dentro: los tokens de color se
 * definen en `:root`, y sobrescribirlos más abajo dejaría fuera lo que se pinta contra el
 * fondo del documento. Se resuelve aquí aunque este layout envuelva también las pantallas
 * sin sesión: `getTema` devuelve el tema libre cuando no hay nadie dentro, sin redirigir.
 */
export default async function RootLayout({ children }: LayoutProps<"/">) {
  const tema = await getTema();

  return (
    <html
      lang="es"
      data-tema={tema}
      className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}
    >
      <body className="bg-fondo text-texto flex min-h-full flex-col font-sans">
        {children}
        <ServiceWorker />
      </body>
    </html>
  );
}
