"use server";

/**
 * Proponer un hábito para el catálogo, votarlo y —si eres quien modera— resolverlo.
 *
 * El voto es idempotente en el backend, así que aquí no hace falta protegerse del doble
 * toque: pulsar dos veces es haber votado una.
 */

import { refresh } from "next/cache";

import { ApiError, PREFIJO, apiFetch } from "@/lib/api";
import { getAccessToken } from "@/lib/session";
import type { Propuesta } from "@/lib/types";

export type EstadoPropuestaAccion = { error?: string; exito?: string };

async function llamar<T>(path: string, opciones: Parameters<typeof apiFetch>[1] = {}) {
  return apiFetch<T>(path, { ...opciones, token: await getAccessToken() });
}

function comoError(error: unknown): EstadoPropuestaAccion {
  if (error instanceof ApiError) return { error: error.message };
  throw error;
}

export async function proponerHabito(
  _previo: EstadoPropuestaAccion,
  datos: FormData,
): Promise<EstadoPropuestaAccion> {
  const metricaNombre = String(datos.get("metrica_nombre") ?? "").trim();
  const metricaUnidad = String(datos.get("metrica_unidad") ?? "").trim();
  const meta = String(datos.get("meta_metrica") ?? "").trim();

  try {
    await llamar<Propuesta>(`${PREFIJO}/propuestas`, {
      method: "POST",
      body: {
        nombre: String(datos.get("nombre") ?? "").trim(),
        descripcion: String(datos.get("descripcion") ?? "").trim(),
        categoria: datos.get("categoria"),
        criterio_exito: String(datos.get("criterio_exito") ?? "").trim(),
        tipo_evidencia: datos.get("tipo_evidencia"),
        dificultad: datos.get("dificultad"),
        metrica_nombre: metricaNombre || null,
        metrica_unidad: metricaUnidad || null,
        meta_metrica: meta || null,
      },
    });
  } catch (error) {
    return comoError(error);
  }
  refresh();
  return { exito: "Tu propuesta está en la cola. Te avisaremos cuando se decida." };
}

export async function votarPropuesta(id: number): Promise<EstadoPropuestaAccion> {
  try {
    await llamar(`${PREFIJO}/propuestas/${id}/voto`, { method: "POST" });
  } catch (error) {
    return comoError(error);
  }
  refresh();
  return {};
}

export async function quitarVotoPropuesta(id: number): Promise<EstadoPropuestaAccion> {
  try {
    await llamar(`${PREFIJO}/propuestas/${id}/voto`, { method: "DELETE" });
  } catch (error) {
    return comoError(error);
  }
  refresh();
  return {};
}

export async function retirarPropuesta(id: number): Promise<EstadoPropuestaAccion> {
  try {
    await llamar(`${PREFIJO}/propuestas/${id}`, { method: "DELETE" });
  } catch (error) {
    return comoError(error);
  }
  refresh();
  return {};
}

export async function aprobarPropuesta(id: number): Promise<EstadoPropuestaAccion> {
  try {
    await llamar(`${PREFIJO}/propuestas/${id}/aprobar`, { method: "POST" });
  } catch (error) {
    return comoError(error);
  }
  refresh();
  return { exito: "Ya está en el catálogo" };
}

export async function rechazarPropuesta(
  id: number,
  motivo: string,
): Promise<EstadoPropuestaAccion> {
  try {
    await llamar(`${PREFIJO}/propuestas/${id}/rechazar`, {
      method: "POST",
      body: { motivo },
    });
  } catch (error) {
    return comoError(error);
  }
  refresh();
  return {};
}
