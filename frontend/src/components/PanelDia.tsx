"use client";

import { type ReactNode, useRef, useState } from "react";

import { Agendada } from "@/components/Agendada";
import { type AgendaPorDia, Calendario } from "@/components/Calendario";
import { NuevaTarea } from "@/components/NuevaTarea";
import { Tarea } from "@/components/Tarea";
import { cuandoEmpieza, fechaDia } from "@/lib/fechas";
import type { Historial } from "@/lib/historial";
import type { HabitoDelDia, ResumenHoy, TareaAgendada } from "@/lib/types";

/**
 * El día elegido y el calendario, que comparten estado (ADR-045).
 *
 * Tocar un día del calendario lo abre en el panel de al lado: su fecha, lo que hay
 * agendado y el formulario para agendar más. Hoy enseña además las tareas de cada día,
 * que son las que cuentan para el juego. El día elegido y el mes del calendario viven
 * aquí porque los dos lados los leen; la agenda del año llega entera en la carga, así que
 * cambiar de día no pide nada al servidor.
 *
 * En el móvil el panel va encima del calendario, y tocar un día lo deja fuera de la vista:
 * por eso al elegir se sube hasta él. En escritorio están lado a lado y no hace falta.
 */
export function PanelDia({
  resumen,
  hoy,
  historial,
  deHoy,
  agenda,
  porEmpezar,
  sinTareas,
  puedeSubirEvidencia,
}: {
  /** El resumen del año, que va encima del calendario en la columna de la derecha. */
  resumen: ReactNode;
  hoy: ResumenHoy;
  historial: Historial;
  deHoy: HabitoDelDia[];
  agenda: TareaAgendada[];
  /** Las tareas de cada día que aún no cuentan y desde cuándo lo harán. */
  porEmpezar: { nombres: string[]; desde: string } | null;
  /** No hay ninguna tarea de cada día activa: el formulario se abre solo. */
  sinTareas: boolean;
  puedeSubirEvidencia: boolean;
}) {
  const [elegido, setElegido] = useState(hoy.fecha);
  const [desfase, setDesfase] = useState(0);
  const panel = useRef<HTMLElement>(null);

  const esHoy = elegido === hoy.fecha;
  const pasado = elegido < hoy.fecha;
  const delDia = agenda.filter((t) => t.fecha === elegido);
  const porDia: AgendaPorDia = {};
  for (const t of agenda) porDia[t.fecha] = (porDia[t.fecha] ?? 0) + 1;

  function elegir(fecha: string) {
    setElegido(fecha);
    if (window.matchMedia?.("(max-width: 1023px)").matches) {
      panel.current?.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  }

  function volverAHoy() {
    setElegido(hoy.fecha);
    setDesfase(0);
  }

  const pendientes = deHoy.filter((h) => h.log === null);
  const hechas = deHoy.filter((h) => h.log !== null);
  const total = (esHoy ? hoy.programados : 0) + delDia.length;
  const cumplidas = (esHoy ? hoy.cumplidos : 0) + delDia.filter((t) => t.hecha).length;
  const nada = (esHoy ? deHoy.length : 0) + delDia.length === 0;
  // Un día pasado sin nada ya lo dice su resumen, que cuenta también las agendadas
  // (ADR-048): repetirlo debajo con otras palabras sobraba.
  const pasadoVacio = pasado && !historial[elegido]?.programados;

  return (
    <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-6 lg:grid-cols-[minmax(20rem,24rem)_minmax(0,1fr)]">
      <section
        ref={panel}
        aria-labelledby="titulo-dia"
        className="tarjeta flex scroll-mt-4 flex-col gap-6 p-6 sm:p-7"
      >
        <div>
          <div className="flex items-start justify-between gap-3">
            <p className="text-marca text-xs font-semibold tracking-[0.12em] uppercase">
              {esHoy ? "Hoy" : pasado ? "Ya pasó" : "Más adelante"}
            </p>
            {!esHoy ? (
              <button
                type="button"
                onClick={volverAHoy}
                className="text-marca hover:text-marca-fuerte -mt-1 text-sm font-medium underline-offset-4 hover:underline"
              >
                Volver a hoy
              </button>
            ) : null}
          </div>
          <p className="mt-1.5 text-5xl leading-none font-bold tracking-[-0.045em] first-letter:uppercase sm:text-6xl">
            {fechaDia(elegido, { weekday: "long" })} {Number(elegido.slice(8, 10))}
          </p>
          <p className="text-texto-suave mt-2 first-letter:uppercase">
            {fechaDia(elegido, { month: "long", year: "numeric" })}
          </p>
        </div>

        <div className="flex flex-col gap-2.5">
          <div className="flex items-baseline justify-between gap-3">
            <h2 id="titulo-dia" className="text-base">
              {esHoy ? "Tareas de hoy" : "Tareas del día"}
            </h2>
            {total > 0 && !(elegido > hoy.fecha) ? (
              <span className="text-texto-suave font-mono text-sm">
                {cumplidas} de {total} {total === 1 ? "hecha" : "hechas"}
              </span>
            ) : null}
          </div>
          {total > 0 && !(elegido > hoy.fecha) ? (
            <Progreso hechas={cumplidas} total={total} />
          ) : null}
        </div>

        {!pasado ? (
          <NuevaTarea
            // Arriba, pegado al título: debajo de la lista obligaba a bajar hasta el
            // final cada vez que se quería añadir una.
            //
            // Un formulario por día: cambiar de día lo vacía y lo pliega, en vez de
            // arrastrar a otro día lo que se estaba escribiendo para este.
            key={elegido}
            fecha={elegido}
            esHoy={esHoy}
            abiertaDeInicio={esHoy && sinTareas}
            puedeSubirEvidencia={puedeSubirEvidencia}
          />
        ) : null}

        {pasado ? (
          <p className="text-texto-suave text-sm">{resumenPasado(historial[elegido])}</p>
        ) : null}

        {!nada ? (
          <ul className="divide-borde border-borde -mt-2 flex flex-col divide-y border-b">
            {esHoy
              ? pendientes.map((habito) => (
                  <Tarea
                    key={habito.habit_id}
                    habito={habito}
                    puedeSubirEvidencia={puedeSubirEvidencia}
                  />
                ))
              : null}
            {delDia.map((tarea) => (
              <Agendada key={tarea.id} tarea={tarea} futura={elegido > hoy.fecha} />
            ))}
            {esHoy
              ? hechas.map((habito) => (
                  <Tarea
                    key={habito.habit_id}
                    habito={habito}
                    puedeSubirEvidencia={puedeSubirEvidencia}
                  />
                ))
              : null}
          </ul>
        ) : pasadoVacio ? null : (
          <p className="text-texto-suave text-sm">
            {esHoy
              ? sinTareas
                ? "Aún no tienes tareas. Añade la primera: solo para hoy, o para cada día."
                : porEmpezar
                  ? "Hoy no toca nada todavía."
                  : "Hoy no toca ninguna tarea. Descansa."
              : pasado
                ? "No había nada agendado."
                : "Nada agendado todavía."}
          </p>
        )}

        {esHoy && porEmpezar ? (
          <p className="text-texto-tenue text-sm">
            {porEmpezar.nombres.join(", ")}{" "}
            {porEmpezar.nombres.length === 1 ? "empieza" : "empiezan"} a contar{" "}
            {cuandoEmpieza(hoy.fecha, porEmpezar.desde)}.
          </p>
        ) : null}
      </section>

      <div className="flex min-w-0 flex-col gap-6">
        {resumen}
        <Calendario
          historial={historial}
          agenda={porDia}
          hoy={hoy.fecha}
          elegido={elegido}
          desfase={desfase}
          onElegir={elegir}
          onDesfase={setDesfase}
        />
      </div>
    </div>
  );
}

/**
 * Cuánto va del día, en índigo. Con pocas tareas, un tramo por tarea: se ve de un vistazo
 * cuántas faltan. Con muchas los tramos serían rayas, y va una barra sola.
 */
function Progreso({ hechas, total }: { hechas: number; total: number }) {
  if (total > 10) {
    return (
      <div aria-hidden="true" className="bg-nivel-0 h-1.5 overflow-hidden rounded-full">
        <div
          className="bg-marca h-full rounded-full transition-[width] duration-300"
          style={{ width: `${Math.min(100, (100 * hechas) / total)}%` }}
        />
      </div>
    );
  }
  return (
    <div aria-hidden="true" className="flex gap-1">
      {Array.from({ length: total }, (_, i) => (
        <span
          key={i}
          className={`h-1.5 flex-1 rounded-full transition-colors duration-300 ${
            i < hechas ? "bg-marca" : "bg-nivel-0"
          }`}
        />
      ))}
    </div>
  );
}

/** Cómo fue un día ya pasado, con las de cada día y las agendadas juntas, como hoy. */
function resumenPasado(dia: Historial[string] | undefined): string {
  if (!dia || dia.programados === 0) return "Ese día no tenías ninguna tarea.";
  if (dia.cumplidos >= dia.programados) return "Ese día hiciste todas tus tareas.";
  return `Ese día hiciste ${dia.cumplidos} de ${dia.programados} tareas.`;
}
