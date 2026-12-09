"use client";

import { CheckIcon, XIcon } from "@phosphor-icons/react";
import { useOptimistic, useState, useTransition } from "react";

import { marcarTareaAgendada, quitarTareaAgendada } from "@/lib/actions/agenda";
import type { TareaAgendada } from "@/lib/types";

/**
 * Una tarea agendada en la lista del día (ADR-045).
 *
 * Se parece a propósito a las tareas de cada día —la misma casilla, el mismo tachado—,
 * porque en la lista van juntas y para quien la lee son lo mismo: cosas que hacer hoy.
 * Lo que cambia es que se tacha con un toque y sin evidencia, y que se puede quitar.
 *
 * El tachado es optimista: la tarea se tacha al tocarla y no cuando contesta el servidor.
 * Si el servidor dice que no, vuelve a como estaba y se enseña por qué.
 *
 * En un día que aún no ha llegado no hay casilla que tocar, solo una marca: tachar el
 * viernes lo del domingo es tachar una intención, y el backend no lo deja.
 */
export function Agendada({ tarea, futura }: { tarea: TareaAgendada; futura: boolean }) {
  const [hecha, setHecha] = useOptimistic(tarea.hecha);
  const [pendiente, startTransition] = useTransition();
  const [error, setError] = useState<string | null>(null);

  function alternar() {
    startTransition(async () => {
      setHecha(!hecha);
      const resultado = await marcarTareaAgendada(tarea.id, !hecha);
      setError(resultado.error ?? null);
    });
  }

  function quitar() {
    startTransition(async () => {
      const resultado = await quitarTareaAgendada(tarea.id);
      setError(resultado.error ?? null);
    });
  }

  return (
    <li className={`py-3.5 transition-opacity ${pendiente ? "opacity-70" : ""}`}>
      <div className="flex items-start gap-3">
        {futura ? (
          <span aria-hidden="true" className="flex h-7 w-7 shrink-0 items-center justify-center">
            <span className="bg-marca h-1.5 w-1.5 rounded-full" />
          </span>
        ) : (
          <button
            type="button"
            onClick={alternar}
            aria-pressed={hecha}
            aria-label={`${hecha ? "Destachar" : "Tachar"} «${tarea.texto}»`}
            className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-lg transition-colors ${
              hecha
                ? "bg-marca text-marca-contraste"
                : "border-borde-control bg-superficie hover:border-marca hover:bg-marca-suave border-[1.5px]"
            }`}
          >
            {hecha ? <CheckIcon weight="bold" aria-hidden="true" className="h-4 w-4" /> : null}
          </button>
        )}
        <div className="min-w-0 flex-1">
          <p
            className={`pt-0.5 leading-snug font-medium break-words ${
              hecha ? "text-texto-tenue decoration-texto-tenue/60 line-through" : ""
            }`}
          >
            {tarea.texto}
          </p>
          <p className="text-texto-tenue mt-0.5 text-[0.8125rem]">Agendada</p>
        </div>
        <button
          type="button"
          onClick={quitar}
          aria-label={`Quitar «${tarea.texto}»`}
          className="text-texto-tenue hover:text-texto hover:bg-superficie-hundida -mr-1 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg transition-colors"
        >
          <XIcon weight="bold" aria-hidden="true" className="h-3.5 w-3.5" />
        </button>
      </div>
      {error ? (
        <p role="alert" className="text-peligro mt-1 ml-10 text-sm">
          {error}
        </p>
      ) : null}
    </li>
  );
}
