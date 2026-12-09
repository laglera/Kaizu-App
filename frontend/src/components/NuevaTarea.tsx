"use client";

import { PlusIcon } from "@phosphor-icons/react";
import { useActionState, useRef, useState, useTransition } from "react";

import { Alert, Button, Input, Select } from "@/components/ui";
import { agendarTarea, type EstadoAgenda } from "@/lib/actions/agenda";
import { crearTarea } from "@/lib/actions/habits";
import { fechaDia } from "@/lib/fechas";

/**
 * Añadir una tarea al día que se está mirando (ADR-044, ADR-045).
 *
 * Un solo formulario para las dos clases de tarea, porque para quien escribe son lo
 * mismo y lo que cambia es cuándo toca. «Solo este día» la agenda en esa fecha; las
 * opciones de «cada día» crean una tarea diaria, que entra en el juego y pide su forma
 * de demostrarse. Esas solo se ofrecen mirando hoy: empiezan a contar mañana, y
 * ofrecerlas desde el jueves de la semana que viene haría creer que empiezan ese jueves.
 *
 * Plegado hasta que se pide, salvo que no haya ninguna tarea: entonces es lo único que
 * se puede hacer en la pantalla y esconderlo detrás de un botón sería hacer adivinar.
 *
 * De las diarias, «solo marcarla» se ofrece pero el backend deja una sola sin evidencia
 * (DECISIONS.md §2.4); si ya está cogida, lo dirá al intentarlo.
 *
 * Se envía desde `onSubmit` y no con `action={…}` en el `<form>`: con `action`, React vacía
 * el formulario al terminar haya ido bien o no, y un «solo puedes tener una sin evidencia»
 * se llevaba por delante el nombre escrito y lo elegido en «cuándo». Así se vacía solo
 * cuando la tarea se ha creado.
 */
export function NuevaTarea({
  fecha,
  esHoy,
  abiertaDeInicio,
  puedeSubirEvidencia,
}: {
  /** El día al que se añade, en ISO. */
  fecha: string;
  esHoy: boolean;
  abiertaDeInicio: boolean;
  puedeSubirEvidencia: boolean;
}) {
  const [abierta, setAbierta] = useState(abiertaDeInicio);
  const formulario = useRef<HTMLFormElement>(null);
  const [, startTransition] = useTransition();
  const [estado, accion, pendiente] = useActionState<EstadoAgenda, FormData>(
    async (previo, datos) => {
      const cuando = String(datos.get("cuando") ?? "dia");
      let resultado: EstadoAgenda;
      if (cuando === "dia") {
        resultado = await agendarTarea(fecha, esHoy, previo, datos);
      } else {
        // El resto de valores son la forma de demostrar la tarea diaria.
        datos.set("tipo_evidencia", cuando);
        resultado = await crearTarea(previo, datos);
      }
      if (resultado.exito) {
        formulario.current?.reset();
        if (!abiertaDeInicio) setAbierta(false);
      }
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
          className="border-borde-control text-texto-suave hover:border-marca hover:text-marca rounded-control flex min-h-11 w-full items-center justify-center gap-2 border border-dashed text-[0.9375rem] font-medium transition-colors"
        >
          <PlusIcon weight="bold" aria-hidden="true" />
          {esHoy ? "Añadir tarea" : "Agendar tarea"}
        </button>
      </div>
    );
  }

  return (
    <form
      ref={formulario}
      onSubmit={(evento) => {
        evento.preventDefault();
        const datos = new FormData(evento.currentTarget);
        startTransition(() => accion(datos));
      }}
      className="flex flex-col gap-2.5"
    >
      {estado.error ? <Alert tipo="error">{estado.error}</Alert> : null}
      {estado.exito ? <Alert tipo="exito">{estado.exito}</Alert> : null}

      <label htmlFor="nueva-tarea" className="sr-only">
        Nueva tarea
      </label>
      <Input
        id="nueva-tarea"
        name="nombre"
        placeholder={esHoy ? "Nueva tarea" : `Tarea para el ${fechaDia(fecha)}`}
        required
        minLength={3}
        maxLength={80}
        autoFocus={!abiertaDeInicio}
      />

      <label htmlFor="cuando" className="sr-only">
        Cuándo toca
      </label>
      <Select id="cuando" name="cuando" defaultValue="dia">
        <option value="dia">{esHoy ? "Solo hoy" : `Solo el ${fechaDia(fecha)}`}</option>
        {esHoy ? (
          <optgroup label="Cada día, desde mañana">
            <option value="checkbox">Cada día · solo marcarla</option>
            <option value="texto">Cada día · con una nota</option>
            <option value="foto" disabled={!puedeSubirEvidencia}>
              Cada día · con una foto
            </option>
            <option value="video" disabled={!puedeSubirEvidencia}>
              Cada día · con un vídeo
            </option>
          </optgroup>
        ) : null}
      </Select>

      <div className="flex items-center gap-3">
        <Button type="submit" variante="marca" disabled={pendiente}>
          {pendiente ? "Añadiendo…" : "Añadir"}
        </Button>
        {!abiertaDeInicio ? (
          <button
            type="button"
            onClick={() => setAbierta(false)}
            className="text-texto-suave hover:text-texto min-h-11 px-2 text-[0.9375rem]"
          >
            Cancelar
          </button>
        ) : null}
      </div>
    </form>
  );
}
