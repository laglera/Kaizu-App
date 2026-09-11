import type { Metadata } from "next";
import Link from "next/link";

import { CompartirBoleta } from "@/components/CompartirBoleta";
import { Card, EmptyState } from "@/components/ui";
import { getBoleta, getBoletaCompartida } from "@/lib/dal";
import { fechaDia } from "@/lib/fechas";
import type { Boleta, PuntoDiario } from "@/lib/types";

export const metadata: Metadata = { title: "Boleta · Kaizu" };

export default async function BoletaPage() {
  const [boleta, compartida] = await Promise.all([getBoleta(), getBoletaCompartida()]);

  if (boleta.dias_con_datos === 0) {
    return (
      <div className="flex flex-col gap-6">
        <Cabecera boleta={boleta} />
        <EmptyState
          titulo="Todavía no hay nada que resumir"
          descripcion="La boleta se llena con los días ya cerrados. El de hoy aparecerá mañana."
        />
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-8">
      <Cabecera boleta={boleta} />

      <CompartirBoleta enlaceActual={compartida.compartida?.enlace ?? null} />

      <p className="text-sm">
        <Link href="/analitica" className="text-marca underline">
          Ver cómo evolucionas
        </Link>{" "}
        <span className="text-texto-suave">
          — tendencia por semanas, calendario y comparación con el periodo anterior.
        </span>
      </p>

      <section className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Cifra
          etiqueta="Cumplimiento"
          valor={`${boleta.cumplimiento}%`}
          nota={`${boleta.habitos_cumplidos} de ${boleta.habitos_programados} hábitos`}
        />
        <Cifra
          etiqueta="Días perfectos"
          valor={String(boleta.dias_perfectos)}
          nota={`de ${boleta.dias_con_datos} días con datos`}
        />
        <Cifra
          etiqueta="XP ganado"
          valor={boleta.xp_ganado.toLocaleString("es-ES")}
          nota={`Nivel ${boleta.nivel} · ${boleta.liga}`}
        />
        <Cifra
          etiqueta="Mejor racha"
          valor={`${boleta.racha_maxima} días`}
          nota={`ahora llevas ${boleta.racha_actual}`}
        />
      </section>

      <section>
        <h2>Tu vida, día a día</h2>
        <p className="text-texto-suave mt-1 text-sm">
          Cada barra es un día cerrado. Los huecos son días sin datos, no días fallados.
        </p>
        <Card className="mt-3">
          <GraficoHP serie={boleta.serie} maximo={boleta.hp_max} />
        </Card>
      </section>

      <section>
        <h2>Por hábito</h2>
        <div className="mt-3 overflow-x-auto">
          <table className="w-full min-w-[32rem] text-sm">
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
                    {metrica.metrica_total ? (
                      `${Number(metrica.metrica_total).toLocaleString("es-ES")} ${
                        metrica.metrica_unidad ?? ""
                      }`
                    ) : (
                      <span className="text-texto-suave">Sin métrica</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <Card>
        <h2>Llévate tus datos</h2>
        <p className="text-texto-suave mt-2 text-sm">
          Todo tu progreso es tuyo y se descarga entero, no solo estos 30 días.
        </p>
        <div className="mt-3 flex flex-wrap gap-3 text-sm">
          <a className="text-marca underline" href="/api/export/datos.json">
            JSON completo
          </a>
          <a className="text-marca underline" href="/api/export/registros.csv">
            Registros (CSV)
          </a>
          <a className="text-marca underline" href="/api/export/dias.csv">
            Días (CSV)
          </a>
          <a className="text-marca underline" href="/api/export/semanas.csv">
            Semanas (CSV)
          </a>
          <a className="text-marca underline" href="/boleta/imprimir">
            Versión imprimible (PDF)
          </a>
        </div>
      </Card>
    </div>
  );
}

function Cabecera({ boleta }: { boleta: Boleta }) {
  const formato = (iso: string) =>
    new Date(iso).toLocaleDateString("es-ES", { day: "numeric", month: "long" });
  return (
    <header>
      <h1>Tu boleta</h1>
      <p className="text-texto-suave mt-1 max-w-prose text-sm">
        Del {formato(boleta.desde)} al {formato(boleta.hasta)}. El día en curso entra mañana, cuando
        se cierre.
      </p>
    </header>
  );
}

function Cifra({ etiqueta, valor, nota }: { etiqueta: string; valor: string; nota: string }) {
  return (
    <Card>
      <p className="text-texto-suave text-xs">{etiqueta}</p>
      <p className="mt-1 font-mono text-2xl">{valor}</p>
      <p className="text-texto-suave mt-1 text-xs">{nota}</p>
    </Card>
  );
}

/**
 * La serie de HP como barras verticales.
 *
 * Sin librería de gráficos: son treinta valores en una escala conocida, y un `div` por
 * día con su altura en porcentaje hace exactamente lo mismo que cien kilobytes de
 * dependencia. La tabla equivalente va detrás en `sr-only`, porque un gráfico que solo
 * existe como colores no se puede leer con un lector de pantalla.
 */
function GraficoHP({ serie, maximo }: { serie: PuntoDiario[]; maximo: number }) {
  return (
    <>
      <div className="flex h-32 items-end gap-1" aria-hidden="true">
        {serie.map((punto) => {
          const altura = Math.max(2, (Number(punto.hp) / maximo) * 100);
          const color = punto.en_descanso
            ? "bg-borde"
            : Number(punto.hp) === 0
              ? "bg-peligro"
              : punto.cumplidos >= punto.programados && punto.programados > 0
                ? "bg-marca"
                : "bg-hp";
          return (
            <div
              key={punto.fecha}
              className={`flex-1 rounded-t ${color}`}
              style={{ height: `${altura}%` }}
              title={`${fechaDia(punto.fecha)}: ${vida(punto.hp)} de vida`}
            />
          );
        })}
      </div>
      <table className="sr-only">
        <caption>Puntos de vida al cierre de cada día</caption>
        <thead>
          <tr>
            <th>Fecha</th>
            <th>Vida</th>
            <th>Hábitos cumplidos</th>
          </tr>
        </thead>
        <tbody>
          {serie.map((punto) => (
            <tr key={punto.fecha}>
              <td>{fechaDia(punto.fecha)}</td>
              <td>{vida(punto.hp)}</td>
              <td>
                {punto.cumplidos} de {punto.programados}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}

/** «80» y no «80.00»: es lo que lee en voz alta un lector de pantalla. */
function vida(hp: string): string {
  return Number(hp).toLocaleString("es-ES");
}
