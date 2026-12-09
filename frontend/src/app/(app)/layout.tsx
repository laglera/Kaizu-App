import type { ReactNode } from "react";

import { getUsuario } from "@/lib/dal";

/**
 * Marco de la aplicación con sesión.
 *
 * Ya no pinta navegación: el panel es la única pantalla (ADR-044). Sigue pidiendo el
 * perfil, y no por adorno: es la llamada que verifica la sesión contra el backend.
 * `proxy.ts` solo mira si existe la cookie —es una comprobación optimista—, así que esta
 * es la que de verdad decide. `cache()` la comparte con la página.
 */
export default async function AppLayout({ children }: { children: ReactNode }) {
  await getUsuario();
  return (
    <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-5 sm:px-6 sm:py-8">{children}</main>
  );
}
