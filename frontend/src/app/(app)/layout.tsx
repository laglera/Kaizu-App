import type { ReactNode } from "react";

import { Nav } from "@/components/Nav";
import { getUsuario } from "@/lib/dal";

/**
 * Marco de la aplicación con sesión.
 *
 * Pedir el perfil aquí hace dos cosas a la vez: pinta la navegación y verifica la sesión
 * contra el backend. `proxy.ts` solo mira si existe la cookie —es una comprobación
 * optimista—, así que esta es la que de verdad decide.
 */
export default async function AppLayout({ children }: { children: ReactNode }) {
  const usuario = await getUsuario();

  return (
    <>
      <Nav usuario={usuario} />
      <main className="mx-auto w-full max-w-4xl flex-1 px-6 py-10">{children}</main>
      <footer className="text-texto-suave mx-auto w-full max-w-4xl px-6 pb-8 text-xs">
        Tus datos son tuyos: puedes retirar el consentimiento de evidencia o borrar la cuenta entera
        desde tu perfil.
      </footer>
    </>
  );
}
