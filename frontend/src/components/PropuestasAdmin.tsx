"use client";

import { useState, useTransition } from "react";

import { Alert, Badge, Button, Card, Input } from "@/components/ui";
import { aprobarPropuesta, rechazarPropuesta } from "@/lib/actions/propuestas";
import { CATEGORIAS, DIFICULTADES, EVIDENCIAS } from "@/lib/types";
import type { Propuesta } from "@/lib/types";

/**
 * La cola de propuestas, para quien modera.
 *
 * Separada de la cola de evidencia y con su propio criterio: aquella protege a la
 * plataforma de contenido que no debería existir, y esta decide si un hábito entra en un
 * menú. Mezclarlas ahogaría la primera —la que tiene consecuencias legales— bajo el
 * volumen de la segunda.
 *
 * El rechazo pide motivo y el botón no se activa sin él: un "no" sin explicación es la
 * forma más rápida de que esa persona no vuelva a proponer nada.
 */
export function PropuestasAdmin({ propuestas }: { propuestas: Propuesta[] }) {
  if (propuestas.length === 0) {
    return (
      <p className="text-texto-suave mt-3 text-sm">
        No hay propuestas esperando. Aparecerán aquí ordenadas por votos.
      </p>
    );
  }

  return (
    <ul className="mt-3 flex flex-col gap-4">
      {propuestas.map((propuesta) => (
        <li key={propuesta.id}>
          <Fila propuesta={propuesta} />
        </li>
      ))}
    </ul>
  );
}

function Fila({ propuesta }: { propuesta: Propuesta }) {
  const [motivo, setMotivo] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [pending, startTransition] = useTransition();

  function ejecutar(accion: () => Promise<{ error?: string }>) {
    setError(null);
    startTransition(async () => {
      const resultado = await accion();
      if (resultado?.error) setError(resultado.error);
    });
  }

  return (
    <Card className="flex flex-col gap-3">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <p className="font-medium">{propuesta.nombre}</p>
            <Badge>{CATEGORIAS[propuesta.categoria]}</Badge>
            <Badge tono={propuesta.destacada ? "marca" : "neutro"}>
              {propuesta.votos} {propuesta.votos === 1 ? "voto" : "votos"}
            </Badge>
          </div>
          <p className="text-texto-suave mt-1 text-sm">{propuesta.descripcion}</p>
          <p className="text-texto-suave mt-2 text-xs">
            Cuenta cuando: {propuesta.criterio_exito} · {EVIDENCIAS[propuesta.tipo_evidencia]} ·{" "}
            {DIFICULTADES[propuesta.dificultad]}
            {propuesta.autor ? ` · @${propuesta.autor}` : ""}
          </p>
        </div>
      </div>

      <Input
        value={motivo}
        onChange={(evento) => setMotivo(evento.target.value)}
        placeholder="Motivo del rechazo (se lo enseñamos a quien la propuso)"
        maxLength={280}
      />

      <div className="flex flex-wrap gap-2">
        <Button disabled={pending} onClick={() => ejecutar(() => aprobarPropuesta(propuesta.id))}>
          Añadir al catálogo
        </Button>
        <Button
          variante="peligro"
          disabled={pending || motivo.trim().length < 5}
          title={motivo.trim().length < 5 ? "Escribe el motivo" : undefined}
          onClick={() => ejecutar(() => rechazarPropuesta(propuesta.id, motivo))}
        >
          Rechazar
        </Button>
      </div>

      {error ? <Alert tipo="error">{error}</Alert> : null}
    </Card>
  );
}
