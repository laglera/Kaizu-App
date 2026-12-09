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
      <div className="tarjeta w-full max-w-md px-6 py-8 text-center">
        <h1>Algo ha fallado</h1>
        <p className="text-texto-suave mt-2 text-sm">
          No hemos podido cargar esta pantalla. Vuelve a intentarlo.
        </p>
        <button
          type="button"
          onClick={reset}
          className="rounded-control bg-texto hover:bg-texto-suave mt-6 inline-flex min-h-11 items-center justify-center px-5 py-2 text-[0.9375rem] font-semibold text-white transition-[background-color,transform] duration-150 active:scale-[0.98]"
        >
          Reintentar
        </button>
      </div>
    </main>
  );
}
