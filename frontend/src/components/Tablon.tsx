"use client";

import { useActionState, useTransition } from "react";

import { SubmitButton } from "@/components/forms/SubmitButton";
import { Button, Card, Textarea } from "@/components/ui";
import { escribirEnTablon, retirarDelTablon, type EstadoClanAccion } from "@/lib/actions/clan";
import type { MensajeClan } from "@/lib/types";

/**
 * El tablón del clan.
 *
 * Deliberadamente no parece un chat: sin burbujas, sin indicador de escritura, sin
 * scroll infinito. Es una lista de avisos, y el diseño tiene que decirlo antes de que
 * nadie escriba, porque lo que se espera de un chat —respuesta inmediata, conversación—
 * no es lo que esto ofrece.
 */
export function Tablon({ mensajes }: { mensajes: MensajeClan[] }) {
  const [estado, accion, pendiente] = useActionState<EstadoClanAccion, FormData>(
    escribirEnTablon,
    {},
  );

  return (
    <Card className="flex flex-col gap-4">
      <div>
        <h2>Tablón</h2>
        <p className="text-texto-suave mt-1 text-sm">
          Para avisar de algo al clan: una lesión, un viaje, un mal día. No es un chat y no hay
          conversaciones privadas.
        </p>
      </div>

      {mensajes.length === 0 ? (
        <p className="text-texto-suave text-sm">Todavía no ha escrito nadie.</p>
      ) : (
        <ul className="flex flex-col gap-3">
          {mensajes.map((mensaje) => (
            <Mensaje key={mensaje.id} mensaje={mensaje} />
          ))}
        </ul>
      )}

      <form action={accion} className="border-borde flex flex-col gap-2 border-t pt-4">
        {estado.error ? <p className="text-peligro text-sm">{estado.error}</p> : null}
        <Textarea
          name="texto"
          rows={2}
          maxLength={500}
          required
          placeholder="Cuéntale algo a tu clan"
          aria-label="Mensaje para el clan"
        />
        <div>
          <SubmitButton pending={pendiente} variante="secundario">
            Publicar
          </SubmitButton>
        </div>
      </form>
    </Card>
  );
}

function Mensaje({ mensaje }: { mensaje: MensajeClan }) {
  const [pendiente, startTransition] = useTransition();
  const nombre = mensaje.autor?.display_name ?? mensaje.autor?.username ?? "Alguien que se fue";
  const cuando = new Date(mensaje.creado_en).toLocaleString("es-ES", {
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  });

  if (mensaje.retirado) {
    // El hueco se enseña en vez de saltárselo: una conversación con agujeros silenciosos
    // se lee peor que una con huecos explicados.
    return <li className="text-texto-suave text-sm italic">Mensaje retirado · {cuando}</li>;
  }

  return (
    <li className="border-borde border-l-2 pl-3">
      <div className="flex flex-wrap items-baseline gap-2">
        <span className="text-sm font-medium">{nombre}</span>
        <span className="text-texto-suave text-xs">{cuando}</span>
        {mensaje.puedo_retirarlo ? (
          <Button
            variante="fantasma"
            className="ml-auto text-xs"
            disabled={pendiente}
            onClick={() =>
              startTransition(() => retirarDelTablon(mensaje.id).then(() => undefined))
            }
          >
            Retirar
          </Button>
        ) : null}
      </div>
      <p className="mt-1 text-sm whitespace-pre-wrap">{mensaje.texto}</p>
    </li>
  );
}
