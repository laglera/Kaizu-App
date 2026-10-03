import { fechaDia } from "@/lib/fechas";
import { type Historial, type Nivel, diasCompletos, nivel, semanasHasta } from "@/lib/historial";

/**
 * Cómo se pinta cada nivel, compartido con el calendario para que un mismo día tenga el
 * mismo blanco en los dos sitios.
 *
 * Es una rampa de opacidad del blanco y no de un color: sobre cuatro escenas de colores
 * distintos, la única escala que se lee igual en todas es la de más o menos luz. El día
 * que tocaba algo y no se hizo nada va igual que el que no tocaba nada: el resumen cuenta
 * lo que se hizo, no lo que faltó.
 */
export const CLASE_NIVEL: Record<Nivel | "nada", string> = {
  nada: "bg-white/10",
  0: "bg-white/10",
  1: "bg-white/30",
  2: "bg-white/50",
  3: "bg-white/72",
  4: "bg-white",
};

const DIAS_ETIQUETADOS = ["L", "", "X", "", "V", "", ""];

/**
 * El resumen del último año, como el de las contribuciones de GitHub (ADR-044).
 *
 * Cada columna es una semana de lunes a domingo; la última, la de hoy. Lo que hay detrás
 * de cada cuadro va en el `title` para quien pasa el ratón; para el lector de pantalla, la
 * rejilla entera es una imagen con un resumen, porque leer 371 cuadros uno a uno no le
 * sirve a nadie.
 *
 * Los cuadros crecen con el panel: en escritorio la rejilla lo llena de lado a lado. En
 * pantallas estrechas tiene un ancho mínimo, no cabe, y se desplaza dentro del panel. Arranca pegado a la
 * derecha (`direction: rtl` en el contenedor): lo reciente es lo que se viene a mirar, y
 * sin eso la primera vista en el móvil sería el otoño pasado.
 */
export function ResumenAnual({ historial, hoy }: { historial: Historial; hoy: string }) {
  const semanas = semanasHasta(hoy);
  const dias = Object.values(historial);
  const completos = diasCompletos(historial);
  const conTareas = dias.filter((d) => d.programados > 0).length;
  const programadas = dias.reduce((total, d) => total + d.programados, 0);
  const hechas = dias.reduce((total, d) => total + d.cumplidos, 0);
  const textoCompletos = completos === 1 ? "1 día completo" : `${completos} días completos`;

  return (
    <section aria-labelledby="titulo-resumen" className="cristal px-5 py-5 sm:px-6">
      <div className="flex flex-wrap items-end justify-between gap-x-8 gap-y-3">
        <div>
          <h2 id="titulo-resumen">Tu año</h2>
          <p className="text-texto-suave mt-0.5 text-sm">Los últimos doce meses</p>
        </div>

        {/* Recuentos de lo hecho y nada más (ADR-046): ni rachas que se rompen, ni vida
            que se pierde, ni niveles. Lo que se ve es lo que pasó. */}
        <dl className="flex gap-6 text-sm">
          <Cifra etiqueta="Días completos" valor={`${completos}`} />
          <Cifra etiqueta="Tareas hechas" valor={`${hechas}`} />
          <Cifra
            etiqueta="Cumplimiento"
            valor={programadas > 0 ? `${Math.round((100 * hechas) / programadas)} %` : "—"}
          />
        </dl>
      </div>

      <div className="mt-5 overflow-x-auto pb-1 [direction:rtl]">
        <div
          role="img"
          aria-label={`Resumen del último año: ${textoCompletos} de ${conTareas} con tareas.`}
          className="flex w-full min-w-[44rem] gap-[3px] [direction:ltr]"
        >
          {/* Las etiquetas van en una columna del mismo ancho que las semanas: así cada
              letra mide lo que una fila de cuadros, sea cual sea el ancho del panel. */}
          <div
            aria-hidden="true"
            className="text-texto-tenue flex min-w-0 flex-1 flex-col gap-[3px]"
          >
            <span className="h-[13px]" />
            {DIAS_ETIQUETADOS.map((dia, i) => (
              <span key={i} className="flex aspect-square items-center text-[9px] leading-none">
                {dia}
              </span>
            ))}
          </div>

          {semanas.map((semana) => {
            const comienzaMes = semana.find((fecha) => fecha.endsWith("-01"));
            return (
              <div
                key={semana[0]}
                aria-hidden="true"
                className="flex min-w-0 flex-1 flex-col gap-[3px]"
              >
                <span className="text-texto-tenue h-[13px] text-[9px] leading-none whitespace-nowrap">
                  {comienzaMes ? fechaDia(comienzaMes, { month: "short" }).replace(".", "") : ""}
                </span>
                {semana.map((fecha) =>
                  fecha > hoy ? (
                    <span key={fecha} className="aspect-square" />
                  ) : (
                    <Cuadro key={fecha} fecha={fecha} hoy={hoy} historial={historial} />
                  ),
                )}
              </div>
            );
          })}
        </div>
      </div>

      <div
        aria-hidden="true"
        className="text-texto-tenue mt-3 flex items-center justify-end gap-1.5 text-[11px]"
      >
        Menos
        {([0, 1, 2, 3, 4] as const).map((n) => (
          <span key={n} className={`h-[11px] w-[11px] rounded-[3px] ${CLASE_NIVEL[n]}`} />
        ))}
        Más
      </div>
    </section>
  );
}

function Cuadro({ fecha, hoy, historial }: { fecha: string; hoy: string; historial: Historial }) {
  const dia = historial[fecha];
  const n = nivel(dia);
  const texto =
    n === null
      ? "sin tareas"
      : `${dia!.cumplidos} de ${dia!.programados} ${dia!.programados === 1 ? "tarea" : "tareas"}`;
  return (
    <span
      title={`${fechaDia(fecha)}: ${texto}`}
      className={`aspect-square rounded-[3px] ${CLASE_NIVEL[n ?? "nada"]} ${
        fecha === hoy ? "outline-1 outline-offset-1 outline-white" : ""
      }`}
    />
  );
}

function Cifra({ etiqueta, valor }: { etiqueta: string; valor: string }) {
  return (
    <div>
      <dt className="text-texto-tenue text-xs">{etiqueta}</dt>
      <dd className="font-mono text-base font-semibold">{valor}</dd>
    </div>
  );
}
