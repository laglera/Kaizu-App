"use client";

import { useState, useTransition } from "react";

import { Button, Card, Textarea } from "@/components/ui";
import { activarJurado, votarEvidencia } from "@/lib/actions/clan";
import type { EvidenciaAJuzgar } from "@/lib/types";

/** El interruptor del clan. Solo lo ve quien lidera. */
export function InterruptorJurado({ activo }: { activo: boolean }) {
  const [error, setError] = useState<string | null>(null);
  const [pendiente, startTransition] = useTransition();

  return (
    <Card className="flex flex-col gap-3">
      <div>
        <h2>Validación por pares</h2>
        <p className="text-texto-suave mt-1 text-sm">
          {activo
            ? "La evidencia de cada uno espera el voto de dos compañeros. Si nadie vota en 48 horas, se da por buena."
            : "Ahora mismo la evidencia se da por buena al subirla. Si lo enciendes, el clan decidirá."}
        </p>
      </div>
      <div className="flex flex-wrap items-center gap-3">
        <Button
          variante={activo ? "secundario" : "primario"}
          disabled={pendiente}
          aria-pressed={activo}
          onClick={() =>
            startTransition(async () => {
              const resultado = await activarJurado(!activo);
              setError(resultado.error ?? null);
            })
          }
        >
          {activo ? "Apagar el jurado" : "Encender el jurado"}
        </Button>
        <p className="text-texto-suave text-xs">
          Apagarlo no reabre lo ya juzgado ni resuelve lo que esté esperando.
        </p>
      </div>
      {error ? <p className="text-peligro text-sm">{error}</p> : null}
    </Card>
  );
}

/**
 * Una evidencia esperando veredicto.
 *
 * No se muestra el recuento de votos: enseñar "ya lleva uno a favor" convierte el segundo
 * voto en un trámite, porque quien llega después vota lo que ya vio.
 */
export function EvidenciaParaVotar({ item }: { item: EvidenciaAJuzgar }) {
  const [rechazando, setRechazando] = useState(false);
  const [motivo, setMotivo] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [pendiente, startTransition] = useTransition();

  const nombre = item.autor.display_name ?? item.autor.username;
  // La fecha absoluta y no un "en X horas": el relativo obliga a leer el reloj durante el
  // render —impuro, y el linter de React lo rechaza con razón— y además envejece mal en
  // una pestaña que lleva toda la tarde abierta.
  const caduca = new Date(item.caduca_en).toLocaleString("es-ES", {
    weekday: "long",
    hour: "2-digit",
    minute: "2-digit",
  });

  return (
    <li className="bg-superficie border-borde rounded-caja border p-5">
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <h3>{item.habito}</h3>
          <p className="text-texto-suave mt-1 text-sm">{item.criterio_exito}</p>
          <p className="text-texto-suave mt-1 text-xs">
            {nombre} · si nadie vota, se da por buena el {caduca}
          </p>
        </div>
      </header>

      <Evidencia item={item} />
      {item.nota ? <p className="text-texto-suave mt-2 text-sm">Nota: {item.nota}</p> : null}

      {rechazando ? (
        <div className="border-borde mt-4 flex flex-col gap-3 border-t pt-4">
          <Textarea
            rows={2}
            maxLength={280}
            autoFocus
            placeholder="¿Por qué no la das por válida?"
            aria-label="Motivo del rechazo"
            value={motivo}
            onChange={(e) => setMotivo(e.target.value)}
          />
          <p className="text-texto-suave text-xs">
            Lo leerá quien la subió, sin saber quién lo escribió.
          </p>
          <div className="flex gap-2">
            <Button
              variante="peligro"
              disabled={pendiente || motivo.trim().length === 0}
              onClick={() =>
                startTransition(async () => {
                  const resultado = await votarEvidencia(item.habit_log_id, "no_valida", motivo);
                  setError(resultado.error ?? null);
                })
              }
            >
              Enviar el rechazo
            </Button>
            <Button variante="fantasma" onClick={() => setRechazando(false)}>
              Cancelar
            </Button>
          </div>
        </div>
      ) : (
        <div className="mt-4 flex flex-wrap gap-2">
          <Button
            disabled={pendiente}
            onClick={() =>
              startTransition(async () => {
                const resultado = await votarEvidencia(item.habit_log_id, "valida");
                setError(resultado.error ?? null);
              })
            }
          >
            La doy por válida
          </Button>
          <Button variante="secundario" onClick={() => setRechazando(true)}>
            No la veo
          </Button>
        </div>
      )}

      {error ? <p className="text-peligro mt-3 text-sm">{error}</p> : null}
    </li>
  );
}

function Evidencia({ item }: { item: EvidenciaAJuzgar }) {
  if (item.evidencia_texto) {
    return (
      <blockquote className="border-borde mt-3 border-l-2 pl-3 text-sm">
        {item.evidencia_texto}
      </blockquote>
    );
  }
  if (!item.evidencia_url) {
    return <p className="text-texto-suave mt-3 text-xs">Esta evidencia ya no está disponible.</p>;
  }
  if (item.tipo_evidencia === "video") {
    return (
      <video
        controls
        src={item.evidencia_url}
        className="border-borde rounded-caja mt-3 max-h-64 w-full border"
      />
    );
  }
  return (
    // eslint-disable-next-line @next/next/no-img-element -- URL firmada de vida corta.
    <img
      src={item.evidencia_url}
      alt="Evidencia que estás juzgando"
      className="border-borde rounded-caja mt-3 max-h-64 w-full border object-contain"
    />
  );
}
