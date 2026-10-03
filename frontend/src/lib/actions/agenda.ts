"use server";

/**
 * Agendar, tachar y quitar tareas sueltas de un día (ADR-045).
 *
 * Las reglas —no agendar en el pasado, no tachar lo que no ha llegado, el tope por día—
 * las aplica el backend con el día de juego de la persona. Aquí solo se enseña lo que
 * responde: el navegador no sabe qué «hoy» es el bueno a la 01:30.
 */

import { refresh } from "next/cache";

import { ApiError, PREFIJO, apiFetch } from "@/lib/api";
import { fechaDia } from "@/lib/fechas";
import { getAccessToken } from "@/lib/session";
import type { TareaAgendada } from "@/lib/types";

export type EstadoAgenda = { error?: string; exito?: string };

async function llamar<T>(path: string, opciones: Parameters<typeof apiFetch>[1] = {}) {
  return apiFetch<T>(path, { ...opciones, token: await getAccessToken() });
}

function comoError(error: unknown): EstadoAgenda {
  if (error instanceof ApiError) return { error: error.message };
  throw error;
}

export async function agendarTarea(
  fecha: string,
  esHoy: boolean,
  _previo: EstadoAgenda,
  datos: FormData,
): Promise<EstadoAgenda> {
  const texto = String(datos.get("nombre") ?? "").trim();
  try {
    await llamar<TareaAgendada>(`${PREFIJO}/agenda`, { method: "POST", body: { fecha, texto } });
  } catch (error) {
    return comoError(error);
  }
  refresh();
  return { exito: esHoy ? `«${texto}» está en hoy` : `«${texto}» agendada el ${fechaDia(fecha)}` };
}

export async function marcarTareaAgendada(id: number, hecha: boolean): Promise<EstadoAgenda> {
  try {
    await llamar<TareaAgendada>(`${PREFIJO}/agenda/${id}`, { method: "PATCH", body: { hecha } });
  } catch (error) {
    return comoError(error);
  }
  refresh();
  return {};
}

export async function quitarTareaAgendada(id: number): Promise<EstadoAgenda> {
  try {
    await llamar<void>(`${PREFIJO}/agenda/${id}`, { method: "DELETE" });
  } catch (error) {
    return comoError(error);
  }
  refresh();
  return {};
}
