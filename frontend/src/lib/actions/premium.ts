"use server";

/**
 * El tema de color de la interfaz (Fase 5, tarea 1).
 *
 * Cambiar el tema es una escritura del servidor y no un `localStorage`: la elección tiene
 * que viajar con la cuenta —el mismo color en el portátil y en el móvil— y el servidor es
 * además quien sabe si esa persona puede elegirlo, cosa que el navegador no puede decidir.
 */

import { refresh } from "next/cache";

import { ApiError, PREFIJO, apiFetch } from "@/lib/api";
import { getAccessToken } from "@/lib/session";
import type { TemaInterfaz, UserMe } from "@/lib/types";

export type EstadoPremium = { error?: string; mensaje?: string };

export async function cambiarTema(tema: TemaInterfaz): Promise<EstadoPremium> {
  try {
    await apiFetch<UserMe>(`${PREFIJO}/premium/tema`, {
      method: "PUT",
      body: { tema },
      token: await getAccessToken(),
    });
  } catch (error) {
    if (error instanceof ApiError) return { error: error.message };
    throw error;
  }
  refresh();
  return {};
}
