import type { Metadata } from "next";
import Link from "next/link";

import { BotonImprimir } from "@/components/BotonImprimir";
import { getAnalitica, getBoleta, getUsuario } from "@/lib/dal";

export const metadata: Metadata = { title: "Boleta imprimible · Kaizu" };

/** Cuánto entra en la tabla de semanas: 90 días con premium, los 30 libres sin él (ADR-029). */
const DIAS_PREMIUM = 90;
const DIAS_LIBRES = 30;

/**
 * La boleta en formato papel, que es también el PDF.
 *
 * No se genera ningún PDF en el servidor (ADR-025): esta página lleva estilos de
 * impresión y el navegador la guarda como PDF con un par de clics. A cambio, el fichero
 * sale con la tipografía y los datos reales de la aplicación en vez de con una
 * reconstrucción aparte que habría que mantener sincronizada.
 *
 * Todo lo que aquí se enseña es agregado: ni una foto, ni el nombre de nadie más. Un PDF
 * se manda por correo y se sube a un grupo, y lo que sale de la aplicación en un fichero
 * ya no vuelve.
 */
export default async function BoletaImprimiblePage() {
  const [usuario, boleta] = await Promise.all([getUsuario(), getBoleta()]);
  // La página es anterior a premium y pedía siempre 90 días. Desde la Fase 5 eso es un
  // 403 para quien no paga, y la boleta entera acababa en la pantalla de error.
  const analitica = await getAnalitica(usuario.premium ? DIAS_PREMIUM : DIAS_LIBRES);

  return (
    <div className="flex flex-col gap-6">
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1>Boleta de {usuario.display_name ?? usuario.username}</h1>
          <p className="text-texto-suave mt-1 text-sm">
            Del {formatear(boleta.desde)} al {formatear(boleta.hasta)} · nivel {boleta.nivel} ·{" "}
            {boleta.liga}
          </p>
        </div>
        <div className="no-imprimir flex gap-2">
          <BotonImprimir />
        </div>
      </header>

      <section className="grid grid-cols-2 gap-4 sm:grid-cols-4">
        <Dato etiqueta="Cumplimiento" valor={`${boleta.cumplimiento}%`} />
        <Dato etiqueta="Días perfectos" valor={String(boleta.dias_perfectos)} />
        <Dato etiqueta="Mejor racha" valor={`${boleta.racha_maxima} días`} />
        <Dato etiqueta="XP del mes" valor={boleta.xp_ganado.toLocaleString("es-ES")} />
      </section>

      <section>
        <h2>Hábito a hábito</h2>
        <table className="mt-3 w-full text-sm">
          <thead className="text-texto-suave text-left text-xs">
            <tr className="border-borde border-b">
              <th className="py-2 pr-4 font-medium">Hábito</th>
              <th className="py-2 pr-4 font-medium">Cumplidos</th>
              <th className="py-2 pr-4 font-medium">%</th>
              <th className="py-2 font-medium">Acumulado</th>
            </tr>
          </thead>
          <tbody>
            {boleta.por_habito.map((metrica) => (
              <tr key={metrica.habit_id} className="border-borde border-b last:border-0">
                <td className="py-2 pr-4">{metrica.nombre}</td>
                <td className="py-2 pr-4 font-mono">
                  {metrica.cumplidos}/{metrica.programados}
                </td>
                <td className="py-2 pr-4 font-mono">{metrica.porcentaje}%</td>
                <td className="py-2">
                  {metrica.metrica_total
                    ? `${Number(metrica.metrica_total).toLocaleString("es-ES")} ${
                        metrica.metrica_unidad ?? ""
                      }`
                    : "—"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <section className="break-inside-avoid">
        <h2>Los últimos {analitica.dias} días, semana a semana</h2>
        <table className="mt-3 w-full text-sm">
          <thead className="text-texto-suave text-left text-xs">
            <tr className="border-borde border-b">
              <th className="py-2 pr-4 font-medium">Semana</th>
              <th className="py-2 pr-4 font-medium">Cumplidos</th>
              <th className="py-2 pr-4 font-medium">%</th>
              <th className="py-2 font-medium">XP</th>
            </tr>
          </thead>
          <tbody>
            {analitica.semanas.map((semana) => (
              <tr key={semana.inicio} className="border-borde border-b last:border-0">
                <td className="py-2 pr-4">{formatear(semana.inicio)}</td>
                <td className="py-2 pr-4 font-mono">
                  {semana.cumplidos}/{semana.programados}
                </td>
                <td className="py-2 pr-4 font-mono">{semana.porcentaje}%</td>
                <td className="py-2 font-mono">{semana.xp.toLocaleString("es-ES")}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <p className="text-texto-suave text-xs">
        Generado desde Kaizu. Estos números son tuyos: también los tienes en JSON y CSV desde tu
        perfil.
      </p>

      <p className="no-imprimir text-sm">
        <Link href="/boleta" className="text-marca underline">
          Volver a la boleta
        </Link>
      </p>
    </div>
  );
}

function Dato({ etiqueta, valor }: { etiqueta: string; valor: string }) {
  return (
    <div className="border-borde rounded-caja border p-4">
      <p className="text-texto-suave text-xs">{etiqueta}</p>
      <p className="mt-1 font-mono text-xl">{valor}</p>
    </div>
  );
}

function formatear(iso: string): string {
  return new Date(iso).toLocaleDateString("es-ES", { day: "numeric", month: "long" });
}
