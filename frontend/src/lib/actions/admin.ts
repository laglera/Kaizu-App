"use server";

/** Acciones del panel de moderación. Todas las autoriza el backend; aquí no hay guarda. */

import { refresh } from "next/cache";

import { ApiError, PREFIJO, apiFetch } from "@/lib/api";
import { getAccessToken } from "@/lib/session";

export type EstadoAdmin = { error?: string; exito?: string };

async function llamar<T>(path: string, opciones: Parameters<typeof apiFetch>[1] = {}) {
  return apiFetch<T>(path, { ...opciones, token: await getAccessToken() });
}

async function decidir(logId: number, decision: "aprobar" | "rechazar", nota: string | null) {
  try {
    await llamar(`${PREFIJO}/admin/cola/${logId}/${decision}`, {
      method: "POST",
      body: { nota },
    });
  } catch (error) {
    if (error instanceof ApiError) return { error: error.message };
    throw error;
  }
  refresh();
  return { exito: decision === "aprobar" ? "Evidencia aprobada" : "Evidencia retirada" };
}

export async function aprobarEvidencia(logId: number, nota: string | null): Promise<EstadoAdmin> {
  return decidir(logId, "aprobar", nota);
}

export async function rechazarEvidencia(logId: number, nota: string | null): Promise<EstadoAdmin> {
  return decidir(logId, "rechazar", nota);
}

export async function suspenderUsuario(username: string, motivo: string): Promise<EstadoAdmin> {
  try {
    await llamar(`${PREFIJO}/admin/usuarios/${username}/suspender`, {
      method: "POST",
      body: { motivo },
    });
  } catch (error) {
    if (error instanceof ApiError) return { error: error.message };
    throw error;
  }
  refresh();
  return { exito: `${username} suspendido` };
}
