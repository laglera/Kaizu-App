"use client";

import { CheckIcon } from "@phosphor-icons/react";
import { useActionState, useRef, useState, useTransition } from "react";

import { Button, Input, Textarea } from "@/components/ui";
import { completarHabito, deshacerRegistro } from "@/lib/actions/logs";
import type { EstadoRegistro } from "@/lib/actions/logs";
import { MOTIVOS_REVISION, type HabitoDelDia } from "@/lib/types";

/**
 * Una tarea de hoy: un círculo que se marca y su nombre (ADR-044).
 *
 * Las que se demuestran solo marcándolas se completan con un toque. Las que piden una
 * nota, una foto o un vídeo abren debajo lo justo para darla: un campo y un botón. La
 * evidencia sigue siendo obligatoria donde se eligió; lo que se ha quitado es el
 * formulario largo alrededor.
 */
export function Tarea({
  habito,
  puedeSubirEvidencia,
}: {
  habito: HabitoDelDia;
  puedeSubirEvidencia: boolean;
}) {
  if (habito.log) return <TareaHecha habito={habito} />;
  return <TareaPendiente habito={habito} puedeSubirEvidencia={puedeSubirEvidencia} />;
}

function TareaPendiente({
  habito,
  puedeSubirEvidencia,
}: {
  habito: HabitoDelDia;
  puedeSubirEvidencia: boolean;
}) {
  const [estado, accion, pendiente] = useActionState<EstadoRegistro, FormData>(
    completarHabito.bind(null, habito.habit_id),
    {},
  );
  const [abierta, setAbierta] = useState(false);
  const directa = habito.tipo_evidencia === "checkbox";

  return (
    <li>
      <form action={accion}>
        <div className="flex items-start gap-3">
          <button
            type={directa ? "submit" : "button"}
            onClick={directa ? undefined : () => setAbierta((a) => !a)}
            disabled={pendiente}
            aria-label={
              directa ? `Marcar «${habito.nombre}» como hecha` : `Completar «${habito.nombre}»`
            }
            aria-expanded={directa ? undefined : abierta}
            className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full border-2 border-white/70 transition-colors hover:bg-white/20 disabled:opacity-50"
          >
            {pendiente ? <span className="h-2 w-2 animate-pulse rounded-full bg-white" /> : null}
          </button>
          <div className="min-w-0 flex-1">
            <p className="leading-snug font-semibold">{habito.nombre}</p>
            {!directa ? (
              <p className="text-texto-tenue text-xs">{PIDE[habito.tipo_evidencia]}</p>
            ) : null}
          </div>
        </div>

        {abierta && !directa ? (
          <Evidencia
            habito={habito}
            puedeSubirEvidencia={puedeSubirEvidencia}
            pendiente={pendiente}
          />
        ) : null}

        {estado.error ? (
          <p role="alert" className="text-peligro mt-2 ml-9 text-sm">
            {estado.error}
          </p>
        ) : null}
      </form>
    </li>
  );
}

const PIDE: Record<HabitoDelDia["tipo_evidencia"], string> = {
  checkbox: "",
  texto: "Con una nota",
  foto: "Con una foto",
  video: "Con un vídeo",
};

/** Lo que pide la tarea para darse por hecha, dentro del formulario de la propia tarea. */
function Evidencia({
  habito,
  puedeSubirEvidencia,
  pendiente,
}: {
  habito: HabitoDelDia;
  puedeSubirEvidencia: boolean;
  pendiente: boolean;
}) {
  const [previa, setPrevia] = useState<string | null>(null);
  const objetoUrl = useRef<string | null>(null);
  const pideArchivo = habito.tipo_evidencia === "foto" || habito.tipo_evidencia === "video";

  if (pideArchivo && !puedeSubirEvidencia) {
    return (
      <p className="text-texto-suave mt-2 ml-9 text-sm">
        Para subir fotos o vídeos hace falta tu consentimiento. Puedes darlo desde el menú de tu
        cuenta.
      </p>
    );
  }

  function alElegir(evento: React.ChangeEvent<HTMLInputElement>) {
    const archivo = evento.target.files?.[0];
    // Cada `createObjectURL` retiene el fichero en memoria hasta que se libera.
    if (objetoUrl.current) URL.revokeObjectURL(objetoUrl.current);
    objetoUrl.current = archivo ? URL.createObjectURL(archivo) : null;
    setPrevia(archivo && habito.tipo_evidencia === "foto" ? objetoUrl.current : null);
  }

  const id = `evidencia-${habito.habit_id}`;

  return (
    <div className="mt-3 ml-9 flex flex-col gap-2.5">
      {habito.tipo_evidencia === "texto" ? (
        <>
          <label htmlFor={id} className="sr-only">
            ¿Qué has hecho?
          </label>
          <Textarea
            id={id}
            name="texto"
            rows={2}
            required
            minLength={10}
            placeholder="¿Qué has hecho? (10 caracteres o más)"
            className="rounded-2xl!"
          />
        </>
      ) : (
        <>
          <label htmlFor={id} className="sr-only">
            {habito.tipo_evidencia === "foto" ? "Tu foto" : "Tu vídeo"}
          </label>
          <Input
            id={id}
            name="file"
            type="file"
            required
            // En el móvil abre la cámara directamente: es donde se hace la tarea.
            capture="environment"
            accept={habito.tipo_evidencia === "foto" ? "image/*" : "video/mp4,video/quicktime"}
            onChange={alElegir}
            className="file:mr-3 file:rounded-full file:border-0 file:bg-white/25 file:px-3 file:py-1 file:text-white"
          />
          {previa ? (
            // Un blob local: `next/image` no puede optimizar lo que no ha salido del navegador.
            // eslint-disable-next-line @next/next/no-img-element
            <img
              src={previa}
              alt="Tu foto, antes de enviarla"
              className="rounded-caja max-h-40 w-full object-cover"
            />
          ) : null}
        </>
      )}
      <Button type="submit" disabled={pendiente} className="self-start">
        {pendiente ? "Guardando…" : "Hecha"}
      </Button>
    </div>
  );
}

function TareaHecha({ habito }: { habito: HabitoDelDia }) {
  const log = habito.log!;
  const [pendiente, startTransition] = useTransition();
  const [error, setError] = useState<string | null>(null);
  const rechazada = log.estado === "rechazado";

  return (
    <li>
      <div className="flex items-start gap-3">
        <span
          className={`mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full ${
            rechazada ? "border-peligro border-2" : "text-marca-contraste bg-white"
          }`}
        >
          {rechazada ? null : (
            <CheckIcon weight="bold" aria-hidden="true" className="h-3.5 w-3.5" />
          )}
        </span>
        <div className="min-w-0 flex-1">
          <p
            className={`leading-snug font-semibold ${rechazada ? "" : "text-texto-suave line-through decoration-white/60"}`}
          >
            {habito.nombre}
            <span className="sr-only">{rechazada ? " (retirada)" : " (hecha)"}</span>
          </p>
          {log.estado === "en_revision" ? (
            <p className="text-texto-tenue text-xs">
              En revisión: {MOTIVOS_REVISION[log.motivo_revision].toLowerCase()}
            </p>
          ) : null}
          {rechazada ? (
            <p className="text-peligro text-xs">Se retiró la evidencia y no cuenta para hoy</p>
          ) : null}
        </div>
        {log.estado === "aprobado" ? (
          <button
            type="button"
            disabled={pendiente}
            onClick={() =>
              startTransition(async () => {
                const resultado = await deshacerRegistro(log.id);
                setError(resultado?.error ?? null);
              })
            }
            className="text-texto-tenue hover:text-texto shrink-0 text-xs underline-offset-4 hover:underline disabled:opacity-50"
          >
            Deshacer
          </button>
        ) : null}
      </div>
      {error ? (
        <p role="alert" className="text-peligro mt-1 ml-9 text-sm">
          {error}
        </p>
      ) : null}
    </li>
  );
}
