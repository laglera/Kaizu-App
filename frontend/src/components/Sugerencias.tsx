"use client";

import { useState, useTransition } from "react";

import { Button } from "@/components/ui";
import { aceptarSugerencia, descartarSugerencia } from "@/lib/actions/sugerencias";
import type { Sugerencia } from "@/lib/types";

/**
 * Los ajustes que el sistema propone, con su porqué delante.
 *
 * Se enseña **el antes y el después**, no solo el destino: "30 → 35 minutos" se entiende
 * de un vistazo y "sube a 35" obliga a recordar desde dónde. Y se enseña la cifra que
 * motiva la propuesta —"20 de 21 días"—, porque una recomendación sin su razón se lee
 * como una orden de la máquina.
 *
 * Los dos botones pesan lo mismo a propósito. Descartar no es la opción de segunda: el
 * sistema mira números y no sabe que esta semana hay una lesión de por medio.
 */
export function Sugerencias({ items, ventanaDias }: { items: Sugerencia[]; ventanaDias: number }) {
  if (items.length === 0) return null;

  return (
    <section>
      <h2>Ajustes que te proponemos</h2>
      <p className="text-texto-suave mt-1 max-w-prose text-sm">
        Salen de tus últimos {ventanaDias} días. Nada cambia hasta que lo aceptes.
      </p>
      <ul className="mt-3 flex flex-col gap-3">
        {items.map((sugerencia) => (
          <Tarjeta key={sugerencia.id} sugerencia={sugerencia} />
        ))}
      </ul>
    </section>
  );
}

function Tarjeta({ sugerencia }: { sugerencia: Sugerencia }) {
  const [error, setError] = useState<string | null>(null);
  const [pending, startTransition] = useTransition();

  function ejecutar(accion: (id: number) => Promise<{ error?: string }>) {
    setError(null);
    startTransition(async () => {
      const resultado = await accion(sugerencia.id);
      if (resultado?.error) setError(resultado.error);
    });
  }

  return (
    <li className="bg-superficie border-borde rounded-caja border p-5">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0">
          <h3>{sugerencia.titulo}</h3>
          <p className="text-texto-suave mt-1 text-sm">{sugerencia.texto}</p>
          <Cambio sugerencia={sugerencia} />
        </div>

        <div className="flex shrink-0 items-center gap-2">
          <Button disabled={pending} onClick={() => ejecutar(aceptarSugerencia)}>
            Aplicarlo
          </Button>
          <Button
            variante="secundario"
            disabled={pending}
            onClick={() => ejecutar(descartarSugerencia)}
          >
            Ahora no
          </Button>
        </div>
      </div>

      {error ? <p className="text-peligro mt-3 text-sm">{error}</p> : null}
    </li>
  );
}

/** El antes y el después, en cifras y con la unidad puesta. */
function Cambio({ sugerencia }: { sugerencia: Sugerencia }) {
  const unidad = sugerencia.metrica_unidad ?? "";

  const [antes, despues] =
    sugerencia.meta_nueva !== null
      ? [
          sugerencia.meta_actual ? `${cifra(sugerencia.meta_actual)} ${unidad}`.trim() : "sin meta",
          `${cifra(sugerencia.meta_nueva)} ${unidad}`.trim(),
        ]
      : [sugerencia.dificultad_actual, sugerencia.dificultad_nueva ?? ""];

  return (
    <p className="mt-3 flex items-center gap-2 font-mono text-sm">
      <span className="text-texto-suave">{antes}</span>
      <span aria-hidden>→</span>
      <span className="text-marca-fuerte">{despues}</span>
    </p>
  );
}

/** "35,00" es una cifra de base de datos; "35" es un objetivo. */
function cifra(valor: string): string {
  return String(Number(valor));
}
