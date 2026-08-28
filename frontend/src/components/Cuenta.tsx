"use client";

import { useActionState, useState, useTransition } from "react";

import { Button, Field, Input } from "@/components/ui";
import {
  cancelarDescanso,
  comprarArticulo,
  pedirDescanso,
  type EstadoCuenta,
} from "@/lib/actions/account";
import type { Articulo } from "@/lib/types";

export function ComprarArticulo({ articulo }: { articulo: Articulo }) {
  const [error, setError] = useState<string | null>(null);
  const [pendiente, startTransition] = useTransition();

  return (
    <div className="flex shrink-0 flex-col items-end gap-1">
      <Button
        disabled={pendiente || !articulo.asequible}
        title={articulo.motivo_no_disponible ?? undefined}
        onClick={() =>
          startTransition(async () => {
            const resultado = await comprarArticulo(articulo.codigo);
            setError(resultado.error ?? null);
          })
        }
      >
        {articulo.precio.toLocaleString("es-ES")} monedas
      </Button>
      {/* El motivo se enseña escrito además de en el `title`: un botón deshabilitado sin
          explicación es la forma más rápida de que alguien crea que la app está rota. */}
      {!articulo.asequible && articulo.motivo_no_disponible ? (
        <p className="text-texto-suave text-xs">{articulo.motivo_no_disponible}</p>
      ) : null}
      {error ? <p className="text-peligro text-xs">{error}</p> : null}
    </div>
  );
}

export function PedirDescanso({ primerDia }: { primerDia: string }) {
  const [estado, accion, pendiente] = useActionState<EstadoCuenta, FormData>(pedirDescanso, {});

  return (
    <form action={accion} className="flex flex-wrap items-end gap-3">
      <Field label="Desde" id="descanso-desde">
        {/* El mínimo lo calcula el backend con la zona horaria del usuario: el navegador
            no siempre está en la que tiene configurada. */}
        <Input id="descanso-desde" name="desde" type="date" min={primerDia} required />
      </Field>
      <Field label="Hasta" id="descanso-hasta" hint="Déjalo vacío para un solo día">
        <Input id="descanso-hasta" name="hasta" type="date" min={primerDia} />
      </Field>
      <Button type="submit" disabled={pendiente}>
        {pendiente ? "Programando…" : "Programar"}
      </Button>
      {estado.error ? <p className="text-peligro w-full text-sm">{estado.error}</p> : null}
      {estado.exito ? <p className="text-marca-fuerte w-full text-sm">{estado.exito}</p> : null}
    </form>
  );
}

export function CancelarDescanso({ periodoId }: { periodoId: number }) {
  const [pendiente, startTransition] = useTransition();
  return (
    <Button
      variante="fantasma"
      disabled={pendiente}
      onClick={() => startTransition(() => cancelarDescanso(periodoId).then(() => undefined))}
    >
      Cancelar
    </Button>
  );
}
