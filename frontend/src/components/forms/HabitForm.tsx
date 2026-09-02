"use client";

import Link from "next/link";
import { useActionState, useState } from "react";

import { SubmitButton } from "@/components/forms/SubmitButton";
import { Alert, Card, Field, Input, Select, Textarea } from "@/components/ui";
import { crearHabitoCustom, editarHabito, type EstadoHabito } from "@/lib/actions/habits";
import { DIAS, DIFICULTADES, EVIDENCIAS, type Habit } from "@/lib/types";

const NOMBRES_DIAS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"];

/**
 * Alta y edición de un hábito custom.
 *
 * El mismo formulario para los dos casos porque los campos son idénticos; lo que cambia
 * es la acción y qué se puede tocar. En edición no aparece "activar": entrar y salir de
 * la lista activa tiene cooldown y fecha de efecto, y se hace desde la propia tarjeta.
 */
export function HabitForm({
  habit,
  puedeSinEvidencia = false,
}: {
  habit?: Habit;
  /** Si le queda plaza para el único hábito sin evidencia que se permite (ADR-028). */
  puedeSinEvidencia?: boolean;
}) {
  const esEdicion = habit !== undefined;
  const accionInicial = esEdicion ? editarHabito.bind(null, habit.id) : crearHabitoCustom;

  const [estado, accion, pending] = useActionState<EstadoHabito, FormData>(accionInicial, {});
  const [todosLosDias, setTodosLosDias] = useState(
    habit ? habit.dias_programados.length === 7 : true,
  );

  return (
    <Card>
      <form action={accion} className="flex flex-col gap-5">
        {estado.error ? <Alert tipo="error">{estado.error}</Alert> : null}

        <Field label="Nombre" id="nombre">
          <Input
            id="nombre"
            name="nombre"
            defaultValue={habit?.nombre}
            minLength={3}
            maxLength={80}
            required
            autoFocus={!esEdicion}
          />
        </Field>

        <Field
          label="¿Cuándo cuenta como hecho?"
          id="criterio_exito"
          hint="Concreto y comprobable. 'Correr 30 minutos' se puede demostrar; 'hacer más deporte' no."
        >
          <Input
            id="criterio_exito"
            name="criterio_exito"
            defaultValue={habit?.criterio_exito}
            minLength={3}
            maxLength={200}
            required
          />
        </Field>

        <Field label="Descripción" id="descripcion" hint="Opcional.">
          <Textarea
            id="descripcion"
            name="descripcion"
            defaultValue={habit?.descripcion ?? ""}
            maxLength={280}
            rows={2}
          />
        </Field>

        <div className="grid gap-5 sm:grid-cols-2">
          {!esEdicion ? (
            <Field
              label="Tipo de evidencia"
              id="tipo_evidencia"
              hint={
                puedeSinEvidencia
                  ? "Lo que subirás cada día. «Sin evidencia» es para lo que no se puede fotografiar: da la mitad de XP y solo puedes tener uno."
                  : "Lo que subirás cada día para demostrarlo."
              }
            >
              <Select id="tipo_evidencia" name="tipo_evidencia" defaultValue="foto">
                {(["foto", "video", "texto"] as const).map((tipo) => (
                  <option key={tipo} value={tipo}>
                    {EVIDENCIAS[tipo]}
                  </option>
                ))}
                {/* La válvula para lo que no se puede fotografiar sin montar un teatro
                    —"no fumar", "no picar entre horas"—. Solo cabe uno y da la mitad de
                    XP, y las dos cosas se dicen antes de elegir, no después. */}
                {puedeSinEvidencia ? (
                  <option value="checkbox">Sin evidencia (la mitad de XP)</option>
                ) : null}
              </Select>
            </Field>
          ) : null}

          <Field
            label="Dificultad"
            id="dificultad"
            hint="Multiplica el XP que te dará: ×1, ×1,5 o ×2."
          >
            <Select id="dificultad" name="dificultad" defaultValue={habit?.dificultad ?? "medio"}>
              {(["facil", "medio", "dificil"] as const).map((nivel) => (
                <option key={nivel} value={nivel}>
                  {DIFICULTADES[nivel]}
                </option>
              ))}
            </Select>
          </Field>
        </div>

        {!esEdicion ? (
          <div className="grid gap-5 sm:grid-cols-3">
            <Field label="Métrica" id="metrica_nombre" hint="Opcional: 'Tiempo', 'Páginas'…">
              <Input id="metrica_nombre" name="metrica_nombre" maxLength={40} />
            </Field>
            <Field label="Unidad" id="metrica_unidad" hint="'minutos', 'páginas'…">
              <Input id="metrica_unidad" name="metrica_unidad" maxLength={20} />
            </Field>
            <Field label="Objetivo" id="meta_metrica" hint="La cifra a la que apuntas: 30.">
              <Input id="meta_metrica" name="meta_metrica" type="number" min="1" step="any" />
            </Field>
          </div>
        ) : null}

        {/* En edición el objetivo sí se toca, y la métrica no: cambiar qué se mide a mitad
            de camino rompería la boleta, pero mover la cifra a la que se apunta es
            exactamente lo que hace la dificultad adaptativa. */}
        {esEdicion && habit.metrica_nombre ? (
          <Field
            label={`Objetivo (${habit.metrica_unidad ?? habit.metrica_nombre})`}
            id="meta_metrica"
            hint="Opcional. Déjalo vacío si prefieres medir sin perseguir una cifra."
          >
            <Input
              id="meta_metrica"
              name="meta_metrica"
              type="number"
              min="1"
              step="any"
              defaultValue={habit.meta_metrica ?? ""}
            />
          </Field>
        ) : null}

        <fieldset>
          <legend className="text-sm font-medium">¿Qué días?</legend>
          <label className="mt-2 flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={todosLosDias}
              onChange={(evento) => setTodosLosDias(evento.target.checked)}
            />
            Todos los días
          </label>

          {!todosLosDias ? (
            <div className="mt-3 flex flex-wrap gap-2">
              {DIAS.map((inicial, indice) => (
                <label
                  key={indice}
                  className="border-borde has-checked:border-marca has-checked:bg-marca-suave rounded-pastilla flex cursor-pointer items-center gap-1.5 border px-3 py-1.5 text-sm"
                  title={NOMBRES_DIAS[indice]}
                >
                  <input
                    type="checkbox"
                    name="dias"
                    value={indice}
                    defaultChecked={habit?.dias_programados.includes(indice) ?? true}
                  />
                  <span aria-hidden>{inicial}</span>
                  <span className="sr-only">{NOMBRES_DIAS[indice]}</span>
                </label>
              ))}
            </div>
          ) : null}
          <p className="text-texto-suave mt-2 text-xs">
            Los días que no elijas no cuentan como fallo.
          </p>
        </fieldset>

        <div className="flex items-center gap-3">
          <SubmitButton pending={pending}>
            {esEdicion ? "Guardar cambios" : "Crear hábito"}
          </SubmitButton>
          <Link href="/habitos" className="text-texto-suave hover:text-texto text-sm">
            Cancelar
          </Link>
        </div>

        {!esEdicion ? (
          <p className="text-texto-suave text-xs">
            El hábito entra en tu lista activa y empieza a contar mañana. Después habrá que esperar
            unos días para poder sacarlo.
          </p>
        ) : null}
      </form>
    </Card>
  );
}
