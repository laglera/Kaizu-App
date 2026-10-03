"use client";

import { PlusIcon } from "@phosphor-icons/react";
import { useActionState, useState } from "react";

import { Alert, Button, Input, Select } from "@/components/ui";
import { crearTarea, type EstadoHabito } from "@/lib/actions/habits";

/**
 * Añadir una tarea sin salir del panel (ADR-044): un nombre y cómo se demuestra.
 *
 * Plegado hasta que se pide, salvo que no haya ninguna tarea: entonces es lo único que
 * se puede hacer en la pantalla y esconderlo detrás de un botón sería hacer adivinar.
 *
 * «Solo marcarla» viene elegida si queda hueco para ella. El backend deja una sola tarea
 * sin evidencia (DECISIONS.md §2.4); si ya está cogido, la opción se ofrece pero no por
 * defecto, para que el primer intento no acabe en un error.
 */
export function NuevaTarea({
  abiertaDeInicio,
  sinEvidenciaLibre,
  puedeSubirEvidencia,
}: {
  abiertaDeInicio: boolean;
  sinEvidenciaLibre: boolean;
  puedeSubirEvidencia: boolean;
}) {
  const [abierta, setAbierta] = useState(abiertaDeInicio);
  const [estado, accion, pendiente] = useActionState<EstadoHabito, FormData>(
    async (previo, datos) => {
      const resultado = await crearTarea(previo, datos);
      if (resultado.exito && !abiertaDeInicio) setAbierta(false);
      return resultado;
    },
    {},
  );

  if (!abierta) {
    return (
      <div className="flex flex-col gap-2">
        {estado.exito ? <Alert tipo="exito">{estado.exito}</Alert> : null}
        <button
          type="button"
          onClick={() => setAbierta(true)}
          className="text-texto-suave hover:text-texto flex items-center gap-2 self-start text-sm font-medium transition-colors"
        >
          <PlusIcon weight="bold" aria-hidden="true" />
          Añadir tarea
        </button>
      </div>
    );
  }

  return (
    <form action={accion} className="flex flex-col gap-2.5">
      {estado.error ? <Alert tipo="error">{estado.error}</Alert> : null}
      {estado.exito ? <Alert tipo="exito">{estado.exito}</Alert> : null}

      <label htmlFor="nueva-tarea" className="sr-only">
        Nueva tarea
      </label>
      <Input
        id="nueva-tarea"
        name="nombre"
        placeholder="Nueva tarea"
        required
        minLength={3}
        maxLength={80}
        autoFocus={!abiertaDeInicio}
      />

      <label htmlFor="como-se-demuestra" className="sr-only">
        Cómo se demuestra
      </label>
      <Select
        id="como-se-demuestra"
        name="tipo_evidencia"
        defaultValue={sinEvidenciaLibre ? "checkbox" : "texto"}
      >
        <option value="checkbox">Solo marcarla</option>
        <option value="texto">Con una nota</option>
        <option value="foto" disabled={!puedeSubirEvidencia}>
          Con una foto
        </option>
        <option value="video" disabled={!puedeSubirEvidencia}>
          Con un vídeo
        </option>
      </Select>

      <div className="flex items-center gap-3">
        <Button type="submit" disabled={pendiente}>
          {pendiente ? "Añadiendo…" : "Añadir"}
        </Button>
        {!abiertaDeInicio ? (
          <button
            type="button"
            onClick={() => setAbierta(false)}
            className="text-texto-suave hover:text-texto text-sm"
          >
            Cancelar
          </button>
        ) : null}
      </div>
    </form>
  );
}
