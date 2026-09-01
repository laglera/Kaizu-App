"use client";

import { useState, useTransition } from "react";

import { Button, ButtonLink } from "@/components/ui";
import { unirseAClan } from "@/lib/actions/clan";
import { aceptarInvitacion } from "@/lib/actions/social";

export function AceptarInvitacion({ codigo, nombre }: { codigo: string; nombre: string }) {
  const [error, setError] = useState<string | null>(null);
  const [pendiente, startTransition] = useTransition();

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap gap-3">
        <Button
          disabled={pendiente}
          onClick={() =>
            startTransition(async () => {
              const resultado = await aceptarInvitacion(codigo);
              if (resultado?.error) setError(resultado.error);
            })
          }
        >
          {pendiente ? "Aceptando…" : `Ser compañero de ${nombre}`}
        </Button>
        <ButtonLink href="/dashboard" variante="fantasma">
          Ahora no
        </ButtonLink>
      </div>
      {error ? <p className="text-peligro text-sm">{error}</p> : null}
    </div>
  );
}

/** El mismo gesto que aceptar al compañero, para un clan. */
export function EntrarEnClan({ codigo, nombre }: { codigo: string; nombre: string }) {
  const [error, setError] = useState<string | null>(null);
  const [pendiente, startTransition] = useTransition();

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap gap-3">
        <Button
          disabled={pendiente}
          onClick={() =>
            startTransition(async () => {
              const resultado = await unirseAClan(codigo);
              if (resultado?.error) setError(resultado.error);
            })
          }
        >
          {pendiente ? "Entrando…" : `Entrar en ${nombre}`}
        </Button>
        <ButtonLink href="/dashboard" variante="fantasma">
          Ahora no
        </ButtonLink>
      </div>
      {error ? <p className="text-peligro text-sm">{error}</p> : null}
    </div>
  );
}
