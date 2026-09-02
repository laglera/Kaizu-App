"use client";

import { HandsClappingIcon } from "@phosphor-icons/react";
import { useState, useTransition } from "react";

import { Badge, Button, Card, Select, Textarea } from "@/components/ui";
import { reportarEvidencia } from "@/lib/actions/logs";
import {
  alternarAplauso,
  cancelarInvitacion,
  crearInvitacion,
  terminarPareja,
} from "@/lib/actions/social";
import { ESTADOS_LOG, MOTIVOS_REPORTE, type HabitoDelDia, type ReportReason } from "@/lib/types";

/**
 * Generar y copiar el enlace de invitación.
 *
 * El código en claro solo existe en la respuesta que lo crea —en la base de datos queda
 * su SHA-256—, así que la pantalla lo retiene en estado local hasta que se copia. Si se
 * recarga, hay que generar otro, y eso es correcto: un enlace que se puede recuperar
 * indefinidamente es un enlace que sigue siendo válido para quien lo encontró.
 */
export function InvitarCompanero({ hayPendiente }: { hayPendiente: boolean }) {
  const [enlace, setEnlace] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [copiado, setCopiado] = useState(false);
  const [pendiente, startTransition] = useTransition();

  function generar() {
    setError(null);
    startTransition(async () => {
      const resultado = await crearInvitacion();
      if (resultado.error) setError(resultado.error);
      else setEnlace(resultado.enlace ?? null);
    });
  }

  async function copiar() {
    if (!enlace) return;
    try {
      await navigator.clipboard.writeText(enlace);
      setCopiado(true);
    } catch {
      // Sin permiso de portapapeles el enlace sigue visible y seleccionable a mano.
      setCopiado(false);
    }
  }

  return (
    <Card className="flex flex-col gap-4">
      <div>
        <h2>Invita a alguien</h2>
        <p className="text-texto-suave mt-1 text-sm">
          Veréis el día del otro y podréis aplaudiros. Comparte el enlace por donde quieras: quien
          lo abra y tenga cuenta se convierte en tu compañero.
        </p>
      </div>

      {enlace ? (
        <div className="flex flex-col gap-2">
          <code className="border-borde bg-superficie-hundida rounded-control overflow-x-auto border px-3 py-2 text-xs">
            {enlace}
          </code>
          <div className="flex items-center gap-3">
            <Button variante="secundario" onClick={copiar}>
              {copiado ? "Copiado" : "Copiar enlace"}
            </Button>
            <p className="text-texto-suave text-xs">
              Solo se muestra ahora. Si lo pierdes, genera otro.
            </p>
          </div>
        </div>
      ) : (
        <div className="flex flex-wrap items-center gap-3">
          <Button onClick={generar} disabled={pendiente}>
            {hayPendiente ? "Generar un enlace nuevo" : "Crear enlace de invitación"}
          </Button>
          {hayPendiente ? (
            <Button
              variante="fantasma"
              disabled={pendiente}
              onClick={() => startTransition(() => cancelarInvitacion().then(() => undefined))}
            >
              Cancelar la invitación abierta
            </Button>
          ) : null}
        </div>
      )}

      {hayPendiente && !enlace ? (
        <p className="text-texto-suave text-xs">
          Tienes una invitación abierta. Generar otra invalida la anterior.
        </p>
      ) : null}
      {error ? <p className="text-peligro text-sm">{error}</p> : null}
    </Card>
  );
}

export function TerminarPareja({ nombre }: { nombre: string }) {
  const [confirmando, setConfirmando] = useState(false);
  const [pendiente, startTransition] = useTransition();

  if (!confirmando) {
    return (
      <Button variante="fantasma" onClick={() => setConfirmando(true)}>
        Dejar de ser compañeros
      </Button>
    );
  }

  return (
    <div className="flex flex-wrap items-center gap-3">
      <p className="text-sm">¿Seguro? {nombre} dejará de ver tu día y tú el suyo, al instante.</p>
      <Button
        variante="peligro"
        disabled={pendiente}
        onClick={() => startTransition(() => terminarPareja().then(() => undefined))}
      >
        Sí, terminar
      </Button>
      <Button variante="fantasma" onClick={() => setConfirmando(false)}>
        No
      </Button>
    </div>
  );
}

/** Un hábito del compañero, con su evidencia, el aplauso y el botón de reporte. */
export function HabitoDelCompanero({ habito }: { habito: HabitoDelDia }) {
  const log = habito.log;

  return (
    <li className="bg-superficie border-borde rounded-caja border p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <h3>{habito.nombre}</h3>
            {log ? (
              <Badge tono={log.estado === "aprobado" ? "marca" : "aviso"}>
                {ESTADOS_LOG[log.estado]}
              </Badge>
            ) : (
              <Badge>Pendiente</Badge>
            )}
          </div>
          <p className="text-texto-suave mt-1 text-sm">{habito.criterio_exito}</p>
        </div>
        {log ? <Aplauso log={log} /> : null}
      </div>

      {log ? <EvidenciaAjena log={log} /> : null}
      {log ? <Reportar logId={log.id} /> : null}
    </li>
  );
}

function Aplauso({ log }: { log: NonNullable<HabitoDelDia["log"]> }) {
  const [pendiente, startTransition] = useTransition();
  return (
    <Button
      variante={log.he_aplaudido ? "primario" : "secundario"}
      disabled={pendiente}
      aria-pressed={log.he_aplaudido}
      onClick={() =>
        startTransition(() => alternarAplauso(log.id, log.he_aplaudido).then(() => undefined))
      }
    >
      <HandsClappingIcon
        aria-hidden="true"
        size={18}
        weight={log.he_aplaudido ? "fill" : "regular"}
      />
      <span>{log.aplausos}</span>
      <span className="sr-only">
        {log.he_aplaudido ? "Quitar tu aplauso" : "Aplaudir esta evidencia"}
      </span>
    </Button>
  );
}

function EvidenciaAjena({ log }: { log: NonNullable<HabitoDelDia["log"]> }) {
  // Un hábito marcado sin prueba se dice, no se disimula: en el clan cambia lo que
  // significa ver el día de otro como cumplido (ADR-028).
  if (log.tipo_evidencia === "checkbox") {
    return (
      <p className="border-hp/40 bg-aviso-suave rounded-caja mt-3 border px-3 py-2 text-xs">
        Marcado sin prueba.
      </p>
    );
  }
  if (log.evidencia_texto) {
    return (
      <blockquote className="border-borde mt-3 border-l-2 pl-3 text-sm">
        {log.evidencia_texto}
      </blockquote>
    );
  }
  if (log.evidencia_purgada) {
    return <p className="text-texto-suave mt-3 text-xs">La imagen ya cumplió su retención.</p>;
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
    // eslint-disable-next-line @next/next/no-img-element -- URL firmada de vida corta.
    <img
      src={log.evidencia_url}
      alt="Evidencia de tu compañero"
      className="border-borde rounded-caja mt-3 max-h-64 w-full border object-contain"
    />
  );
}

/**
 * Reportar una evidencia.
 *
 * Está plegado y en tono neutro deliberadamente: desde que la evidencia se comparte con
 * otra persona esto es una plataforma de subida de imágenes y necesita un camino para
 * decir "esto no debería estar aquí" (DECISIONS.md §6.3). Ponerlo demasiado a mano en una
 * relación de dos personas lo convierte en una forma de discutir.
 */
function Reportar({ logId }: { logId: number }) {
  const [abierto, setAbierto] = useState(false);
  const [motivo, setMotivo] = useState<ReportReason>("no_demuestra_habito");
  const [comentario, setComentario] = useState("");
  const [resultado, setResultado] = useState<string | null>(null);
  const [pendiente, startTransition] = useTransition();

  if (resultado) return <p className="text-texto-suave mt-3 text-xs">{resultado}</p>;

  if (!abierto) {
    return (
      <button
        type="button"
        onClick={() => setAbierto(true)}
        className="text-texto-suave hover:text-texto mt-3 text-xs underline"
      >
        Reportar esta evidencia
      </button>
    );
  }

  return (
    <div className="border-borde mt-4 flex flex-col gap-3 border-t pt-4">
      <Select
        value={motivo}
        aria-label="Motivo del reporte"
        onChange={(e) => setMotivo(e.target.value as ReportReason)}
      >
        {Object.entries(MOTIVOS_REPORTE).map(([valor, texto]) => (
          <option key={valor} value={valor}>
            {texto}
          </option>
        ))}
      </Select>
      <Textarea
        rows={2}
        maxLength={280}
        placeholder="Cuéntanos algo más (opcional)"
        aria-label="Comentario del reporte"
        value={comentario}
        onChange={(e) => setComentario(e.target.value)}
      />
      <div className="flex gap-2">
        <Button
          variante="peligro"
          disabled={pendiente}
          onClick={() =>
            startTransition(async () => {
              const respuesta = await reportarEvidencia(logId, motivo, comentario || null);
              setResultado(respuesta.error ?? "Enviado. Alguien del equipo lo revisará.");
            })
          }
        >
          Enviar reporte
        </Button>
        <Button variante="fantasma" onClick={() => setAbierto(false)}>
          Cancelar
        </Button>
      </div>
    </div>
  );
}
