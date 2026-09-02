"use server";

/**
 * Aceptar o descartar un ajuste propuesto por el sistema (Fase 4, tarea 1).
 *
 * Dos acciones y ninguna para "generar": las propuestas las produce el worker una vez por
 * semana, y un botón de "revisar mis hábitos" convertiría la dificultad adaptativa en una
 * función que se pulsa hasta que dice lo que uno quiere oír.
 */

import { refresh } from "next/cache";

import { ApiError, PREFIJO, apiFetch } from "@/lib/api";
import { getAccessToken } from "@/lib/session";

export type EstadoSugerencia = { error?: string };

async function llamar(path: string): Promise<EstadoSugerencia> {
  try {
    await apiFetch(path, { method: "POST", token: await getAccessToken() });
  } catch (error) {
    if (error instanceof ApiError) return { error: error.message };
    throw error;
  }
  refresh();
  return {};
}

export async function aceptarSugerencia(id: number): Promise<EstadoSugerencia> {
  return llamar(`${PREFIJO}/sugerencias/${id}/aceptar`);
}

export async function descartarSugerencia(id: number): Promise<EstadoSugerencia> {
  return llamar(`${PREFIJO}/sugerencias/${id}/descartar`);
}
