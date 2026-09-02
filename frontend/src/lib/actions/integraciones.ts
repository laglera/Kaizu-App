"use server";

/**
 * Conectar Strava, sincronizar y decidir qué hábito se verifica solo (Fase 4, tarea 2).
 *
 * El vaivén de OAuth pasa por aquí y no por el navegador contra la API: Strava devuelve a
 * `/conexiones/strava` —una pantalla de Next— y esa pantalla manda el código al backend
 * con la sesión puesta. El `access_token` nunca llega al JavaScript del navegador, igual
 * que los tokens de sesión (ADR-010).
 */

import { refresh } from "next/cache";

import { ApiError, PREFIJO, apiFetch } from "@/lib/api";
import { getAccessToken } from "@/lib/session";
import type { Conexion, Habit } from "@/lib/types";

export type EstadoIntegracion = { error?: string; url?: string; mensaje?: string };

async function llamar<T>(path: string, opciones: Parameters<typeof apiFetch>[1] = {}) {
  return apiFetch<T>(path, { ...opciones, token: await getAccessToken() });
}

function comoError(error: unknown): EstadoIntegracion {
  if (error instanceof ApiError) return { error: error.message };
  throw error;
}

/** La URL de Strava a la que hay que mandar el navegador. */
export async function urlDeAutorizacion(): Promise<EstadoIntegracion> {
  try {
    const { url } = await llamar<{ url: string }>(`${PREFIJO}/integraciones/strava/autorizar`);
    return { url };
  } catch (error) {
    return comoError(error);
  }
}

/** Canjea el código con el que Strava devuelve el navegador. */
export async function conectarStrava(code: string, state: string): Promise<EstadoIntegracion> {
  try {
    await llamar<Conexion>(`${PREFIJO}/integraciones/strava/callback`, {
      method: "POST",
      body: { code, state },
    });
  } catch (error) {
    return comoError(error);
  }
  refresh();
  return { mensaje: "Strava conectado" };
}

export async function desconectarStrava(): Promise<EstadoIntegracion> {
  try {
    await llamar(`${PREFIJO}/integraciones/strava`, { method: "DELETE" });
  } catch (error) {
    return comoError(error);
  }
  refresh();
  return {};
}

export async function sincronizarStrava(): Promise<EstadoIntegracion> {
  try {
    const resultado = await llamar<{ actividades: number; registros_creados: number }>(
      `${PREFIJO}/integraciones/strava/sincronizar`,
      { method: "POST" },
    );
    refresh();
    return {
      mensaje:
        resultado.registros_creados > 0
          ? `Hemos dado por hecho ${resultado.registros_creados} hábito(s) con tu actividad`
          : "Todo al día: no había nada nuevo que registrar",
    };
  } catch (error) {
    return comoError(error);
  }
}

export async function verificarHabito(
  habitId: number,
  _previo: EstadoIntegracion,
  datos: FormData,
): Promise<EstadoIntegracion> {
  const deporte = String(datos.get("deporte") ?? "").trim();
  const minimo = Number(datos.get("minimo"));

  if (!Number.isFinite(minimo) || minimo <= 0) {
    return { error: "Pon un mínimo mayor que cero" };
  }

  try {
    await llamar<Habit>(`${PREFIJO}/integraciones/habits/${habitId}`, {
      method: "PUT",
      body: { deporte: deporte || null, metrica: datos.get("metrica"), minimo },
    });
  } catch (error) {
    return comoError(error);
  }
  refresh();
  return { mensaje: "Este hábito se dará por hecho solo" };
}

export async function quitarVerificacion(habitId: number): Promise<EstadoIntegracion> {
  try {
    await llamar<Habit>(`${PREFIJO}/integraciones/habits/${habitId}`, { method: "DELETE" });
  } catch (error) {
    return comoError(error);
  }
  refresh();
  return {};
}
