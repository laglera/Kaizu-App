import type { ReactNode } from "react";

import { Nav } from "@/components/Nav";
import { getNotificaciones, getUsuario } from "@/lib/dal";

/**
 * Marco de la aplicación con sesión.
 *
 * Pedir el perfil aquí hace dos cosas a la vez: pinta la navegación y verifica la sesión
 * contra el backend. `proxy.ts` solo mira si existe la cookie —es una comprobación
 * optimista—, así que esta es la que de verdad decide.
 *
 * El contador de avisos se pide aquí y no en cada página: es un número que aparece en
 * todas, y `cache()` lo deduplica dentro de la misma petición. Si la llamada falla, la
 * navegación se pinta sin contador antes que romper la pantalla entera por un badge.
 */
export default async function AppLayout({ children }: { children: ReactNode }) {
  const [usuario, avisos] = await Promise.all([
    getUsuario(),
    getNotificaciones().catch(() => ({ no_leidas: 0, items: [] })),
  ]);

  return (
    <>
      <Nav usuario={usuario} avisosSinLeer={avisos.no_leidas} />
      <main className="mx-auto w-full max-w-4xl flex-1 px-6 py-10">{children}</main>
      <footer className="text-texto-suave mx-auto w-full max-w-4xl px-6 pb-8 text-xs">
        Tus datos son tuyos: puedes exportarlos, retirar el consentimiento de evidencia o borrar la
        cuenta entera desde tu perfil.
      </footer>
    </>
  );
}
