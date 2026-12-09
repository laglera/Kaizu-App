import type { ReactNode } from "react";

import { Logo } from "@/components/Logo";

/**
 * Marco de las pantallas sin sesión (ADR-047).
 *
 * En escritorio, la pantalla se parte en dos: a la izquierda un bloque índigo con lo que
 * es Kaizu y una rejilla que recuerda al resumen del año; a la derecha, el formulario
 * sobre el papel. En el móvil el bloque no cabe sin empujar el formulario fuera de la
 * vista, y queda solo el símbolo encima.
 *
 * Los formularios llegan dentro de una `Card`, que en el panel es una tarjeta blanca. Aquí
 * no: el formulario ya tiene su mitad de pantalla para él, y una tarjeta dentro sería una
 * caja dentro de una caja. Se le quitan el fondo, el borde y el relleno desde aquí
 * (`[&>.tarjeta]`) en vez de en cada formulario, que no saben dónde se pintan.
 */
export default function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <div className="flex flex-1">
      <aside className="bg-marca text-marca-contraste sticky top-0 hidden h-dvh w-[min(46%,44rem)] shrink-0 flex-col justify-between gap-12 p-12 lg:flex xl:p-14">
        <div className="flex items-center gap-2.5">
          <Logo className="h-8 w-8" />
          <span aria-hidden="true" className="text-xl font-bold tracking-tight">
            kaizu
          </span>
        </div>
        <Rejilla />
        <div className="flex max-w-md flex-col gap-4">
          <p className="text-5xl leading-[1.02] font-bold tracking-[-0.045em] xl:text-[3.25rem]">
            Un poco mejor,
            <br />
            cada día.
          </p>
          <p className="text-lg leading-relaxed text-white/85">
            Apunta lo que toca hoy, demuéstralo con una foto o una nota y mira cómo se llena tu año.
          </p>
        </div>
      </aside>

      <main className="flex flex-1 flex-col items-center justify-center px-5 py-10 sm:px-8">
        <div className="mb-8 flex items-center gap-2.5 self-center lg:hidden">
          <Logo className="text-texto h-8 w-8" />
          <span aria-hidden="true" className="text-xl font-bold tracking-tight">
            kaizu
          </span>
        </div>
        <div className="w-full max-w-sm [&>.tarjeta]:border-0 [&>.tarjeta]:bg-transparent [&>.tarjeta]:p-0">
          {children}
        </div>
      </main>
    </div>
  );
}

const COLUMNAS = 14;
const FILAS = 7;
const TONOS = ["bg-white/10", "bg-white/28", "bg-white/55", "bg-white/95"];

/**
 * Una semana de catorce días que se va llenando hacia la derecha, como el resumen del año
 * cuando se coge el hábito. Es decoración: los tonos salen de una función fija y no de
 * datos de nadie, y cada visita pinta la misma.
 */
function Rejilla() {
  const cuadros = Array.from({ length: COLUMNAS * FILAS }, (_, i) => {
    const columna = i % COLUMNAS;
    const x = Math.sin((i + 3) * 78.233) * 43758.5453;
    const v = (x - Math.floor(x)) * 0.55 + (columna / (COLUMNAS - 1)) * 0.55;
    return TONOS[v < 0.35 ? 0 : v < 0.6 ? 1 : v < 0.85 ? 2 : 3];
  });
  return (
    <div aria-hidden="true" className="grid max-w-md grid-cols-14 gap-1.5">
      {cuadros.map((tono, i) => (
        <span key={i} className={`aspect-square rounded-[5px] ${tono}`} />
      ))}
    </div>
  );
}
