"use server";

/** Suscripción a notificaciones push (Fase 3, tarea 7). */

import { ApiError, PREFIJO, apiFetch } from "@/lib/api";
import { getAccessToken } from "@/lib/session";

export type EstadoPushAccion = { error?: string };

async function llamar<T>(path: string, opciones: Parameters<typeof apiFetch>[1] = {}) {
  return apiFetch<T>(path, { ...opciones, token: await getAccessToken() });
}

function comoError(error: unknown): EstadoPushAccion {
  if (error instanceof ApiError) return { error: error.message };
  throw error;
}

export async function registrarPush(
  endpoint: string,
  p256dh: string,
  auth: string,
): Promise<EstadoPushAccion> {
  try {
    await llamar(`${PREFIJO}/push`, { method: "POST", body: { endpoint, p256dh, auth } });
  } catch (error) {
    return comoError(error);
  }
  return {};
}

export async function borrarPush(endpoint: string): Promise<EstadoPushAccion> {
  try {
    await llamar(`${PREFIJO}/push`, { method: "DELETE", body: { endpoint } });
  } catch (error) {
    return comoError(error);
  }
  return {};
}
