import Link from "next/link";

import { salir } from "@/lib/actions/auth";
import type { UserMe } from "@/lib/types";

const ENLACES = [
  { href: "/dashboard", texto: "Panel" },
  { href: "/habitos", texto: "Mis hábitos" },
  { href: "/perfil", texto: "Perfil" },
] as const;

export function Nav({ usuario }: { usuario: UserMe }) {
  return (
    <header className="border-borde bg-superficie border-b">
      <nav className="mx-auto flex w-full max-w-4xl items-center gap-6 px-6 py-3">
        <Link href="/dashboard" className="text-marca font-semibold tracking-tight">
          Kaizu
        </Link>
        <ul className="flex flex-1 items-center gap-4 text-sm">
          {ENLACES.map((enlace) => (
            <li key={enlace.href}>
              <Link href={enlace.href} className="hover:text-marca">
                {enlace.texto}
              </Link>
            </li>
          ))}
        </ul>
        <span className="text-texto-suave hidden text-sm sm:inline">
          {usuario.display_name ?? usuario.username}
        </span>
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
