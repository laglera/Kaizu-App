"use client";

import { useEffect } from "react";

/**
 * Frontera de error de último recurso.
 *
 * Cubre lo que queda fuera del marco con sesión (acceso, recuperación de contraseña,
 * confirmación de correo). No usa las piezas de `ui.tsx` a propósito: si lo que ha
 * fallado es la propia carga del cliente, cuantas menos dependencias tenga esta pantalla,
 * más probable es que llegue a pintarse.
 */
export default function ErrorGlobal({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  useEffect(() => {
    console.error(error);
  }, [error]);

  return (
    <main className="flex flex-1 items-center justify-center px-6 py-12">
      <div className="cristal w-full max-w-md px-6 py-8 text-center">
        <h1>Algo ha fallado</h1>
        <p className="text-texto-suave mt-2 text-sm">
          No hemos podido cargar esta pantalla. Vuelve a intentarlo.
        </p>
        <button
          type="button"
          onClick={reset}
          className="rounded-control mt-6 inline-flex items-center justify-center border border-white/40 bg-white/28 px-5 py-2 text-sm font-semibold text-white transition-[background-color,transform] duration-150 hover:bg-white/38 active:scale-[0.98]"
        >
          Reintentar
        </button>
      </div>
    </main>
  );
}
