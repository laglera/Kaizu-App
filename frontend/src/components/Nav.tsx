"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { salir } from "@/lib/actions/auth";
import type { UserMe } from "@/lib/types";

const ENLACES = [
  { href: "/dashboard", texto: "Hoy" },
  { href: "/habitos", texto: "Hábitos" },
  { href: "/boleta", texto: "Boleta" },
  { href: "/companero", texto: "Pareja" },
  { href: "/clan", texto: "Clan" },
  { href: "/liga", texto: "Liga" },
  { href: "/perfil", texto: "Perfil" },
] as const;

/**
 * Navegación principal.
 *
 * En escritorio va toda en una línea: una barra que se parte en dos filas al llegar al
 * sexto enlace se lee como un fallo de maquetación, no como una decisión. Por debajo de
 * `md` se separa en dos filas a propósito (marca y acciones arriba, secciones abajo con
 * desplazamiento lateral), que es la forma en la que se comportan las apps y no un
 * accidente del `flex-wrap`.
 *
 * Es cliente por `usePathname`: marcar dónde estás con `aria-current` es lo que evita
 * que seis enlaces idénticos obliguen a mirar la URL para saber en qué pantalla estás.
 *
 * Va dentro de un `<nav>` de verdad desde la Fase 6. Sirve para tres cosas: el lector de
 * pantalla ofrece saltarla, la app instalada la anuncia como región de navegación, y la
 * hoja de impresión —que la esconde con `header:has(nav)` (ADR-025)— vuelve a encontrarla.
 * Sin ese elemento, la boleta impresa salía con la barra de secciones encima.
 */
export function Nav({ usuario, avisosSinLeer }: { usuario: UserMe; avisosSinLeer: number }) {
  const ruta = usePathname();

  const enlaces = usuario.es_admin
    ? [...ENLACES, { href: "/admin", texto: "Moderación" } as const]
    : ENLACES;

  return (
    // `pt-segura` reserva el alto de la muesca: la barra va fija arriba y con
    // `viewport-fit=cover` el borde de la pantalla es el borde físico, no el del contenido.
    <header className="border-borde bg-superficie pt-segura sticky top-0 z-10 border-b">
      <nav aria-label="Principal" className="mx-auto w-full max-w-4xl px-6">
        <div className="flex h-14 items-center gap-6">
          <Link href="/dashboard" className="text-marca shrink-0 font-semibold tracking-tight">
            Kaizu
          </Link>

          <ul className="hidden flex-1 items-center gap-5 text-sm md:flex">
            {enlaces.map((enlace) => (
              <li key={enlace.href}>
                <EnlaceSeccion enlace={enlace} ruta={ruta} />
              </li>
            ))}
          </ul>

          <div className="ml-auto flex items-center gap-4 md:ml-0">
            <Link
              href="/notificaciones"
              className="text-texto-suave hover:text-texto flex items-center gap-1.5 text-sm transition-colors"
              aria-current={ruta === "/notificaciones" ? "page" : undefined}
              aria-label={
                avisosSinLeer > 0 ? `Avisos, ${avisosSinLeer} sin leer` : "Avisos, ninguno sin leer"
              }
            >
              Avisos
              {avisosSinLeer > 0 ? (
                <span className="bg-marca text-marca-contraste rounded-pastilla px-1.5 py-0.5 text-xs font-medium">
                  {avisosSinLeer > 9 ? "9+" : avisosSinLeer}
                </span>
              ) : null}
            </Link>

            {/* Cerrar sesión es un formulario y no un enlace: cambia estado del servidor
                (revoca el refresh), y eso no puede viajar en un GET que un prefetch dispare. */}
            <form action={salir}>
              <button
                type="submit"
                className="text-texto-suave hover:text-texto text-sm transition-colors"
              >
                Salir
              </button>
            </form>
          </div>
        </div>

        {/* Las mismas secciones en móvil. `-mx-6 px-6` deja que el desplazamiento llegue
            hasta el borde de la pantalla en vez de cortarse dentro del contenedor. */}
        <ul className="border-borde/70 -mx-6 flex items-center gap-5 overflow-x-auto border-t px-6 py-2.5 text-sm md:hidden">
          {enlaces.map((enlace) => (
            <li key={enlace.href} className="shrink-0">
              <EnlaceSeccion enlace={enlace} ruta={ruta} />
            </li>
          ))}
        </ul>
      </nav>
    </header>
  );
}

function EnlaceSeccion({
  enlace,
  ruta,
}: {
  enlace: { href: string; texto: string };
  ruta: string;
}) {
  const activo = ruta === enlace.href || ruta.startsWith(`${enlace.href}/`);
  return (
    <Link
      href={enlace.href}
      aria-current={activo ? "page" : undefined}
      className={`transition-colors ${
        activo ? "text-texto font-medium" : "text-texto-suave hover:text-texto"
      }`}
    >
      {enlace.texto}
    </Link>
  );
}
