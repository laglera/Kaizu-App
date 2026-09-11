"use client";

import { useActionState, useState, useTransition } from "react";

import { SubmitButton } from "@/components/forms/SubmitButton";
import { Badge, Button, Card, Field, Input, Select } from "@/components/ui";
import {
  abandonarReto,
  aceptarReto,
  cancelarReto,
  crearReto,
  type EstadoReto,
} from "@/lib/actions/retos";
import type { Habit, Reto } from "@/lib/types";

function Enlace({ enlace }: { enlace: string }) {
  const [copiado, setCopiado] = useState(false);
  return (
    <div className="flex flex-col gap-2">
      <code className="border-borde bg-superficie-hundida rounded-control overflow-x-auto border px-3 py-2 text-xs">
        {enlace}
      </code>
      <div className="flex items-center gap-3">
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
        <p className="text-texto-suave text-xs">
          El reto empieza el día siguiente a que la otra persona lo acepte.
        </p>
      </div>
    </div>
  );
}

/** Crear el reto: título, con qué hábito compites tú y cuántos días. */
export function CrearReto({ habitos }: { habitos: Habit[] }) {
  const [estado, accion, pendiente] = useActionState<EstadoReto, FormData>(crearReto, {});

  if (estado.enlace) {
    return (
      <Card className="flex flex-col gap-4">
        <div>
          <h2>Reto listo</h2>
          <p className="text-texto-suave mt-1 text-sm">
            Mándaselo a quien quieras retar. Elegirá su propio hábito al aceptar.
          </p>
        </div>
        <Enlace enlace={estado.enlace} />
      </Card>
    );
  }

  if (habitos.length === 0) {
    return (
      <Card>
        <p className="text-sm">
          Para retar a alguien necesitas al menos un hábito activo con el que competir.
        </p>
      </Card>
    );
  }

  return (
    <Card>
      <h2>Reta a alguien</h2>
      <p className="text-texto-suave mt-1 text-sm">
        Un hábito, unos días y un rival. Cada uno compite con el suyo: gana quien más días cumpla.
      </p>
      <form action={accion} className="mt-4 flex flex-col gap-4">
        {estado.error ? <p className="text-peligro text-sm">{estado.error}</p> : null}
        <Field label="De qué va el reto" id="titulo">
          <Input id="titulo" name="titulo" required minLength={3} maxLength={60} />
        </Field>
        <Field label="Tu hábito" id="habito_id">
          <Select id="habito_id" name="habito_id" required>
            {habitos.map((habito) => (
              <option key={habito.id} value={habito.id}>
                {habito.nombre}
              </option>
            ))}
          </Select>
        </Field>
        <Field label="Días" id="dias" hint="Entre 3 y 30.">
          <Input id="dias" name="dias" type="number" min={3} max={30} defaultValue={7} required />
        </Field>
        <SubmitButton pending={pendiente}>Crear el reto</SubmitButton>
      </form>
    </Card>
  );
}

export function CancelarInvitacionReto() {
  const [pendiente, startTransition] = useTransition();
  return (
    <Button
      variante="fantasma"
      disabled={pendiente}
      onClick={() => startTransition(() => cancelarReto().then(() => undefined))}
    >
      Cancelar el reto que nadie ha aceptado
    </Button>
  );
}

/** El marcador: dos columnas, los días de cada uno y quién va por delante. */
export function Marcador({ reto }: { reto: Reto }) {
  const terminado = reto.estado === "terminado";
  const empate = terminado && reto.ganador_id === null;

  return (
    <Card className="flex flex-col gap-4">
      <header className="flex flex-wrap items-baseline justify-between gap-2">
        <h2>{reto.titulo}</h2>
        {terminado ? (
          <Badge tono={empate || reto.soy_el_ganador ? "marca" : "neutro"}>
            {empate ? "Empate" : reto.soy_el_ganador ? "Ganaste" : "Perdiste"}
          </Badge>
        ) : (
          <Badge>{reto.dias} días</Badge>
        )}
      </header>

      <div className="grid gap-3 sm:grid-cols-2">
        <Lado lado={reto.yo} etiqueta="Tú" total={reto.dias} />
        {reto.rival ? (
          <Lado
            lado={reto.rival}
            etiqueta={reto.rival.usuario.display_name ?? reto.rival.usuario.username}
            total={reto.dias}
          />
        ) : (
          <div className="border-borde rounded-caja border border-dashed p-4 text-sm">
            Esperando a que alguien acepte.
          </div>
        )}
      </div>

      {reto.inicio && reto.fin ? (
        <p className="text-texto-suave text-xs">
          Del {new Date(reto.inicio).toLocaleDateString("es-ES")} al{" "}
          {new Date(reto.fin).toLocaleDateString("es-ES")}
        </p>
      ) : null}

      {reto.estado === "activo" ? <Abandonar retoId={reto.id} /> : null}
    </Card>
  );
}

function Lado({
  lado,
  etiqueta,
  total,
}: {
  lado: { habito: string; dias_cumplidos: number };
  etiqueta: string;
  total: number;
}) {
  const porcentaje = Math.min(100, (lado.dias_cumplidos / total) * 100);
  return (
    <div className="border-borde rounded-caja border p-4">
      <p className="text-texto-suave text-xs">{etiqueta}</p>
      <p className="mt-0.5 truncate font-medium">{lado.habito}</p>
      <p className="mt-2 font-mono text-lg">
        {lado.dias_cumplidos}
        <span className="text-texto-suave text-sm"> / {total} días</span>
      </p>
      <div
        role="meter"
        aria-valuenow={lado.dias_cumplidos}
        aria-valuemin={0}
        aria-valuemax={total}
        aria-label={`Días cumplidos por ${etiqueta}`}
        className="border-borde rounded-pastilla mt-2 h-1.5 overflow-hidden border"
      >
        <div className="bg-marca rounded-pastilla h-full" style={{ width: `${porcentaje}%` }} />
      </div>
    </div>
  );
}

function Abandonar({ retoId }: { retoId: number }) {
  const [confirmando, setConfirmando] = useState(false);
  const [pendiente, startTransition] = useTransition();

  if (!confirmando) {
    return (
      <Button variante="fantasma" onClick={() => setConfirmando(true)}>
        Abandonar el reto
      </Button>
    );
  }

  return (
    <div className="flex flex-wrap items-center gap-3">
      <p className="text-sm">
        ¿Seguro? Abandonar cuenta como perder: si quedara en empate, sería la salida fácil de quien
        va por detrás.
      </p>
      <Button
        variante="peligro"
        disabled={pendiente}
        onClick={() => startTransition(() => abandonarReto(retoId).then(() => undefined))}
      >
        Sí, abandonar
      </Button>
      <Button variante="fantasma" onClick={() => setConfirmando(false)}>
        No
      </Button>
    </div>
  );
}

/** La pantalla que abre el enlace: elegir con qué hábito entras. */
export function AceptarReto({ codigo, habitos }: { codigo: string; habitos: Habit[] }) {
  const [habitoId, setHabitoId] = useState<number | null>(habitos[0]?.id ?? null);
  const [error, setError] = useState<string | null>(null);
  const [pendiente, startTransition] = useTransition();

  if (habitos.length === 0) {
    return (
      <p className="text-sm">
        Para entrar en el reto necesitas al menos un hábito activo con el que competir.
      </p>
    );
  }

  return (
    <div className="flex flex-col gap-3">
      <Field label="Con qué hábito compites" id="habito">
        <Select
          id="habito"
          value={habitoId ?? ""}
          onChange={(e) => setHabitoId(Number(e.target.value))}
        >
          {habitos.map((habito) => (
            <option key={habito.id} value={habito.id}>
              {habito.nombre}
            </option>
          ))}
        </Select>
      </Field>
      <div className="flex flex-wrap gap-3">
        <Button
          disabled={pendiente || habitoId === null}
          onClick={() =>
            startTransition(async () => {
              if (habitoId === null) return;
              const resultado = await aceptarReto(codigo, habitoId);
              if (resultado?.error) setError(resultado.error);
            })
          }
        >
          {pendiente ? "Entrando…" : "Aceptar el reto"}
        </Button>
      </div>
      {error ? <p className="text-peligro text-sm">{error}</p> : null}
    </div>
  );
}
