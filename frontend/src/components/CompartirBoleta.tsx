"use client";

import { useState, useTransition } from "react";

import { Button, Card } from "@/components/ui";
import { compartirBoleta, dejarDeCompartirBoleta } from "@/lib/actions/social";

/**
 * Compartir la boleta como enlace público.
 *
 * El texto dice exactamente qué se publica y qué no, y no está en letra pequeña: es la
 * única superficie de Kaizu que se ve sin cuenta, y quien pulsa tiene que saber que sus
 * hábitos concretos y su evidencia no salen de aquí.
 */
export function CompartirBoleta({ enlaceActual }: { enlaceActual: string | null }) {
  const [enlace, setEnlace] = useState<string | null>(enlaceActual);
  const [error, setError] = useState<string | null>(null);
  const [copiado, setCopiado] = useState(false);
  const [pendiente, startTransition] = useTransition();

  return (
    <Card className="flex flex-col gap-4">
      <div>
        <h2>Compartir esta boleta</h2>
        <p className="text-texto-suave mt-1 text-sm">
          Crea un enlace público con el porcentaje, los días perfectos, la racha y el nivel. No
          salen tus hábitos, ni tus fotos, ni tu correo. Es una copia congelada: lo que hagas
          después no se añade.
        </p>
      </div>

      {enlace ? (
        <div className="flex flex-col gap-2">
          <code className="border-borde bg-superficie-hundida rounded-control overflow-x-auto border px-3 py-2 text-xs">
            {enlace}
          </code>
          <div className="flex flex-wrap items-center gap-3">
            <Button
              variante="secundario"
              onClick={async () => {
                try {
                  await navigator.clipboard.writeText(enlace);
                  setCopiado(true);
                } catch {
                  setCopiado(false);
                }
              }}
            >
              {copiado ? "Copiado" : "Copiar enlace"}
            </Button>
            <Button
              variante="fantasma"
              disabled={pendiente}
              onClick={() =>
                startTransition(async () => {
                  const resultado = await dejarDeCompartirBoleta();
                  if (resultado.error) setError(resultado.error);
                  else setEnlace(null);
                })
              }
            >
              Dejar de compartir
            </Button>
          </div>
        </div>
      ) : (
        <div>
          <Button
            disabled={pendiente}
            onClick={() =>
              startTransition(async () => {
                const resultado = await compartirBoleta();
                setError(resultado.error ?? null);
                setEnlace(resultado.enlace ?? null);
              })
            }
          >
            Crear enlace público
          </Button>
        </div>
      )}

      {error ? <p className="text-peligro text-sm">{error}</p> : null}
    </Card>
  );
}
