import type { ReactNode } from "react";

/**
 * Marco de las pantallas sin sesión: una sola columna centrada, sin navegación.
 *
 * La marca va en pequeño y arriba, no como titular: quien llega aquí viene a entrar o a
 * crear la cuenta, y el encabezado de esa tarea es lo que tiene que dominar la pantalla.
 * Un logotipo grande compitiendo con el h1 deja las dos cosas a medias.
 */
export default function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <main className="flex flex-1 items-center justify-center px-6 py-12">
      <div className="w-full max-w-md">
        <header className="mb-8 text-center">
          <p className="text-marca font-semibold tracking-tight">Kaizu</p>
          <p className="text-texto-suave mt-1 text-sm">
            Hábitos con evidencia real, progresión y compañía.
          </p>
        </header>
        {children}
      </div>
    </main>
  );
}
