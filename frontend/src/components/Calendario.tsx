"use client";

import { CaretLeftIcon, CaretRightIcon } from "@phosphor-icons/react";
import { CLASE_NIVEL } from "@/components/ResumenAnual";
import { fechaDia } from "@/lib/fechas";
import { type Historial, MESES_ADELANTE, MESES_ATRAS, nivel, rejillaDelMes } from "@/lib/historial";

const CABECERA = ["L", "M", "X", "J", "V", "S", "D"];

/** Cuántas tareas agendadas tiene cada día, para marcarlo en la rejilla. */
export type AgendaPorDia = Record<string, number>;

/**
 * El mes, con cada día pintado según lo que se hizo (ADR-044).
 *
 * Es controlado: qué día está elegido y qué mes se mira los lleva `PanelDia`, porque el
 * día elegido es también el que enseña el panel de al lado (ADR-045). El historial y la
 * agenda llegan enteros en la carga, así que cambiar de mes es solo volver a pintar.
 *
 * Los días son botones: tocar uno lo abre en el panel de al lado, con lo que se hizo y lo
 * que hay agendado. Los que tienen algo agendado llevan un punto.
 */
export function Calendario({
  historial,
  agenda,
  hoy,
  elegido,
  desfase,
  onElegir,
  onDesfase,
}: {
  historial: Historial;
  agenda: AgendaPorDia;
  hoy: string;
  elegido: string;
  /** Meses de distancia entre el que se mira y el de hoy. */
  desfase: number;
  onElegir: (fecha: string) => void;
  onDesfase: (desfase: number) => void;
}) {
  const [anioHoy, mesHoy] = [Number(hoy.slice(0, 4)), Number(hoy.slice(5, 7)) - 1];

  const visible = new Date(Date.UTC(anioHoy, mesHoy + desfase, 1));
  const anio = visible.getUTCFullYear();
  const mes = visible.getUTCMonth();
  const titulo = visible.toLocaleDateString("es-ES", {
    month: "long",
    year: "numeric",
    timeZone: "UTC",
  });

  return (
    <section aria-labelledby="titulo-calendario" className="tarjeta flex flex-col p-6 sm:p-7">
      <div className="flex items-center justify-between gap-4">
        <h2 id="titulo-calendario" className="first-letter:uppercase" aria-live="polite">
          {titulo}
        </h2>
        <div className="flex items-center gap-1">
          {desfase !== 0 ? (
            <button
              type="button"
              onClick={() => {
                onDesfase(0);
                onElegir(hoy);
              }}
              className="text-marca hover:text-marca-fuerte mr-2 min-h-11 px-1 text-sm font-medium"
            >
              Hoy
            </button>
          ) : null}
          <BotonMes
            etiqueta="Mes anterior"
            disabled={desfase <= -MESES_ATRAS}
            onClick={() => onDesfase(desfase - 1)}
          >
            <CaretLeftIcon weight="bold" />
          </BotonMes>
          <BotonMes
            etiqueta="Mes siguiente"
            disabled={desfase >= MESES_ADELANTE}
            onClick={() => onDesfase(desfase + 1)}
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
              agendadas={agenda[fecha] ?? 0}
              elegido={fecha === elegido}
              onElegir={() => onElegir(fecha)}
            />
          ),
        )}
      </div>
    </section>
  );
}

function Dia({
  fecha,
  hoy,
  historial,
  agendadas,
  elegido,
  onElegir,
}: {
  fecha: string;
  hoy: string;
  historial: Historial;
  agendadas: number;
  elegido: boolean;
  onElegir: () => void;
}) {
  const futuro = fecha > hoy;
  const n = futuro ? null : nivel(historial[fecha]);
  // Sobre los dos índigos más densos el número en tinta no se lee: ahí va en blanco.
  const claro = n === 3 || n === 4;

  return (
    <button
      type="button"
      onClick={onElegir}
      aria-pressed={elegido}
      aria-label={`${fechaDia(fecha)}: ${describir(fecha, hoy, historial)}${
        agendadas > 0 ? `, ${agendadas} ${agendadas === 1 ? "agendada" : "agendadas"}` : ""
      }`}
      className={`relative flex h-11 items-start justify-start rounded-xl p-1.5 text-left font-mono text-xs font-medium transition-[background-color,transform] duration-150 active:scale-95 sm:h-14 sm:p-2.5 sm:text-sm ${
        futuro
          ? "border-borde text-texto-tenue hover:bg-superficie-hundida border"
          : n === null
            ? "bg-superficie-hundida hover:bg-nivel-0"
            : CLASE_NIVEL[n]
      } ${claro ? "text-marca-contraste" : ""} ${
        fecha === hoy ? "ring-texto ring-offset-superficie ring-2 ring-offset-2" : ""
      } ${elegido && fecha !== hoy ? "ring-marca ring-2" : ""}`}
    >
      {Number(fecha.slice(8, 10))}
      {/* `bg-current`: el punto toma el color del número, así se ve igual sobre el día
          vacío que sobre el índigo del día completo. */}
      {agendadas > 0 ? (
        <span
          aria-hidden="true"
          className="absolute right-1.5 bottom-1.5 h-1.5 w-1.5 rounded-full bg-current sm:right-2 sm:bottom-2"
        />
      ) : null}
    </button>
  );
}

export function describir(fecha: string, hoy: string, historial: Historial): string {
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
      className="border-borde hover:bg-superficie-hundida rounded-control flex h-11 w-11 items-center justify-center border transition-colors disabled:opacity-35 disabled:hover:bg-transparent"
    >
      {children}
    </button>
  );
}
