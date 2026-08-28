"use server";

/**
 * Registrar y deshacer el hábito del día.
 *
 * El fichero viaja del navegador al servidor de Next y de ahí a la API. No se sube
 * directo al bucket desde el navegador, y es deliberado: subir directo obligaría a
 * entregarle al cliente una URL firmada de escritura, y sobre todo dejaría la foto fuera
 * del alcance del servidor justo en el momento en que hay que calcular su huella
 * perceptual y pasarla por el filtro de contenido (DECISIONS.md §4.4 y §6.3).
 *
 * **La fecha no se envía nunca.** La pone el backend desde la zona horaria del usuario.
 */

import { refresh } from "next/cache";

import { ApiError, PREFIJO, apiFetch } from "@/lib/api";
import { getAccessToken } from "@/lib/session";
import type { HabitLog } from "@/lib/types";

export type EstadoRegistro = {
  error?: string;
  /** Código estable del backend: la interfaz ramifica por él, no por el texto. */
  codigo?: string;
  xp?: number;
  enRevision?: boolean;
};

async function llamar<T>(path: string, opciones: Parameters<typeof apiFetch>[1] = {}) {
  return apiFetch<T>(path, { ...opciones, token: await getAccessToken() });
}

function comoError(error: unknown): EstadoRegistro {
  if (error instanceof ApiError) return { error: error.message, codigo: error.code };
  throw error;
}

export async function completarHabito(
  habitId: number,
  _previo: EstadoRegistro,
  datos: FormData,
): Promise<EstadoRegistro> {
  // Se reconstruye el FormData en lugar de reenviar el que llega: el formulario trae
  // campos vacíos que el backend interpretaría como valores, y un `_previo` de React que
  // no le incumbe.
  const cuerpo = new FormData();
  const archivo = datos.get("file");
  if (archivo instanceof File && archivo.size > 0) cuerpo.append("file", archivo);

  for (const campo of ["texto", "valor_metrica", "nota"]) {
    const valor = String(datos.get(campo) ?? "").trim();
    if (valor) cuerpo.append(campo, valor);
  }

  let log: HabitLog;
  try {
    log = await llamar<HabitLog>(`${PREFIJO}/habits/${habitId}/completar`, {
      method: "POST",
      formData: cuerpo,
    });
  } catch (error) {
    return comoError(error);
  }

  refresh();
  return { xp: log.xp_otorgado, enRevision: log.estado === "en_revision" };
}

export async function deshacerRegistro(logId: number): Promise<EstadoRegistro> {
  try {
    await llamar<void>(`${PREFIJO}/habit-logs/${logId}`, { method: "DELETE" });
  } catch (error) {
    return comoError(error);
  }
  refresh();
  return {};
}

export async function reportarEvidencia(
  logId: number,
  motivo: string,
  comentario: string | null,
): Promise<EstadoRegistro> {
  try {
    await llamar(`${PREFIJO}/habit-logs/${logId}/reportar`, {
      method: "POST",
      body: { motivo, comentario },
    });
  } catch (error) {
    return comoError(error);
  }
  refresh();
  return {};
}
