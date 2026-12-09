"use client";

import { CheckIcon } from "@phosphor-icons/react";
import { useActionState, useRef, useState, useTransition } from "react";

import { Button, Input, Textarea } from "@/components/ui";
import { completarHabito, deshacerRegistro } from "@/lib/actions/logs";
import type { EstadoRegistro } from "@/lib/actions/logs";
import { MOTIVOS_REVISION, type HabitoDelDia } from "@/lib/types";

/**
 * Una tarea de hoy: una casilla que se marca y su nombre (ADR-044, ADR-047).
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
  // Si el servidor rechaza la nota, vuelve como `defaultValue`: React vacía el formulario
  // al terminar la acción, y sin esto habría que escribirla entera otra vez.
  const [estado, accion, pendiente] = useActionState<
    EstadoRegistro & { texto?: string; intento?: number },
    FormData
  >(async (previo, datos) => {
    const resultado = await completarHabito(habito.habit_id, previo, datos);
    if (!resultado.error) return resultado;
    return {
      ...resultado,
      texto: String(datos.get("texto") ?? ""),
      intento: (previo.intento ?? 0) + 1,
    };
  }, {});
  const [abierta, setAbierta] = useState(false);
  const directa = habito.tipo_evidencia === "checkbox";

  return (
    <li className="py-3.5">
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
            className="border-borde-control bg-superficie hover:border-marca hover:bg-marca-suave flex h-7 w-7 shrink-0 items-center justify-center rounded-lg border-[1.5px] transition-colors disabled:opacity-50"
          >
            {pendiente ? <span className="bg-marca h-2 w-2 animate-pulse rounded-full" /> : null}
          </button>
          <div className="min-w-0 flex-1">
            <p className="pt-0.5 leading-snug font-medium break-words">{habito.nombre}</p>
            {!directa ? (
              <p className="text-texto-tenue mt-0.5 text-[0.8125rem]">
                {PIDE[habito.tipo_evidencia]}
              </p>
            ) : null}
          </div>
        </div>

        {abierta && !directa ? (
          <Evidencia
            // Tras un rechazo se monta de nuevo: el campo de archivo ya viene vacío, y la
            // vista previa de la foto anterior haría creer que sigue elegida.
            key={estado.intento ?? 0}
            habito={habito}
            puedeSubirEvidencia={puedeSubirEvidencia}
            pendiente={pendiente}
            texto={estado.texto}
          />
        ) : null}

        {estado.error ? (
          <p role="alert" className="text-peligro mt-2 ml-10 text-sm">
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
  texto,
}: {
  habito: HabitoDelDia;
  puedeSubirEvidencia: boolean;
  pendiente: boolean;
  /** La nota que se mandó y el servidor rechazó, para no tener que escribirla otra vez. */
  texto?: string;
}) {
  const [previa, setPrevia] = useState<string | null>(null);
  const objetoUrl = useRef<string | null>(null);
  const pideArchivo = habito.tipo_evidencia === "foto" || habito.tipo_evidencia === "video";

  if (pideArchivo && !puedeSubirEvidencia) {
    return (
      <p className="text-texto-suave mt-2 ml-10 text-sm">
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
    <div className="mt-3 ml-10 flex flex-col gap-2.5">
      {habito.tipo_evidencia === "texto" ? (
        <>
          <label htmlFor={id} className="sr-only">
            ¿Qué has hecho?
          </label>
          <Textarea
            id={id}
            name="texto"
            defaultValue={texto}
            rows={2}
            required
            minLength={10}
            placeholder="¿Qué has hecho? (10 caracteres o más)"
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
            className="file:bg-superficie-hundida file:text-texto file:mr-3 file:rounded-lg file:border-0 file:px-3 file:py-1 file:font-medium"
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
    <li className="py-3.5">
      <div className="flex items-start gap-3">
        <span
          className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-lg ${
            rechazada ? "border-peligro border-[1.5px]" : "bg-marca text-marca-contraste"
          }`}
        >
          {rechazada ? null : <CheckIcon weight="bold" aria-hidden="true" className="h-4 w-4" />}
        </span>
        <div className="min-w-0 flex-1">
          <p
            className={`pt-0.5 leading-snug font-medium break-words ${rechazada ? "" : "text-texto-tenue decoration-texto-tenue/60 line-through"}`}
          >
            {habito.nombre}
            <span className="sr-only">{rechazada ? " (retirada)" : " (hecha)"}</span>
          </p>
          {log.estado === "en_revision" ? (
            <p className="text-texto-tenue mt-0.5 text-[0.8125rem]">
              En revisión: {MOTIVOS_REVISION[log.motivo_revision].toLowerCase()}
            </p>
          ) : null}
          {rechazada ? (
            <p className="text-peligro mt-0.5 text-[0.8125rem]">
              Se retiró la evidencia y no cuenta para hoy
            </p>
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
            className="text-texto-tenue hover:text-texto min-h-7 shrink-0 text-sm underline-offset-4 hover:underline disabled:opacity-50"
          >
            Deshacer
          </button>
        ) : null}
      </div>
      {error ? (
        <p role="alert" className="text-peligro mt-1 ml-10 text-sm">
          {error}
        </p>
      ) : null}
    </li>
  );
}
