import Link from "next/link";

import { Card } from "@/components/ui";
import { fechaDia } from "@/lib/fechas";
import type { Analitica, DiaCalendario, DiaSemana, Semana, TendenciaHabito } from "@/lib/types";

/**
 * La pantalla de tendencia.
 *
 * Cuatro figuras y ninguna librería de gráficos: son series de decenas de puntos en
 * escalas conocidas, y el SVG que las dibuja pesa menos que el `import` que las dibujaría
 * por mí. La misma decisión que en el gráfico de vida de la boleta.
 *
 * Reglas que sigue cada figura, y que son la diferencia entre un gráfico y un adorno:
 *
 * - **Un solo eje y una sola serie por figura.** Superponer XP y cumplimiento en dos
 *   escalas distintas produce cruces que no significan nada.
 * - **Color por función, no por decoración.** El cumplimiento es magnitud: un solo tono
 *   —el de marca— más claro o más oscuro. El rojo aparece solo donde hay una caída real.
 * - **Etiquetas selectivas.** Se rotula el principio y el final de la serie, no cada
 *   punto: un número sobre cada semana convierte la línea en una tabla mal maquetada.
 * - **Todo gráfico tiene su tabla.** En `sr-only`, con los mismos datos. Un gráfico que
 *   solo existe como formas no se puede leer con un lector de pantalla.
 */
export function Analitica({
  datos,
  dias,
  premium,
}: {
  datos: Analitica;
  dias: number;
  premium: boolean;
}) {
  return (
    <div className="flex flex-col gap-8">
      <Ventanas actual={dias} premium={premium} />

      <section className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Cifra
          etiqueta="Cumplimiento"
          valor={`${datos.cumplimiento}%`}
          delta={datos.delta_cumplimiento}
          nota={
            datos.cumplimiento_anterior === null
              ? "sin periodo anterior con el que comparar"
              : `antes: ${datos.cumplimiento_anterior}%`
          }
        />
        <Cifra
          etiqueta="Días perfectos"
          valor={String(datos.dias_perfectos)}
          nota={`de ${datos.dias_con_datos} días con datos`}
        />
        <Cifra
          etiqueta="XP del periodo"
          valor={datos.xp_ganado.toLocaleString("es-ES")}
          delta={
            datos.xp_anterior && datos.xp_anterior > 0
              ? Math.round((100 * (datos.xp_ganado - datos.xp_anterior)) / datos.xp_anterior)
              : null
          }
          nota={
            datos.xp_anterior === null
              ? "primer periodo"
              : `antes: ${datos.xp_anterior.toLocaleString("es-ES")}`
          }
        />
        <Cifra
          etiqueta="Pruebas subidas"
          valor={String(datos.evidencias)}
          nota="fotos, vídeos, textos y actividades"
        />
      </section>

      <section>
        <h2>Cómo evoluciona, semana a semana</h2>
        <p className="text-texto-suave mt-1 max-w-prose text-sm">
          Porcentaje de hábitos cumplidos en cada semana natural. La última puede ir a medias:
          todavía no ha terminado.
        </p>
        <Card className="mt-3">
          <LineaSemanal semanas={datos.semanas} />
        </Card>
      </section>

      <section>
        <h2>Tu calendario</h2>
        <p className="text-texto-suave mt-1 max-w-prose text-sm">
          Un cuadro por día. Cuanto más lleno, más cumpliste. Los huecos son días sin datos, no días
          fallados.
        </p>
        <Card className="mt-3">
          <Calendario dias={datos.calendario} />
        </Card>
      </section>

      <section>
        <h2>Qué día se te da mejor</h2>
        <p className="text-texto-suave mt-1 max-w-prose text-sm">
          {datos.peor_dia && datos.mejor_dia && datos.peor_dia.dia !== datos.mejor_dia.dia
            ? `Los ${enPlural(datos.mejor_dia.nombre)} cumples el ${datos.mejor_dia.porcentaje}% y los ${enPlural(datos.peor_dia.nombre)}, el ${datos.peor_dia.porcentaje}%. Si un hábito no te cabe ese día, quítalo de esa casilla en vez de fallarlo.`
            : "Con más días cerrados podremos decirte qué día se te resiste."}
        </p>
        <Card className="mt-3">
          <PorDiaSemana dias={datos.por_dia_semana} />
        </Card>
      </section>

      <section>
        <h2>Hábito a hábito</h2>
        <p className="text-texto-suave mt-1 max-w-prose text-sm">
          Comparado con el periodo anterior de la misma duración.
        </p>
        <TablaHabitos habitos={datos.por_habito} />
      </section>
    </div>
  );
}

/**
 * Las tres ventanas, como enlaces: la elección va en la URL y se puede compartir.
 *
 * Las dos largas son premium (ADR-029). Sin premium se enseñan igual y llevan a la
 * pantalla de premium en lugar de desaparecer: una función que no se ve no se puede
 * echar de menos, y una que se ve y no se explica parece rota.
 */
function Ventanas({ actual, premium }: { actual: number; premium: boolean }) {
  const opciones = [
    { dias: 30, texto: "30 días", libre: true },
    { dias: 90, texto: "90 días", libre: false },
    { dias: 365, texto: "Un año", libre: false },
  ];
  return (
    <nav aria-label="Periodo" className="flex flex-wrap gap-2">
      {opciones.map((opcion) => {
        const activa = opcion.dias === actual;
        const bloqueada = !opcion.libre && !premium;
        return (
          <Link
            key={opcion.dias}
            href={bloqueada ? "/premium" : `/analitica?dias=${opcion.dias}`}
            aria-current={activa ? "true" : undefined}
            title={bloqueada ? "Ver más atrás es parte de premium" : undefined}
            className={`rounded-pastilla border px-3 py-1.5 text-sm transition-colors ${
              activa
                ? "border-marca bg-marca-suave text-marca-fuerte font-medium"
                : "border-borde text-texto-suave hover:text-texto"
            }`}
          >
            {opcion.texto}
            {bloqueada ? <span className="ml-1.5 text-xs">· premium</span> : null}
          </Link>
        );
      })}
    </nav>
  );
}

/**
 * Una cifra grande con su variación.
 *
 * El signo va delante del número y la flecha lo acompaña: el color solo no puede ser lo
 * que distingue una subida de una bajada, ni para quien no distingue rojo y verde ni para
 * quien imprime la página.
 */
function Cifra({
  etiqueta,
  valor,
  nota,
  delta,
}: {
  etiqueta: string;
  valor: string;
  nota: string;
  delta?: number | null;
}) {
  return (
    <Card>
      <p className="text-texto-suave text-xs">{etiqueta}</p>
      <p className="mt-1 font-mono text-2xl">{valor}</p>
      {delta !== null && delta !== undefined && delta !== 0 ? (
        <p
          className={`mt-1 text-xs font-medium ${delta > 0 ? "text-marca-fuerte" : "text-peligro"}`}
        >
          {delta > 0 ? "↑" : "↓"} {delta > 0 ? "+" : ""}
          {delta} puntos
        </p>
      ) : null}
      <p className="text-texto-suave mt-1 text-xs">{nota}</p>
    </Card>
  );
}

// --- Figuras ---

const ANCHO = 640;
const ALTO = 180;
const MARGEN = { arriba: 12, derecha: 8, abajo: 24, izquierda: 28 };

/**
 * La tendencia semanal como línea con área.
 *
 * El SVG lleva ancho y no alto: con una altura fija, `preserveAspectRatio` centra el
 * dibujo y lo deja flotando en medio de la tarjeta con aire a los lados. El `viewBox` ya
 * fija la proporción.
 *
 * El eje va de 0 a 100 siempre, no al máximo de la serie: una escala que se ajusta a los
 * datos hace que un mes entre el 70% y el 75% parezca una montaña rusa. La rejilla son
 * dos líneas —la mitad y el todo— en color de borde, que es lo que hace que se lea la
 * línea y no la rejilla.
 */
function LineaSemanal({ semanas }: { semanas: Semana[] }) {
  if (semanas.length < 2) {
    return (
      <p className="text-texto-suave text-sm">
        Con dos semanas cerradas empezaremos a dibujar la tendencia.
      </p>
    );
  }

  const util = {
    ancho: ANCHO - MARGEN.izquierda - MARGEN.derecha,
    alto: ALTO - MARGEN.arriba - MARGEN.abajo,
  };
  const x = (i: number) => MARGEN.izquierda + (i * util.ancho) / (semanas.length - 1);
  const y = (valor: number) => MARGEN.arriba + util.alto - (valor / 100) * util.alto;

  const puntos = semanas.map((semana, i) => ({ semana, cx: x(i), cy: y(semana.porcentaje) }));
  const linea = puntos.map((p, i) => `${i === 0 ? "M" : "L"} ${p.cx} ${p.cy}`).join(" ");
  const area = `${linea} L ${puntos.at(-1)!.cx} ${MARGEN.arriba + util.alto} L ${puntos[0].cx} ${
    MARGEN.arriba + util.alto
  } Z`;

  return (
    <>
      <svg
        viewBox={`0 0 ${ANCHO} ${ALTO}`}
        className="w-full"
        role="img"
        aria-label="Cumplimiento por semana"
      >
        {[0, 50, 100].map((valor) => (
          <g key={valor}>
            <line
              x1={MARGEN.izquierda}
              x2={ANCHO - MARGEN.derecha}
              y1={y(valor)}
              y2={y(valor)}
              stroke="var(--borde)"
              strokeWidth="1"
            />
            <text
              x={MARGEN.izquierda - 6}
              y={y(valor) + 4}
              textAnchor="end"
              className="fill-[var(--texto-tenue)] text-[10px]"
            >
              {valor}
            </text>
          </g>
        ))}

        <path d={area} fill="var(--marca)" opacity="0.12" />
        <path
          d={linea}
          fill="none"
          stroke="var(--marca)"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
        />

        {puntos.map(({ semana, cx, cy }, i) => (
          <circle
            key={semana.inicio}
            cx={cx}
            cy={cy}
            r={i === puntos.length - 1 ? 5 : 4}
            fill="var(--marca)"
            stroke="var(--superficie)"
            strokeWidth="2"
          >
            <title>{`Semana del ${formatearFecha(semana.inicio)}: ${semana.porcentaje}% (${semana.cumplidos} de ${semana.programados})`}</title>
          </circle>
        ))}

        {/* Solo los extremos llevan número: uno por punto sería una tabla disfrazada.
            La etiqueta salta debajo del punto cuando arriba no cabe —una semana al 100%
            toca el techo del dibujo— en vez de recortarse contra el borde. */}
        <text
          x={puntos[0].cx}
          y={etiquetaY(puntos[0].cy)}
          textAnchor="start"
          className="fill-[var(--texto-suave)] text-[10px]"
        >
          {puntos[0].semana.porcentaje}%
        </text>
        <text
          x={puntos.at(-1)!.cx}
          y={etiquetaY(puntos.at(-1)!.cy)}
          textAnchor="end"
          className="fill-[var(--texto)] text-[11px] font-medium"
        >
          {puntos.at(-1)!.semana.porcentaje}%
        </text>
      </svg>

      <table className="sr-only">
        <caption>Cumplimiento por semana</caption>
        <thead>
          <tr>
            <th>Semana</th>
            <th>Cumplimiento</th>
            <th>Hábitos cumplidos</th>
          </tr>
        </thead>
        <tbody>
          {semanas.map((semana) => (
            <tr key={semana.inicio}>
              <td>{formatearFecha(semana.inicio)}</td>
              <td>{semana.porcentaje}%</td>
              <td>
                {semana.cumplidos} de {semana.programados}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}

/** Encima del punto, o debajo si el punto está pegado al techo del dibujo. */
function etiquetaY(cy: number): number {
  return cy - MARGEN.arriba < 14 ? cy + 18 : cy - 11;
}

/**
 * El calendario como cuadrícula de días, en columnas de semana.
 *
 * Cinco pasos de un solo tono y no cinco colores: esto mide magnitud —cuánto cumpliste—,
 * y una escala arcoíris obligaría a consultar la leyenda en cada cuadro. El día sin datos
 * es un hueco con borde, distinto del día a cero, que va relleno del tono más flojo.
 */
function Calendario({ dias }: { dias: DiaCalendario[] }) {
  if (dias.length === 0) {
    return <p className="text-texto-suave text-sm">Aún no hay días cerrados que enseñar.</p>;
  }

  // Columnas de lunes a domingo. La primera semana casi nunca empieza en lunes, así que
  // se rellena con huecos: sin ellos, el primer día se pega arriba y todas las filas
  // dejan de corresponder al día de la semana que dicen.
  const porSemana: (DiaCalendario | null)[][] = [];
  let columna: (DiaCalendario | null)[] = [];
  for (const dia of dias) {
    const indice = diaDeLaSemana(dia.fecha);
    if (columna.length === 0 && porSemana.length === 0 && indice > 0) {
      columna = Array.from({ length: indice }, () => null);
    }
    if (columna.length > 0 && indice === 0) {
      porSemana.push(columna);
      columna = [];
    }
    columna.push(dia);
  }
  if (columna.length > 0) porSemana.push(columna);

  return (
    <>
      <div className="flex gap-1 overflow-x-auto pb-1" aria-hidden="true">
        {porSemana.map((semana, indiceSemana) => (
          <div key={semana.find(Boolean)?.fecha ?? indiceSemana} className="flex flex-col gap-1">
            {semana.map((dia, indiceDia) =>
              dia === null ? (
                <div key={`hueco-${indiceDia}`} className="h-3.5 w-3.5" />
              ) : (
                <div
                  key={dia.fecha}
                  title={`${formatearFecha(dia.fecha)}: ${
                    dia.en_descanso
                      ? "en descanso"
                      : dia.programados === 0
                        ? "sin hábitos programados"
                        : `${dia.cumplidos} de ${dia.programados} (${dia.porcentaje}%)`
                  }`}
                  className={`h-3.5 w-3.5 rounded-[3px] ${claseDeCelda(dia)}`}
                />
              ),
            )}
          </div>
        ))}
      </div>

      <div className="text-texto-suave mt-3 flex items-center gap-2 text-xs">
        <span>Menos</span>
        {["bg-superficie-hundida", "bg-marca/40", "bg-marca/60", "bg-marca/80", "bg-marca"].map(
          (clase) => (
            <span key={clase} className={`h-3 w-3 rounded-[3px] ${clase}`} aria-hidden="true" />
          ),
        )}
        <span>Más</span>
      </div>

      <table className="sr-only">
        <caption>Cumplimiento por día</caption>
        <thead>
          <tr>
            <th>Fecha</th>
            <th>Cumplimiento</th>
          </tr>
        </thead>
        <tbody>
          {dias.map((dia) => (
            <tr key={dia.fecha}>
              <td>{formatearFecha(dia.fecha)}</td>
              <td>
                {dia.en_descanso
                  ? "En descanso"
                  : dia.programados === 0
                    ? "Sin hábitos programados"
                    : `${dia.porcentaje}%`}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}

/** 0 = lunes … 6 = domingo. La fecha llega como "YYYY-MM-DD" y se lee en UTC. */
function diaDeLaSemana(iso: string): number {
  const posicion = new Date(iso).getUTCDay();
  return posicion === 0 ? 6 : posicion - 1;
}

/**
 * Cinco pasos del mismo tono, y ninguno por debajo del 40% de opacidad: un cuarto de
 * color sobre la superficie oscura no se distingue del día vacío, y entonces la fila de
 * los domingos flojos parecía una fila sin datos. Medido en los dos temas.
 */
function claseDeCelda(dia: DiaCalendario): string {
  if (dia.en_descanso || dia.programados === 0) return "border-borde border";
  if (dia.porcentaje >= 100) return "bg-marca";
  if (dia.porcentaje >= 67) return "bg-marca/80";
  if (dia.porcentaje >= 34) return "bg-marca/60";
  if (dia.porcentaje > 0) return "bg-marca/40";
  return "bg-superficie-hundida";
}

/** Barras horizontales por día de la semana: siete categorías, una medida. */
function PorDiaSemana({ dias }: { dias: DiaSemana[] }) {
  const conDatos = dias.filter((dia) => dia.programados > 0);
  if (conDatos.length === 0) {
    return <p className="text-texto-suave text-sm">Todavía no hay días cerrados.</p>;
  }

  return (
    <>
      <ul className="flex flex-col gap-2" aria-hidden="true">
        {dias.map((dia) => (
          <li key={dia.dia} className="flex items-center gap-3 text-sm">
            <span className="text-texto-suave w-20 shrink-0 text-xs">{dia.nombre}</span>
            <span className="bg-superficie-hundida rounded-pastilla h-2.5 flex-1 overflow-hidden">
              <span
                className="bg-marca block h-full rounded-r-[4px]"
                style={{ width: `${dia.programados > 0 ? dia.porcentaje : 0}%` }}
              />
            </span>
            <span className="w-10 shrink-0 text-right font-mono text-xs">
              {dia.programados > 0 ? `${dia.porcentaje}%` : "—"}
            </span>
          </li>
        ))}
      </ul>

      <table className="sr-only">
        <caption>Cumplimiento por día de la semana</caption>
        <thead>
          <tr>
            <th>Día</th>
            <th>Cumplimiento</th>
          </tr>
        </thead>
        <tbody>
          {dias.map((dia) => (
            <tr key={dia.dia}>
              <td>{dia.nombre}</td>
              <td>{dia.programados > 0 ? `${dia.porcentaje}%` : "Sin datos"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}

function TablaHabitos({ habitos }: { habitos: TendenciaHabito[] }) {
  if (habitos.length === 0) {
    return <p className="text-texto-suave mt-3 text-sm">Aún no hay hábitos con histórico.</p>;
  }

  return (
    <div className="mt-3 overflow-x-auto">
      <table className="w-full min-w-[34rem] text-sm">
        <thead className="text-texto-suave text-left text-xs">
          <tr className="border-borde border-b">
            <th className="py-2 pr-4 font-medium">Hábito</th>
            <th className="py-2 pr-4 font-medium">Cumplidos</th>
            <th className="py-2 pr-4 font-medium">%</th>
            <th className="py-2 pr-4 font-medium">Antes</th>
            <th className="py-2 font-medium">Acumulado</th>
          </tr>
        </thead>
        <tbody>
          {habitos.map((habito) => (
            <tr key={habito.habit_id} className="border-borde border-b last:border-0">
              <td className="py-2 pr-4">{habito.nombre}</td>
              <td className="py-2 pr-4 font-mono">
                {habito.cumplidos}/{habito.programados}
              </td>
              <td className="py-2 pr-4 font-mono">{habito.porcentaje}%</td>
              <td className="py-2 pr-4">
                {habito.delta === null ? (
                  <span className="text-texto-suave text-xs">nuevo</span>
                ) : (
                  <span
                    className={`font-mono text-xs ${
                      habito.delta > 0
                        ? "text-marca-fuerte"
                        : habito.delta < 0
                          ? "text-peligro"
                          : "text-texto-suave"
                    }`}
                  >
                    {habito.delta > 0 ? "↑ +" : habito.delta < 0 ? "↓ " : "= "}
                    {habito.delta !== 0 ? habito.delta : ""}
                  </span>
                )}
              </td>
              <td className="py-2">
                {habito.metrica_total ? (
                  `${Number(habito.metrica_total).toLocaleString("es-ES")} ${
                    habito.metrica_unidad ?? ""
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
  );
}

function formatearFecha(iso: string): string {
  return fechaDia(iso, { day: "numeric", month: "short" });
}

/** "sábado" -> "sábados"; "lunes" se queda como está. */
function enPlural(dia: string): string {
  const nombre = dia.toLowerCase();
  return nombre.endsWith("s") ? nombre : `${nombre}s`;
}
