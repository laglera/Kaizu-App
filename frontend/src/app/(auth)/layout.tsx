import type { ReactNode } from "react";

import { Logo } from "@/components/Logo";

/**
 * Marco de las pantallas sin sesión: el símbolo y una columna estrecha centrada sobre la
 * escena (ADR-044).
 *
 * El símbolo va montado sobre el borde superior del panel, medio dentro y medio fuera,
 * como en el diseño: es lo único de marca que hay en la pantalla y así no necesita un
 * hueco propio encima del formulario. Lo que sí necesita es que el panel deje sitio
 * debajo de él, y eso se pide aquí para todos (`[&>.cristal]:pt-10`) en vez de en cada
 * formulario, que no saben que hay un símbolo encima.
 */
export default function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <main className="flex flex-1 items-center justify-center px-4 py-12">
      <div className="relative w-full max-w-sm pt-5 [&>.cristal]:pt-10">
        <Logo className="absolute top-0 left-1/2 z-10 h-11 w-11 -translate-x-1/2 drop-shadow-[0_2px_6px_rgb(0_0_0/0.25)]" />
        {children}
      </div>
    </main>
  );
}
