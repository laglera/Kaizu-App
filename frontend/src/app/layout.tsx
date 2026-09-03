import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";

import { getTema } from "@/lib/dal";

import "./globals.css";

const geistSans = Geist({ variable: "--font-geist-sans", subsets: ["latin"] });
const geistMono = Geist_Mono({ variable: "--font-geist-mono", subsets: ["latin"] });

export const metadata: Metadata = {
  title: "Kaizu",
  description: "Hábitos con evidencia real, progresión y compañía. Sin dinero de por medio.",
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
      <body className="bg-fondo text-texto flex min-h-full flex-col font-sans">{children}</body>
    </html>
  );
}
