"use client";

import { useActionState, useRef, useState, useTransition } from "react";

import { Badge, Button, Field, Input, Textarea } from "@/components/ui";
import { completarHabito, deshacerRegistro } from "@/lib/actions/logs";
import type { EstadoRegistro } from "@/lib/actions/logs";
import { ESTADOS_LOG, EVIDENCIAS, MOTIVOS_REVISION, type HabitoDelDia } from "@/lib/types";

/**
 * Un hábito del día: o su formulario de evidencia, o lo que ya se registró.
 *
 * El formulario está plegado hasta que se pulsa "Completar". Con tres o cinco hábitos
 * abiertos a la vez, la pantalla principal sería una lista de formularios y la acción de
 * hoy no se distinguiría de la de mañana.
 *
 * La foto se previsualiza en el navegador antes de enviarla. Es la única comprobación que
 * el usuario puede hacer de que ha elegido la imagen correcta, y equivocarse cuesta un día
 * entero: solo se puede registrar una vez por hábito y día.
 */
export function HabitoHoy({
  habito,
  puedeSubirEvidencia,
}: {
  habito: HabitoDelDia;
  puedeSubirEvidencia: boolean;
}) {
  const [abierto, setAbierto] = useState(false);

  if (habito.log) return <YaRegistrado habito={habito} />;

  return (
    <li className="bg-superficie border-borde rounded-caja border p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <h3>{habito.nombre}</h3>
          <p className="text-texto-suave mt-1 text-sm">{habito.criterio_exito}</p>
        </div>
        {!abierto ? (
          <Button onClick={() => setAbierto(true)}>Completar</Button>
        ) : (
          <Button variante="fantasma" onClick={() => setAbierto(false)}>
            Cancelar
          </Button>
        )}
      </div>

      {abierto ? (
        <FormularioEvidencia habito={habito} puedeSubirEvidencia={puedeSubirEvidencia} />
      ) : (
        <p className="text-texto-suave mt-3 text-xs">
          Se demuestra con {EVIDENCIAS[habito.tipo_evidencia].toLowerCase()}
        </p>
      )}
    </li>
  );
}

function FormularioEvidencia({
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
  const [previsualizacion, setPrevisualizacion] = useState<string | null>(null);
  const objetoUrl = useRef<string | null>(null);

  const pideArchivo = habito.tipo_evidencia === "foto" || habito.tipo_evidencia === "video";

  if (pideArchivo && !puedeSubirEvidencia) {
    return (
      <p className="border-hp/40 bg-aviso-suave rounded-caja mt-4 border px-4 py-3 text-sm">
        Para subir fotos o vídeos hace falta tu consentimiento explícito. Puedes darlo, y retirarlo
        cuando quieras, desde{" "}
        <a className="underline" href="/perfil">
          tu perfil
        </a>
        .
      </p>
    );
  }

  function alElegirArchivo(evento: React.ChangeEvent<HTMLInputElement>) {
    const archivo = evento.target.files?.[0];
    // Se revoca el objeto anterior: cada `createObjectURL` retiene el fichero en memoria
    // hasta que se libera, y aquí se cambia de imagen tantas veces como haga falta.
    if (objetoUrl.current) URL.revokeObjectURL(objetoUrl.current);
    if (!archivo) {
      objetoUrl.current = null;
      setPrevisualizacion(null);
      return;
    }
    objetoUrl.current = URL.createObjectURL(archivo);
    setPrevisualizacion(habito.tipo_evidencia === "foto" ? objetoUrl.current : null);
  }

  return (
    <form action={accion} className="mt-4 flex flex-col gap-4">
      {pideArchivo ? (
        <Field
          label={habito.tipo_evidencia === "foto" ? "Tu foto" : "Tu vídeo"}
          id={`file-${habito.habit_id}`}
          hint={
            habito.tipo_evidencia === "foto"
              ? "Se comprime y se le quitan los datos de ubicación antes de guardarla."
              : "Máximo 30 segundos."
          }
        >
          <input
            id={`file-${habito.habit_id}`}
            name="file"
            type="file"
            required
            // `capture` abre la cámara directamente en el móvil, que es donde se registra
            // el hábito en el momento de hacerlo.
            capture="environment"
            accept={habito.tipo_evidencia === "foto" ? "image/*" : "video/mp4,video/quicktime"}
            onChange={alElegirArchivo}
            className="border-borde-fuerte bg-superficie rounded-control w-full border px-3 py-2 text-sm transition-colors duration-150"
          />
        </Field>
      ) : null}

      {previsualizacion ? (
        // Es un blob local, no una imagen remota: `next/image` no puede optimizar lo
        // que no ha salido del navegador.
        // eslint-disable-next-line @next/next/no-img-element
        <img
          src={previsualizacion}
          alt="Previsualización de tu evidencia"
          className="border-borde rounded-caja max-h-56 w-full border object-contain"
        />
      ) : null}

      {habito.tipo_evidencia === "texto" ? (
        <Field
          label="¿Qué has hecho?"
          id={`texto-${habito.habit_id}`}
          hint="Al menos 10 caracteres. Lo verá tu compañero si tienes."
        >
          <Textarea id={`texto-${habito.habit_id}`} name="texto" rows={3} required minLength={10} />
        </Field>
      ) : null}

      {habito.metrica_nombre ? (
        <Field
          label={`${habito.metrica_nombre} (${habito.metrica_unidad})`}
          id={`metrica-${habito.habit_id}`}
          hint="Es lo que suma tu boleta de 30 días. Puedes dejarlo en blanco."
        >
          <Input
            id={`metrica-${habito.habit_id}`}
            name="valor_metrica"
            type="number"
            min={0}
            step="0.01"
            inputMode="decimal"
          />
        </Field>
      ) : null}

      <Field label="Nota (opcional)" id={`nota-${habito.habit_id}`}>
        <Input id={`nota-${habito.habit_id}`} name="nota" maxLength={280} />
      </Field>

      {estado.error ? <p className="text-peligro text-sm">{estado.error}</p> : null}

      <Button type="submit" disabled={pendiente} className="self-start">
        {pendiente ? "Guardando…" : "Registrar"}
      </Button>
    </form>
  );
}

function YaRegistrado({ habito }: { habito: HabitoDelDia }) {
  const log = habito.log!;
  const [pendiente, startTransition] = useTransition();
  const [error, setError] = useState<string | null>(null);

  const rechazada = log.estado === "rechazado";
  const enRevision = log.estado === "en_revision";

  return (
    <li
      className={`bg-superficie rounded-caja border p-5 ${
        rechazada ? "border-peligro/40" : "border-marca/40"
      }`}
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <h3>{habito.nombre}</h3>
            <Badge tono={rechazada ? "aviso" : enRevision ? "aviso" : "marca"}>
              {ESTADOS_LOG[log.estado]}
            </Badge>
            {log.xp_otorgado > 0 ? <Badge>+{log.xp_otorgado} XP</Badge> : null}
          </div>
          {enRevision ? (
            <p className="text-texto-suave mt-1 text-sm">
              {MOTIVOS_REVISION[log.motivo_revision]}. Cuenta para hoy mientras se revisa.
            </p>
          ) : null}
          {rechazada ? (
            <p className="text-peligro mt-1 text-sm">
              Se retiró esta evidencia y no cuenta para el día.
            </p>
          ) : null}
        </div>

        {log.estado === "aprobado" ? (
          <Button
            variante="fantasma"
            disabled={pendiente}
            onClick={() =>
              startTransition(async () => {
                const resultado = await deshacerRegistro(log.id);
                if (resultado?.error) setError(resultado.error);
              })
            }
          >
            Deshacer
          </Button>
        ) : null}
      </div>

      <Evidencia log={log} />

      {log.valor_metrica && habito.metrica_nombre ? (
        <p className="text-texto-suave mt-3 text-sm">
          {habito.metrica_nombre}: {Number(log.valor_metrica).toLocaleString("es-ES")}{" "}
          {habito.metrica_unidad}
        </p>
      ) : null}
      {log.nota ? <p className="mt-2 text-sm">{log.nota}</p> : null}
      {error ? <p className="text-peligro mt-3 text-sm">{error}</p> : null}
    </li>
  );
}

/**
 * La evidencia guardada.
 *
 * `evidencia_url` es una URL firmada que caduca en minutos, así que se pinta tal cual y
 * no se cachea. Cuando la retención de 90 días se lleva el fichero, la fila sigue ahí y
 * hay que decirlo: "no subió nada" y "ya cumplió su retención" son cosas distintas.
 */
function Evidencia({ log }: { log: NonNullable<HabitoDelDia["log"]> }) {
  // La evidencia importada se marca como tal: quien abre la aplicación y encuentra el
  // hábito hecho tiene que ver de dónde ha salido, o su propio marcador deja de
  // entenderse.
  if (log.tipo_evidencia === "dispositivo") {
    return (
      <p className="border-marca/40 bg-marca-suave text-marca-fuerte rounded-caja mt-3 border px-3 py-2 text-sm">
        Verificado con tu actividad: {log.evidencia_texto}
      </p>
    );
  }
  if (log.evidencia_texto) {
    return (
      <blockquote className="border-borde text-texto-suave mt-3 border-l-2 pl-3 text-sm">
        {log.evidencia_texto}
      </blockquote>
    );
  }
  if (log.evidencia_purgada) {
    return (
      <p className="text-texto-suave mt-3 text-xs">
        La imagen se borró al cumplir los 90 días de retención. El registro se conserva.
      </p>
    );
  }
  if (!log.evidencia_url) return null;
  if (log.tipo_evidencia === "video") {
    return (
      <video
        controls
        src={log.evidencia_url}
        className="border-borde rounded-caja mt-3 max-h-64 w-full border"
      />
    );
  }
  return (
    // URL firmada de vida corta: el optimizador de `next/image` la cachearía y acabaría
    // sirviendo un enlace ya caducado.
    // eslint-disable-next-line @next/next/no-img-element
    <img
      src={log.evidencia_url}
      alt="Tu evidencia"
      className="border-borde rounded-caja mt-3 max-h-64 w-full border object-contain"
    />
  );
}
