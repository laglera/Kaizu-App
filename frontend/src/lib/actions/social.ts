"use server";

/** Compañero, aplausos y buzón de avisos. */

import { refresh } from "next/cache";
import { redirect } from "next/navigation";

import { ApiError, PREFIJO, apiFetch } from "@/lib/api";
import { getAccessToken } from "@/lib/session";
import type { Invitacion } from "@/lib/types";

export type EstadoSocial = { error?: string; codigo?: string; enlace?: string };

async function llamar<T>(path: string, opciones: Parameters<typeof apiFetch>[1] = {}) {
  return apiFetch<T>(path, { ...opciones, token: await getAccessToken() });
}

function comoError(error: unknown): EstadoSocial {
  if (error instanceof ApiError) return { error: error.message, codigo: error.code };
  throw error;
}

export async function crearInvitacion(): Promise<EstadoSocial> {
  try {
    const invitacion = await llamar<Invitacion>(`${PREFIJO}/buddy/invitacion`, { method: "POST" });
    refresh();
    // El enlace vuelve a la pantalla porque el código en claro solo existe en esta
    // respuesta: si no se copia ahora, hay que generar otro.
    return { enlace: invitacion.enlace };
  } catch (error) {
    return comoError(error);
  }
}

export async function cancelarInvitacion(): Promise<EstadoSocial> {
  try {
    await llamar<void>(`${PREFIJO}/buddy/invitacion`, { method: "DELETE" });
  } catch (error) {
    return comoError(error);
  }
  refresh();
  return {};
}

export async function aceptarInvitacion(codigo: string): Promise<EstadoSocial> {
  try {
    await llamar(`${PREFIJO}/buddy/aceptar`, { method: "POST", body: { codigo } });
  } catch (error) {
    return comoError(error);
  }
  redirect("/companero");
}

export async function terminarPareja(): Promise<EstadoSocial> {
  try {
    await llamar(`${PREFIJO}/buddy`, { method: "DELETE" });
  } catch (error) {
    return comoError(error);
  }
  refresh();
  return {};
}

export async function alternarAplauso(logId: number, yaAplaudido: boolean): Promise<EstadoSocial> {
  try {
    await llamar(`${PREFIJO}/buddy/aplausos/${logId}`, {
      method: yaAplaudido ? "DELETE" : "POST",
    });
  } catch (error) {
    return comoError(error);
  }
  refresh();
  return {};
}

export async function marcarAvisosLeidos(ids?: number[]): Promise<EstadoSocial> {
  try {
    await llamar(`${PREFIJO}/notificaciones/leidas`, {
      method: "POST",
      body: { ids: ids ?? null },
    });
  } catch (error) {
    return comoError(error);
  }
  refresh();
  return {};
}

// --- Boleta compartible (Fase 3, tarea 6) ---

export async function compartirBoleta(): Promise<EstadoSocial> {
  try {
    const tarjeta = await llamar<{ enlace: string }>(`${PREFIJO}/boleta/compartir`, {
      method: "POST",
    });
    refresh();
    return { enlace: tarjeta.enlace };
  } catch (error) {
    return comoError(error);
  }
}

export async function dejarDeCompartirBoleta(): Promise<EstadoSocial> {
  try {
    await llamar(`${PREFIJO}/boleta/compartir`, { method: "DELETE" });
  } catch (error) {
    return comoError(error);
  }
  refresh();
  return {};
}
