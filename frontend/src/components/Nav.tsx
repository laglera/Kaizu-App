import Link from "next/link";

import { salir } from "@/lib/actions/auth";
import type { UserMe } from "@/lib/types";

const ENLACES = [
  { href: "/dashboard", texto: "Hoy" },
  { href: "/habitos", texto: "Hábitos" },
  { href: "/boleta", texto: "Boleta" },
  { href: "/companero", texto: "Compañero" },
  { href: "/perfil", texto: "Perfil" },
] as const;

export function Nav({ usuario, avisosSinLeer }: { usuario: UserMe; avisosSinLeer: number }) {
  return (
    <header className="border-borde bg-superficie border-b">
      <nav className="mx-auto flex w-full max-w-4xl flex-wrap items-center gap-x-5 gap-y-2 px-6 py-3">
        <Link href="/dashboard" className="text-marca font-semibold tracking-tight">
          Kaizu
        </Link>
        <ul className="flex flex-1 flex-wrap items-center gap-4 text-sm">
          {ENLACES.map((enlace) => (
            <li key={enlace.href}>
              <Link href={enlace.href} className="hover:text-marca">
                {enlace.texto}
              </Link>
            </li>
          ))}
          {/* El panel de moderación solo se enseña a quien lo tiene. La autorización real
              la hace el backend en cada endpoint; esto evita un enlace que da un 403. */}
          {usuario.es_admin ? (
            <li>
              <Link href="/admin" className="text-texto-suave hover:text-marca">
                Moderación
              </Link>
            </li>
          ) : null}
        </ul>

        <Link
          href="/notificaciones"
          className="text-texto-suave hover:text-texto relative text-sm"
          aria-label={
            avisosSinLeer > 0 ? `Avisos, ${avisosSinLeer} sin leer` : "Avisos, ninguno sin leer"
          }
        >
          Avisos
          {avisosSinLeer > 0 ? (
            <span className="bg-marca ml-1.5 rounded-full px-1.5 py-0.5 text-xs text-white">
              {avisosSinLeer > 9 ? "9+" : avisosSinLeer}
            </span>
          ) : null}
        </Link>

        {/* Cerrar sesión es un formulario y no un enlace: cambia estado del servidor
            (revoca el refresh), y eso no puede viajar en un GET que un prefetch dispare. */}
        <form action={salir}>
          <button type="submit" className="text-texto-suave hover:text-texto text-sm">
            Salir
          </button>
        </form>
      </nav>
    </header>
  );
}
