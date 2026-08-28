"use server";

/** Tienda de monedas y modo descanso. */

import { refresh } from "next/cache";

import { ApiError, PREFIJO, apiFetch } from "@/lib/api";
import { getAccessToken } from "@/lib/session";

export type EstadoCuenta = { error?: string; codigo?: string; exito?: string };

async function llamar<T>(path: string, opciones: Parameters<typeof apiFetch>[1] = {}) {
  return apiFetch<T>(path, { ...opciones, token: await getAccessToken() });
}

function comoError(error: unknown): EstadoCuenta {
  if (error instanceof ApiError) return { error: error.message, codigo: error.code };
  throw error;
}

export async function comprarArticulo(codigo: string): Promise<EstadoCuenta> {
  try {
    await llamar(`${PREFIJO}/tienda/comprar`, { method: "POST", body: { codigo } });
  } catch (error) {
    return comoError(error);
  }
  refresh();
  return { exito: "Comprado" };
}

export async function pedirDescanso(_previo: EstadoCuenta, datos: FormData): Promise<EstadoCuenta> {
  const desde = String(datos.get("desde") ?? "");
  const hasta = String(datos.get("hasta") ?? "") || desde;
  if (!desde) return { error: "Elige al menos un día" };

  try {
    await llamar(`${PREFIJO}/descanso`, { method: "POST", body: { desde, hasta } });
  } catch (error) {
    return comoError(error);
  }
  refresh();
  return { exito: "Descanso programado" };
}

export async function cancelarDescanso(periodoId: number): Promise<EstadoCuenta> {
  try {
    await llamar(`${PREFIJO}/descanso/${periodoId}`, { method: "DELETE" });
  } catch (error) {
    return comoError(error);
  }
  refresh();
  return {};
}
