"use client";

import { CheckIcon, XIcon } from "@phosphor-icons/react";
import { useOptimistic, useState, useTransition } from "react";

import { marcarTareaAgendada, quitarTareaAgendada } from "@/lib/actions/agenda";
import type { TareaAgendada } from "@/lib/types";

/**
 * Una tarea agendada en la lista del día (ADR-045).
 *
 * Se parece a propósito a las tareas de cada día —el mismo círculo, el mismo tachado—,
 * porque en la lista van juntas y para quien la lee son lo mismo: cosas que hacer hoy.
 * Lo que cambia es que se tacha con un toque y sin evidencia, y que se puede quitar.
 *
 * El tachado es optimista: la tarea se tacha al tocarla y no cuando contesta el servidor.
 * Si el servidor dice que no, vuelve a como estaba y se enseña por qué.
 *
 * En un día que aún no ha llegado no hay círculo que tocar, solo una marca: tachar el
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
    <li className={pendiente ? "opacity-70 transition-opacity" : "transition-opacity"}>
      <div className="flex items-start gap-3">
        {futura ? (
          <span
            aria-hidden="true"
            className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center"
          >
            <span className="h-1.5 w-1.5 rounded-full bg-white/70" />
          </span>
        ) : (
          <button
            type="button"
            onClick={alternar}
            aria-pressed={hecha}
            aria-label={`${hecha ? "Destachar" : "Tachar"} «${tarea.texto}»`}
            className={`mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full transition-colors ${
              hecha ? "text-marca-contraste bg-white" : "border-2 border-white/70 hover:bg-white/20"
            }`}
          >
            {hecha ? <CheckIcon weight="bold" aria-hidden="true" className="h-3.5 w-3.5" /> : null}
          </button>
        )}
        <div className="min-w-0 flex-1">
          <p
            className={`leading-snug font-semibold break-words ${
              hecha ? "text-texto-suave line-through decoration-white/60" : ""
            }`}
          >
            {tarea.texto}
          </p>
          <p className="text-texto-tenue text-xs">Agendada</p>
        </div>
        <button
          type="button"
          onClick={quitar}
          aria-label={`Quitar «${tarea.texto}»`}
          className="text-texto-tenue hover:text-texto -mr-1 flex h-6 w-6 shrink-0 items-center justify-center rounded-full transition-colors hover:bg-white/15"
        >
          <XIcon weight="bold" aria-hidden="true" className="h-3.5 w-3.5" />
        </button>
      </div>
      {error ? (
        <p role="alert" className="text-peligro mt-1 ml-9 text-sm">
          {error}
        </p>
      ) : null}
    </li>
  );
}
