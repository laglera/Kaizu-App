import Link from "next/link";

/**
 * 404.
 *
 * Sin navegación: llega gente sin sesión (un enlace de invitación caducado, una URL mal
 * copiada) y una barra con "Hoy" y "Perfil" que no se pueden abrir confunde más que
 * ayuda. Un solo camino de vuelta.
 */
export default function NoEncontrado() {
  return (
    <main className="flex flex-1 items-center justify-center px-6 py-12">
      <div className="tarjeta w-full max-w-md px-6 py-8 text-center">
        <p className="text-texto-suave font-mono text-sm">404</p>
        <h1 className="mt-2">Esta página no existe</h1>
        <p className="text-texto-suave mt-2 text-sm">
          Puede que el enlace esté mal copiado, o que apuntara a algo que ya se ha borrado.
        </p>
        <Link
          href="/dashboard"
          className="rounded-control bg-texto hover:bg-texto-suave mt-6 inline-flex min-h-11 items-center justify-center px-5 py-2 text-[0.9375rem] font-semibold text-white transition-[background-color,transform] duration-150 active:scale-[0.98]"
        >
          Volver a Kaizu
        </Link>
      </div>
    </main>
  );
}
