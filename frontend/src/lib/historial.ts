/**
 * El historial de días que pintan el resumen anual y el calendario del panel (ADR-044).
 *
 * Todo trabaja con días locales en ISO (`2026-10-03`) leídos como UTC, por el mismo motivo
 * que `fechas.ts`: el día lo decide el backend en la zona del usuario, y aquí solo se
 * cuenta hacia delante y hacia atrás. Leídos en la zona del servidor, al oeste de
 * Greenwich se correrían un día.
 *
 * Las semanas empiezan en lunes, que es como se lee un calendario en España.
 */

import type { PuntoDiario, ResumenHoy, TareaAgendada } from "./types";

export type DiaHistorial = { programados: number; cumplidos: number };
export type Historial = Record<string, DiaHistorial>;

/**
 * Hasta dónde deja ir el calendario: el año del resumen hacia atrás, un trimestre hacia
 * delante. Viven aquí y no en el componente porque el servidor también las necesita, para
 * pedir la agenda de ese tramo, y una constante exportada desde un módulo `"use client"`
 * no llega al servidor como número sino como referencia de cliente.
 */
export const MESES_ATRAS = 12;
export const MESES_ADELANTE = 3;

/** 0 = tocaba y no se hizo nada; 4 = todo hecho. `null` = ese día no tocaba nada. */
export type Nivel = 0 | 1 | 2 | 3 | 4;

/**
 * Los días cerrados de la boleta más el de hoy, que aún no está cerrado, con las tareas
 * agendadas sumadas a cada día.
 *
 * Hoy sale de `/dia` y no de la serie: la serie solo tiene días cerrados, y un panel que
 * no se mueve al marcar una tarea parece roto.
 *
 * Las agendadas cuentan como el panel de hoy las cuenta, juntas con las de cada día
 * (ADR-048): con el juego fuera ya no hay puntuación que proteger, y un año que dice
 * «0 tareas hechas» al lado de un «2 de 7 hechas» parece roto. Solo hasta hoy: lo
 * agendado para la semana que viene aún no ha podido hacerse, y contarlo bajaría el
 * cumplimiento.
 */
export function construirHistorial(
  serie: PuntoDiario[],
  hoy: ResumenHoy,
  agenda: TareaAgendada[] = [],
): Historial {
  const historial: Historial = {};
  for (const punto of serie) {
    historial[punto.fecha] = { programados: punto.programados, cumplidos: punto.cumplidos };
  }
  historial[hoy.fecha] = { programados: hoy.programados, cumplidos: hoy.cumplidos };
  for (const tarea of agenda) {
    if (tarea.fecha > hoy.fecha) continue;
    const dia = (historial[tarea.fecha] ??= { programados: 0, cumplidos: 0 });
    dia.programados += 1;
    if (tarea.hecha) dia.cumplidos += 1;
  }
  return historial;
}

export function nivel(dia: DiaHistorial | undefined): Nivel | null {
  if (!dia || dia.programados === 0) return null;
  if (dia.cumplidos >= dia.programados) return 4;
  if (dia.cumplidos === 0) return 0;
  const proporcion = dia.cumplidos / dia.programados;
  return proporcion >= 2 / 3 ? 3 : proporcion >= 1 / 3 ? 2 : 1;
}

export function sumarDias(fecha: string, dias: number): string {
  const dia = leer(fecha);
  dia.setUTCDate(dia.getUTCDate() + dias);
  return escribir(dia);
}

/** 0 = lunes … 6 = domingo. */
export function diaDeLaSemana(fecha: string): number {
  return (leer(fecha).getUTCDay() + 6) % 7;
}

/**
 * Las columnas del resumen anual: `semanas` semanas de lunes a domingo, la última la que
 * contiene `hoy`. Los días posteriores a hoy van incluidos para que la última columna
 * tenga siete huecos; quien pinta decide cómo enseñarlos.
 */
export function semanasHasta(hoy: string, semanas = 53): string[][] {
  const lunesActual = sumarDias(hoy, -diaDeLaSemana(hoy));
  const primerLunes = sumarDias(lunesActual, -7 * (semanas - 1));
  return Array.from({ length: semanas }, (_, s) =>
    Array.from({ length: 7 }, (_, d) => sumarDias(primerLunes, s * 7 + d)),
  );
}

/**
 * La rejilla de un mes: huecos vacíos (`null`) hasta el lunes de la primera semana, y los
 * días del mes después. `mes` va de 0 a 11, como en `Date`.
 */
export function rejillaDelMes(anio: number, mes: number): (string | null)[] {
  const primero = escribir(new Date(Date.UTC(anio, mes, 1)));
  const dias = new Date(Date.UTC(anio, mes + 1, 0)).getUTCDate();
  return [
    ...Array<null>(diaDeLaSemana(primero)).fill(null),
    ...Array.from({ length: dias }, (_, i) => sumarDias(primero, i)),
  ];
}

/** Cuántos días del historial se completaron enteros. */
export function diasCompletos(historial: Historial): number {
  return Object.values(historial).filter((dia) => nivel(dia) === 4).length;
}

function leer(fecha: string): Date {
  return new Date(`${fecha.slice(0, 10)}T00:00:00Z`);
}

function escribir(dia: Date): string {
  return dia.toISOString().slice(0, 10);
}
