"use client";

import { useState, useTransition } from "react";

import { Badge, Button, ButtonLink } from "@/components/ui";
import {
  activarHabito,
  archivarHabito,
  desactivarHabito,
  desarchivarHabito,
} from "@/lib/actions/habits";
import { fechaDia } from "@/lib/fechas";
import { DIAS, DIFICULTADES, EVIDENCIAS, type Habit } from "@/lib/types";

/**
 * Un hábito con sus acciones.
 *
 * El cooldown se lee de `cooldown_hasta`, que calcula el backend: el botón aparece
 * deshabilitado con la fecha en lugar de dejar que el usuario lo pulse y reciba un
 * error. La regla la sigue aplicando el servidor —esto solo evita el paso en falso—.
 */
export function HabitCard({ habit, puedeActivarMas }: { habit: Habit; puedeActivarMas: boolean }) {
  const [error, setError] = useState<string | null>(null);
  const [pending, startTransition] = useTransition();

  const bloqueadoHasta = habit.cooldown_hasta ? new Date(habit.cooldown_hasta) : null;
  const enCooldown = bloqueadoHasta !== null && bloqueadoHasta > new Date();

  function ejecutar(accion: (id: number) => Promise<{ error?: string }>) {
    setError(null);
    startTransition(async () => {
      const resultado = await accion(habit.id);
      if (resultado?.error) setError(resultado.error);
    });
  }

  const todosLosDias = habit.dias_programados.length === 7;

  return (
    <li className="bg-superficie border-borde rounded-caja border p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <h3>{habit.nombre}</h3>
            {habit.activo ? <Badge tono="marca">Activo</Badge> : null}
            {habit.verificacion_fuente ? <Badge>Se verifica solo</Badge> : null}
            {/* No se esconde: quien lo ve en el clan tiene que saber que ese día se marcó
                sin prueba, y quien lo tiene, que vale la mitad. */}
            {habit.tipo_evidencia === "checkbox" ? <Badge tono="aviso">Sin prueba</Badge> : null}
            {habit.archivado ? <Badge>Archivado</Badge> : null}
          </div>
          <p className="text-texto-suave mt-1 text-sm">{habit.criterio_exito}</p>
        </div>

        <div className="flex shrink-0 items-center gap-2">
          {!habit.archivado ? (
            <ButtonLink href={`/habitos/${habit.id}/editar`} variante="secundario">
              Editar
            </ButtonLink>
          ) : null}

          {habit.archivado ? (
            <Button
              variante="secundario"
              disabled={pending}
              onClick={() => ejecutar(desarchivarHabito)}
            >
              Recuperar
            </Button>
          ) : habit.activo ? (
            <Button
              variante="secundario"
              disabled={pending || enCooldown}
              title={enCooldown ? tituloCooldown(bloqueadoHasta) : undefined}
              onClick={() => ejecutar(desactivarHabito)}
            >
              Desactivar
            </Button>
          ) : (
            <>
              <Button
                disabled={pending || enCooldown || !puedeActivarMas}
                title={
                  enCooldown
                    ? tituloCooldown(bloqueadoHasta)
                    : !puedeActivarMas
                      ? "Ya tienes el máximo de hábitos activos"
                      : undefined
                }
                onClick={() => ejecutar(activarHabito)}
              >
                Activar
              </Button>
              <Button
                variante="fantasma"
                disabled={pending}
                onClick={() => ejecutar(archivarHabito)}
              >
                Archivar
              </Button>
            </>
          )}
        </div>
      </div>

      <dl className="text-texto-suave mt-4 flex flex-wrap gap-x-6 gap-y-1 text-xs">
        <Dato etiqueta="Evidencia" valor={EVIDENCIAS[habit.tipo_evidencia]} />
        <Dato etiqueta="Dificultad" valor={DIFICULTADES[habit.dificultad]} />
        <Dato
          etiqueta="Días"
          valor={
            todosLosDias
              ? "Todos"
              : habit.dias_programados.map((d) => DIAS[d]).join(", ") || "Ninguno"
          }
        />
        {habit.metrica_nombre ? <Dato etiqueta="Mide" valor={describirMetrica(habit)} /> : null}
        {habit.meta_metrica ? (
          <Dato
            etiqueta="Objetivo"
            valor={`${Number(habit.meta_metrica).toLocaleString("es-ES")} ${habit.metrica_unidad ?? ""}`.trim()}
          />
        ) : null}
        {habit.activo && habit.activo_desde ? (
          <Dato etiqueta="Cuenta desde" valor={fechaDia(habit.activo_desde)} />
        ) : null}
        {!habit.activo && habit.inactivo_desde ? (
          <Dato etiqueta="Deja de contar" valor={fechaDia(habit.inactivo_desde)} />
        ) : null}
      </dl>

      {enCooldown ? (
        <p className="text-texto-suave mt-3 text-xs">
          Se puede activar o desactivar a partir del {formatearFecha(bloqueadoHasta.toISOString())}.
        </p>
      ) : null}

      {error ? <p className="text-peligro mt-3 text-sm">{error}</p> : null}
    </li>
  );
}

function Dato({ etiqueta, valor }: { etiqueta: string; valor: string }) {
  return (
    <div className="flex gap-1.5">
      <dt>{etiqueta}:</dt>
      <dd className="text-texto">{valor}</dd>
    </div>
  );
}

/**
 * "Páginas (páginas)" es ruido; "Tiempo corriendo (minutos)" no. Se colapsa cuando el
 * nombre de la métrica y su unidad dicen lo mismo.
 */
function describirMetrica(habit: Habit): string {
  const nombre = habit.metrica_nombre ?? "";
  const unidad = habit.metrica_unidad ?? "";
  if (!unidad || nombre.toLowerCase() === unidad.toLowerCase()) return nombre || unidad;
  return `${nombre} (${unidad})`;
}

function tituloCooldown(hasta: Date | null): string {
  return hasta ? `Disponible el ${formatearFecha(hasta.toISOString())}` : "";
}

function formatearFecha(iso: string): string {
  return new Date(iso).toLocaleDateString("es-ES", {
    day: "numeric",
    month: "long",
  });
}
