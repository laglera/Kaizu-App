"use server";

/**
 * Crear tareas desde el panel (ADR-044).
 *
 * Una tarea es un hábito diario con lo mínimo: un nombre y cómo se demuestra. El resto de
 * campos que el backend admite —días concretos, métrica, dificultad— se quedan en sus
 * valores por defecto porque ya no hay pantalla donde pedirlos.
 *
 * Ninguna regla se reimplementa aquí: el tope de tareas sin evidencia y la fecha desde la
 * que cuenta las aplica el backend, y lo que responda es lo que se enseña.
 */

import { refresh } from "next/cache";

import { ApiError, PREFIJO, apiFetch } from "@/lib/api";
import { getAccessToken } from "@/lib/session";
import type { EvidenceType, Habit } from "@/lib/types";

export type EstadoHabito = {
  error?: string;
  exito?: string;
};

/**
 * El criterio de éxito que el backend exige, deducido de cómo se demuestra la tarea.
 * Pedirlo aparte en un formulario de dos campos era pedir que se escribiera lo mismo dos
 * veces: «leer» se demuestra con una nota sobre lo leído.
 */
const CRITERIO: Record<EvidenceType, string> = {
  checkbox: "Marcarla como hecha",
  texto: "Contar en una nota qué has hecho",
  foto: "Una foto que lo demuestre",
  video: "Un vídeo corto que lo demuestre",
};

export async function crearTarea(_previo: EstadoHabito, datos: FormData): Promise<EstadoHabito> {
  const nombre = String(datos.get("nombre") ?? "").trim();
  const tipo = String(datos.get("tipo_evidencia") ?? "") as EvidenceType;
  if (!(tipo in CRITERIO)) return { error: "Elige cómo vas a demostrarla" };

  try {
    await apiFetch<Habit>(`${PREFIJO}/habits`, {
      method: "POST",
      token: await getAccessToken(),
      body: { nombre, criterio_exito: CRITERIO[tipo], tipo_evidencia: tipo },
    });
  } catch (error) {
    if (error instanceof ApiError) return { error: error.message };
    throw error;
  }
  refresh();
  return { exito: `«${nombre}» empieza a contar mañana` };
}
