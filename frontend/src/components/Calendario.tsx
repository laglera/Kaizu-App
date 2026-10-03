"use client";

import { CaretLeftIcon, CaretRightIcon } from "@phosphor-icons/react";
import { useState } from "react";

import { CLASE_NIVEL } from "@/components/ResumenAnual";
import { fechaDia } from "@/lib/fechas";
import { type Historial, nivel, rejillaDelMes } from "@/lib/historial";

const CABECERA = ["L", "M", "X", "J", "V", "S", "D"];

/** Hasta dónde se puede ir: el año del resumen hacia atrás, un trimestre hacia delante. */
const MESES_ATRAS = 12;
const MESES_ADELANTE = 3;

/**
 * El mes, con cada día pintado según lo que se hizo (ADR-044).
 *
 * Es cliente por dos estados que no merecen un viaje al servidor: qué mes se mira y qué
 * día se ha tocado. El historial ya llega entero en la carga —el mismo del resumen
 * anual—, así que cambiar de mes es solo volver a pintar.
 *
 * Los días son botones: tocar uno dice debajo cómo fue. Con el color solo, "dos de tres"
 * y "uno de tres" se distinguen por un matiz de blanco, y eso no se puede pedir.
 */
export function Calendario({ historial, hoy }: { historial: Historial; hoy: string }) {
  const [anioHoy, mesHoy] = [Number(hoy.slice(0, 4)), Number(hoy.slice(5, 7)) - 1];
  const [desfase, setDesfase] = useState(0);
  const [elegido, setElegido] = useState(hoy);

  const visible = new Date(Date.UTC(anioHoy, mesHoy + desfase, 1));
  const anio = visible.getUTCFullYear();
  const mes = visible.getUTCMonth();
  const titulo = visible.toLocaleDateString("es-ES", {
    month: "long",
    year: "numeric",
    timeZone: "UTC",
  });

  return (
    <section aria-labelledby="titulo-calendario" className="cristal flex flex-col p-5 sm:p-6">
      <div className="flex items-center justify-between gap-4">
        <h2 id="titulo-calendario" className="first-letter:uppercase" aria-live="polite">
          {titulo}
        </h2>
        <div className="flex items-center gap-1">
          {desfase !== 0 ? (
            <button
              type="button"
              onClick={() => {
                setDesfase(0);
                setElegido(hoy);
              }}
              className="text-texto-suave hover:text-texto mr-2 text-sm"
            >
              Hoy
            </button>
          ) : null}
          <BotonMes
            etiqueta="Mes anterior"
            disabled={desfase <= -MESES_ATRAS}
            onClick={() => setDesfase((d) => d - 1)}
          >
            <CaretLeftIcon weight="bold" />
          </BotonMes>
          <BotonMes
            etiqueta="Mes siguiente"
            disabled={desfase >= MESES_ADELANTE}
            onClick={() => setDesfase((d) => d + 1)}
          >
            <CaretRightIcon weight="bold" />
          </BotonMes>
        </div>
      </div>

      <div className="mt-5 grid grid-cols-7 gap-1.5 sm:gap-2">
        {CABECERA.map((dia) => (
          <span
            key={dia}
            aria-hidden="true"
            className="text-texto-tenue pb-1 text-center text-xs font-medium"
          >
            {dia}
          </span>
        ))}

        {rejillaDelMes(anio, mes).map((fecha, i) =>
          fecha === null ? (
            <span key={`hueco-${i}`} />
          ) : (
            <Dia
              key={fecha}
              fecha={fecha}
              hoy={hoy}
              historial={historial}
              elegido={fecha === elegido}
              onElegir={() => setElegido(fecha)}
            />
          ),
        )}
      </div>

      <p className="text-texto-suave mt-5 text-sm" aria-live="polite">
        <span className="text-texto font-medium first-letter:uppercase">
          {fechaDia(elegido, { weekday: "long", day: "numeric", month: "long" })}
        </span>
        {" · "}
        {describir(elegido, hoy, historial)}
      </p>
    </section>
  );
}

function Dia({
  fecha,
  hoy,
  historial,
  elegido,
  onElegir,
}: {
  fecha: string;
  hoy: string;
  historial: Historial;
  elegido: boolean;
  onElegir: () => void;
}) {
  const futuro = fecha > hoy;
  const n = futuro ? null : nivel(historial[fecha]);
  // Sobre los dos blancos más densos el número blanco desaparece: ahí va oscuro.
  const oscuro = n === 3 || n === 4;

  return (
    <button
      type="button"
      onClick={onElegir}
      aria-pressed={elegido}
      aria-label={`${fechaDia(fecha)}: ${describir(fecha, hoy, historial)}`}
      className={`relative flex h-11 items-start justify-start rounded-xl p-1.5 text-left text-xs font-semibold transition-[background-color,transform] duration-150 active:scale-95 sm:h-14 sm:p-2 sm:text-sm ${
        n === null ? "bg-white/6 hover:bg-white/12" : CLASE_NIVEL[n]
      } ${oscuro ? "text-marca-contraste [text-shadow:none]" : ""} ${
        futuro ? "text-texto-tenue" : ""
      } ${fecha === hoy ? "ring-2 ring-white" : ""} ${
        elegido && fecha !== hoy ? "ring-1 ring-white/70" : ""
      }`}
    >
      {Number(fecha.slice(8, 10))}
    </button>
  );
}

function describir(fecha: string, hoy: string, historial: Historial): string {
  if (fecha > hoy) return "aún no ha llegado";
  const dia = historial[fecha];
  if (!dia || dia.programados === 0) return "sin tareas";
  if (dia.cumplidos >= dia.programados) return fecha === hoy ? "todo hecho" : "día completo";
  const resto = `${dia.cumplidos} de ${dia.programados} ${dia.programados === 1 ? "tarea" : "tareas"}`;
  return fecha === hoy ? `${resto}, de momento` : resto;
}

function BotonMes({
  etiqueta,
  disabled,
  onClick,
  children,
}: {
  etiqueta: string;
  disabled: boolean;
  onClick: () => void;
  children: React.ReactNode;
}) {
  return (
    <button
      type="button"
      aria-label={etiqueta}
      disabled={disabled}
      onClick={onClick}
      className="flex h-8 w-8 items-center justify-center rounded-full transition-colors hover:bg-white/15 disabled:opacity-35 disabled:hover:bg-transparent"
    >
      {children}
    </button>
  );
}
