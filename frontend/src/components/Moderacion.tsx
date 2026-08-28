"use client";

import { useState, useTransition } from "react";

import { Button, Input } from "@/components/ui";
import { aprobarEvidencia, rechazarEvidencia, suspenderUsuario } from "@/lib/actions/admin";

/**
 * Las tres decisiones sobre una evidencia en cola.
 *
 * La nota se envía en las dos: aprobando queda en el registro de moderación, y
 * rechazando es lo que el autor lee. Rechazar sin explicación es la vía más rápida a un
 * usuario que no entiende qué ha hecho mal y lo repite.
 */
export function DecidirEvidencia({ logId, usuario }: { logId: number; usuario: string }) {
  const [nota, setNota] = useState("");
  const [mensaje, setMensaje] = useState<string | null>(null);
  const [suspendiendo, setSuspendiendo] = useState(false);
  const [pendiente, startTransition] = useTransition();

  function ejecutar(accion: () => Promise<{ error?: string; exito?: string }>) {
    startTransition(async () => {
      const resultado = await accion();
      setMensaje(resultado.error ?? resultado.exito ?? null);
    });
  }

  return (
    <div className="border-borde flex flex-col gap-3 border-t pt-4">
      <Input
        value={nota}
        onChange={(e) => setNota(e.target.value)}
        maxLength={280}
        placeholder="Nota para el autor (se le muestra si retiras la evidencia)"
        aria-label="Nota de moderación"
      />
      <div className="flex flex-wrap gap-2">
        <Button
          disabled={pendiente}
          onClick={() => ejecutar(() => aprobarEvidencia(logId, nota || null))}
        >
          Es válida
        </Button>
        <Button
          variante="peligro"
          disabled={pendiente}
          onClick={() => ejecutar(() => rechazarEvidencia(logId, nota || null))}
        >
          Retirar
        </Button>
        {!suspendiendo ? (
          <Button variante="fantasma" onClick={() => setSuspendiendo(true)}>
            Suspender a @{usuario}
          </Button>
        ) : (
          <Button
            variante="peligro"
            disabled={pendiente || nota.trim().length < 5}
            title={nota.trim().length < 5 ? "Escribe el motivo en la nota" : undefined}
            onClick={() => ejecutar(() => suspenderUsuario(usuario, nota))}
          >
            Confirmar suspensión
          </Button>
        )}
      </div>
      {/* La suspensión corta el acceso entero y no se levanta sola: pedir el motivo por
          escrito antes de confirmarla es la única fricción que la separa de un clic. */}
      {suspendiendo ? (
        <p className="text-texto-suave text-xs">
          Suspender corta el acceso completo y solo lo levanta otra persona del equipo. El motivo de
          la nota queda registrado.
        </p>
      ) : null}
      {mensaje ? <p className="text-sm">{mensaje}</p> : null}
    </div>
  );
}
