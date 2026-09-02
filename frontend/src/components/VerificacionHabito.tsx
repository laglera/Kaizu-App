"use client";

import { useActionState, useState, useTransition } from "react";

import { SubmitButton } from "@/components/forms/SubmitButton";
import { Alert, Button, Card, Field, Input, Select } from "@/components/ui";
import {
  quitarVerificacion,
  verificarHabito,
  type EstadoIntegracion,
} from "@/lib/actions/integraciones";
import { DEPORTES, type Habit } from "@/lib/types";

/**
 * Configura que un hábito se dé por hecho con una actividad importada.
 *
 * Vive en la pantalla de edición del hábito y no en la de conexiones a propósito: la
 * pregunta que responde —"¿qué tiene que pasar para que este hábito cuente?"— es sobre el
 * hábito, no sobre Strava. En la de conexiones se decide qué servicio se conecta; aquí,
 * qué significa haberlo hecho.
 */
export function VerificacionHabito({ habit, conectado }: { habit: Habit; conectado: boolean }) {
  const [estado, accion, pending] = useActionState<EstadoIntegracion, FormData>(
    verificarHabito.bind(null, habit.id),
    {},
  );
  const [error, setError] = useState<string | null>(null);
  const [quitando, startTransition] = useTransition();

  const activa = habit.verificacion_fuente !== null;

  if (!conectado && !activa) {
    return (
      <Card>
        <h2>Darlo por hecho solo</h2>
        <p className="text-texto-suave mt-2 max-w-prose text-sm">
          Si conectas Strava, este hábito puede marcarse solo cuando registres una actividad que
          cumpla lo que pidas. La evidencia la pone Strava, no tú.
        </p>
      </Card>
    );
  }

  return (
    <Card>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2>Darlo por hecho solo</h2>
          <p className="text-texto-suave mt-2 max-w-prose text-sm">
            Cuando importemos una actividad que cumpla esto, marcaremos el hábito y te avisaremos.
            Si lo registras tú antes, manda el tuyo.
          </p>
        </div>
        {activa ? (
          <Button
            variante="secundario"
            disabled={quitando}
            onClick={() => {
              setError(null);
              startTransition(async () => {
                const resultado = await quitarVerificacion(habit.id);
                if (resultado.error) setError(resultado.error);
              });
            }}
          >
            Dejar de verificarlo
          </Button>
        ) : null}
      </div>

      <form action={accion} className="mt-4 flex flex-col gap-4">
        {estado.error ? <Alert tipo="error">{estado.error}</Alert> : null}
        {estado.mensaje ? <Alert tipo="exito">{estado.mensaje}</Alert> : null}
        {error ? <Alert tipo="error">{error}</Alert> : null}

        <div className="grid gap-4 sm:grid-cols-3">
          <Field label="Deporte" id="deporte" hint="Vacío = cualquiera.">
            <Select id="deporte" name="deporte" defaultValue={habit.verificacion_deporte ?? ""}>
              <option value="">Cualquiera</option>
              {Object.entries(DEPORTES).map(([clave, nombre]) => (
                <option key={clave} value={clave}>
                  {nombre}
                </option>
              ))}
            </Select>
          </Field>

          <Field label="Qué se mide" id="metrica" hint="Duración o distancia.">
            <Select
              id="metrica"
              name="metrica"
              defaultValue={habit.verificacion_metrica ?? "duracion"}
            >
              <option value="duracion">Minutos en movimiento</option>
              <option value="distancia">Kilómetros</option>
            </Select>
          </Field>

          <Field label="Mínimo" id="minimo" hint="30 minutos, 5 km…">
            <Input
              id="minimo"
              name="minimo"
              type="number"
              min="1"
              step="any"
              defaultValue={habit.verificacion_minimo ?? ""}
              required
            />
          </Field>
        </div>

        <div>
          <SubmitButton pending={pending}>
            {activa ? "Guardar la condición" : "Verificarlo con Strava"}
          </SubmitButton>
        </div>
      </form>
    </Card>
  );
}
