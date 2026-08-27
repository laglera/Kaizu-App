import type { ReactNode } from "react";

/** Marco de las pantallas sin sesión: una sola columna centrada, sin navegación. */
export default function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <main className="flex flex-1 items-center justify-center px-6 py-12">
      <div className="w-full max-w-md">
        <header className="mb-8 text-center">
          <p className="text-marca text-2xl font-semibold tracking-tight">Kaizu</p>
          <p className="text-texto-suave mt-1 text-sm">
            Hábitos con evidencia real, progresión y compañía.
          </p>
        </header>
        {children}
      </div>
    </main>
  );
}
