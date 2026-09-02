import type { Metadata } from "next";

import { Analitica } from "@/components/Analitica";
import { getAnalitica } from "@/lib/dal";

export const metadata: Metadata = { title: "Analítica · Kaizu" };

const VENTANAS = [30, 90, 365];

export default async function AnaliticaPage({ searchParams }: PageProps<"/analitica">) {
  const params = await searchParams;
  const pedidos = Number(params.dias);
  const dias = VENTANAS.includes(pedidos) ? pedidos : 90;

  const datos = await getAnalitica(dias);

  return (
    <div className="flex flex-col gap-6">
      <header>
        <h1>Cómo vas</h1>
        <p className="text-texto-suave mt-1 max-w-prose text-sm">
          Del {formatear(datos.desde, datos.hasta)} al {formatear(datos.hasta, datos.hasta)},
          comparado con los {datos.dias} días anteriores. El día de hoy entra mañana, cuando se
          cierre.
        </p>
      </header>

      <Analitica datos={datos} dias={dias} />

      <section className="border-borde rounded-caja border border-dashed p-5">
        <h2>Llévate estos números</h2>
        <p className="text-texto-suave mt-2 max-w-prose text-sm">
          El resumen semanal en CSV es el que se pega en una hoja de cálculo para dibujar tus
          propias gráficas. Para guardarlo como PDF, usa la versión imprimible de la boleta.
        </p>
        <div className="mt-3 flex flex-wrap gap-4 text-sm">
          <a className="text-marca underline" href="/api/export/semanas.csv">
            Semanas (CSV)
          </a>
          <a className="text-marca underline" href="/api/export/dias.csv">
            Días (CSV)
          </a>
          <a className="text-marca underline" href="/boleta/imprimir">
            Versión imprimible (PDF)
          </a>
        </div>
      </section>
    </div>
  );
}

/**
 * El año solo aparece cuando el periodo lo cruza: "del 2 de septiembre al 1 de
 * septiembre" es igual de cierto y no se entiende.
 */
function formatear(iso: string, hasta: string): string {
  const fecha = new Date(iso);
  const cruzaAnio = fecha.getUTCFullYear() !== new Date(hasta).getUTCFullYear();
  return fecha.toLocaleDateString("es-ES", {
    day: "numeric",
    month: "long",
    ...(cruzaAnio ? { year: "numeric" as const } : {}),
  });
}
