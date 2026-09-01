import type { Metadata } from "next";

import { Card } from "@/components/ui";
import { getLogros } from "@/lib/dal";
import type { LogroItem } from "@/lib/types";

export const metadata: Metadata = { title: "Insignias · Kaizu" };

export default async function LogrosPage() {
  const logros = await getLogros();

  return (
    <div className="flex flex-col gap-6">
      <header>
        <h1>Insignias</h1>
        <p className="text-texto-suave mt-1 max-w-prose text-sm">
          {logros.desbloqueados} de {logros.total}. No dan monedas, XP ni ventajas: son solo el
          recuerdo de algo que hiciste.
        </p>
      </header>

      <ul className="grid gap-3 sm:grid-cols-2">
        {logros.items.map((logro) => (
          <Insignia key={logro.slug} logro={logro} />
        ))}
      </ul>
    </div>
  );
}

/**
 * Una insignia, con su progreso si aún no está.
 *
 * La bloqueada no se oculta ni se tapa con interrogaciones: saber qué se persigue es lo
 * que hace que se persiga. Lo único que la distingue es el tono apagado y la barra.
 */
function Insignia({ logro }: { logro: LogroItem }) {
  const porcentaje = Math.min(100, (logro.progreso / logro.umbral) * 100);

  return (
    <li>
      <Card className={logro.desbloqueado ? "" : "opacity-70"}>
        <div className="flex items-baseline justify-between gap-3">
          <h2 className="text-base">{logro.nombre}</h2>
          {logro.desbloqueado && logro.desbloqueado_en ? (
            <span className="text-texto-suave shrink-0 text-xs">
              {new Date(logro.desbloqueado_en).toLocaleDateString("es-ES")}
            </span>
          ) : null}
        </div>
        <p className="text-texto-suave mt-1 text-sm">{logro.descripcion}</p>

        {logro.desbloqueado ? null : (
          <div className="mt-3">
            <div className="text-texto-suave flex justify-between text-xs">
              <span>
                {logro.progreso} de {logro.umbral}
              </span>
            </div>
            <div
              role="meter"
              aria-valuenow={logro.progreso}
              aria-valuemin={0}
              aria-valuemax={logro.umbral}
              aria-label={`Progreso de ${logro.nombre}`}
              className="border-borde rounded-pastilla mt-1 h-1.5 overflow-hidden border"
            >
              <div
                className="bg-marca rounded-pastilla h-full"
                style={{ width: `${porcentaje}%` }}
              />
            </div>
          </div>
        )}
      </Card>
    </li>
  );
}
