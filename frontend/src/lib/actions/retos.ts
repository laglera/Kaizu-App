"use server";

/** Retos entre amigos: crear el enlace, aceptarlo y abandonar (Fase 3, tarea 4). */

import { refresh } from "next/cache";
import { redirect } from "next/navigation";

import { ApiError, PREFIJO, apiFetch } from "@/lib/api";
import { getAccessToken } from "@/lib/session";
import type { InvitacionReto } from "@/lib/types";

export type EstadoReto = { error?: string; codigo?: string; enlace?: string };

async function llamar<T>(path: string, opciones: Parameters<typeof apiFetch>[1] = {}) {
  return apiFetch<T>(path, { ...opciones, token: await getAccessToken() });
}

function comoError(error: unknown): EstadoReto {
  if (error instanceof ApiError) return { error: error.message, codigo: error.code };
  throw error;
}

export async function crearReto(_previo: EstadoReto, datos: FormData): Promise<EstadoReto> {
  const titulo = String(datos.get("titulo") ?? "").trim();
  const habitoId = Number(datos.get("habito_id"));
  const dias = Number(datos.get("dias"));

  if (titulo.length < 3) return { error: "El reto necesita un título de al menos 3 caracteres" };
  if (!habitoId) return { error: "Elige con qué hábito compites" };

  try {
    const invitacion = await llamar<InvitacionReto>(`${PREFIJO}/retos`, {
      method: "POST",
      body: { titulo, habito_id: habitoId, dias },
    });
    refresh();
    return { enlace: invitacion.enlace };
  } catch (error) {
    return comoError(error);
  }
}

export async function cancelarReto(): Promise<EstadoReto> {
  try {
    await llamar(`${PREFIJO}/retos/invitacion`, { method: "DELETE" });
  } catch (error) {
    return comoError(error);
  }
  refresh();
  return {};
}

export async function aceptarReto(codigo: string, habitoId: number): Promise<EstadoReto> {
  try {
    await llamar(`${PREFIJO}/retos/aceptar`, {
      method: "POST",
      body: { codigo, habito_id: habitoId },
    });
  } catch (error) {
    return comoError(error);
  }
  redirect("/retos");
}

export async function abandonarReto(retoId: number): Promise<EstadoReto> {
  try {
    await llamar(`${PREFIJO}/retos/${retoId}`, { method: "DELETE" });
  } catch (error) {
    return comoError(error);
  }
  refresh();
  return {};
}
