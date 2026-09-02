"use server";

/**
 * Acciones sobre los hábitos.
 *
 * Ninguna reimplementa las reglas de la lista activa —el máximo de 5, el cooldown de 7
 * días, la fecha de efecto—: las aplica el backend y aquí solo se enseña lo que
 * responde. Duplicarlas en el cliente sería duplicar el sitio donde pueden divergir, y
 * la regla que importa es la que se ejecuta en el servidor.
 */

import { refresh } from "next/cache";
import { redirect } from "next/navigation";

import { ApiError, PREFIJO, apiFetch } from "@/lib/api";
import { getAccessToken } from "@/lib/session";
import type { Habit } from "@/lib/types";

export type EstadoHabito = {
  error?: string;
  exito?: string;
};

async function llamar<T>(path: string, opciones: Parameters<typeof apiFetch>[1] = {}) {
  return apiFetch<T>(path, { ...opciones, token: await getAccessToken() });
}

function comoError(error: unknown): EstadoHabito {
  if (error instanceof ApiError) return { error: error.message };
  throw error;
}

function diasSeleccionados(datos: FormData): number[] | null {
  const dias = datos.getAll("dias").map((d) => Number(d));
  return dias.length > 0 && dias.length < 7 ? dias.sort() : null;
}

export async function crearHabitoCustom(
  _previo: EstadoHabito,
  datos: FormData,
): Promise<EstadoHabito> {
  const dias = diasSeleccionados(datos);
  const metricaNombre = String(datos.get("metrica_nombre") ?? "").trim();
  const metricaUnidad = String(datos.get("metrica_unidad") ?? "").trim();
  const meta = String(datos.get("meta_metrica") ?? "").trim();

  const cuerpo = {
    nombre: String(datos.get("nombre") ?? "").trim(),
    descripcion: String(datos.get("descripcion") ?? "").trim() || null,
    criterio_exito: String(datos.get("criterio_exito") ?? "").trim(),
    tipo_evidencia: datos.get("tipo_evidencia"),
    dificultad: datos.get("dificultad"),
    frecuencia: dias ? "personalizado" : "diario",
    dias_programados: dias,
    metrica_nombre: metricaNombre || null,
    metrica_unidad: metricaUnidad || null,
    meta_metrica: meta || null,
    activar: datos.get("activar") !== "no",
  };

  try {
    await llamar<Habit>(`${PREFIJO}/habits`, { method: "POST", body: cuerpo });
  } catch (error) {
    return comoError(error);
  }
  redirect("/habitos");
}

export async function anadirDesdePlantilla(templateId: number): Promise<EstadoHabito> {
  try {
    await llamar<Habit>(`${PREFIJO}/habits/desde-plantilla`, {
      method: "POST",
      body: { template_id: templateId },
    });
  } catch (error) {
    return comoError(error);
  }
  refresh();
  return { exito: "Hábito añadido" };
}

export async function editarHabito(
  habitId: number,
  _previo: EstadoHabito,
  datos: FormData,
): Promise<EstadoHabito> {
  const dias = diasSeleccionados(datos);
  const cuerpo: Record<string, unknown> = {
    nombre: String(datos.get("nombre") ?? "").trim(),
    descripcion: String(datos.get("descripcion") ?? "").trim() || null,
    criterio_exito: String(datos.get("criterio_exito") ?? "").trim(),
    dificultad: datos.get("dificultad"),
    frecuencia: dias ? "personalizado" : "diario",
  };
  if (dias) cuerpo.dias_programados = dias;
  // La meta se manda solo si el hábito mide algo: en un hábito sin métrica el campo ni
  // siquiera aparece, y enviar `null` borraría la que la dificultad adaptativa acaba de
  // poner.
  const meta = String(datos.get("meta_metrica") ?? "").trim();
  if (datos.has("meta_metrica")) cuerpo.meta_metrica = meta || null;

  try {
    await llamar<Habit>(`${PREFIJO}/habits/${habitId}`, { method: "PATCH", body: cuerpo });
  } catch (error) {
    return comoError(error);
  }
  redirect("/habitos");
}

async function accionSimple(habitId: number, accion: string): Promise<EstadoHabito> {
  try {
    await llamar<Habit>(`${PREFIJO}/habits/${habitId}/${accion}`, { method: "POST" });
  } catch (error) {
    return comoError(error);
  }
  refresh();
  return {};
}

export async function activarHabito(habitId: number): Promise<EstadoHabito> {
  return accionSimple(habitId, "activar");
}

export async function desactivarHabito(habitId: number): Promise<EstadoHabito> {
  return accionSimple(habitId, "desactivar");
}

export async function archivarHabito(habitId: number): Promise<EstadoHabito> {
  return accionSimple(habitId, "archivar");
}

export async function desarchivarHabito(habitId: number): Promise<EstadoHabito> {
  return accionSimple(habitId, "desarchivar");
}
