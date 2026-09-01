"use server";

/**
 * Clan: fundarlo, entrar por enlace, salir y gobernarlo (Fase 3).
 *
 * Vive aparte de `social.ts` porque el compañero y el clan son dos piezas distintas que
 * conviven: una relación 1:1 y un grupo. Mezclarlas en un módulo obligaría a leer el
 * doble para cambiar cualquiera de las dos.
 *
 * Como el resto de acciones, devuelven un estado en vez de lanzar: el formulario tiene
 * que volver a pintarse con el mensaje del backend, y una excepción en una Server Action
 * se convierte en una pantalla de error genérica que no le dice nada al usuario.
 */

import { refresh } from "next/cache";
import { redirect } from "next/navigation";

import { ApiError, PREFIJO, apiFetch } from "@/lib/api";
import { getAccessToken } from "@/lib/session";
import type { InvitacionClan } from "@/lib/types";

export type EstadoClanAccion = { error?: string; codigo?: string; enlace?: string };

async function llamar<T>(path: string, opciones: Parameters<typeof apiFetch>[1] = {}) {
  return apiFetch<T>(path, { ...opciones, token: await getAccessToken() });
}

function comoError(error: unknown): EstadoClanAccion {
  if (error instanceof ApiError) return { error: error.message, codigo: error.code };
  throw error;
}

export async function crearClan(
  _previo: EstadoClanAccion,
  datos: FormData,
): Promise<EstadoClanAccion> {
  const nombre = String(datos.get("nombre") ?? "").trim();
  if (nombre.length < 3) return { error: "El clan necesita un nombre de al menos 3 caracteres" };

  try {
    const invitacion = await llamar<InvitacionClan>(`${PREFIJO}/clanes`, {
      method: "POST",
      body: {
        nombre,
        descripcion: String(datos.get("descripcion") ?? "").trim() || null,
      },
    });
    refresh();
    // El enlace vuelve a la pantalla porque el código en claro solo existe en esta
    // respuesta: en la base de datos queda su SHA-256.
    return { enlace: invitacion.enlace };
  } catch (error) {
    return comoError(error);
  }
}

export async function rotarEnlace(): Promise<EstadoClanAccion> {
  try {
    const invitacion = await llamar<InvitacionClan>(`${PREFIJO}/clanes/invitacion`, {
      method: "POST",
    });
    refresh();
    return { enlace: invitacion.enlace };
  } catch (error) {
    return comoError(error);
  }
}

export async function unirseAClan(codigo: string): Promise<EstadoClanAccion> {
  try {
    await llamar(`${PREFIJO}/clanes/unirse`, { method: "POST", body: { codigo } });
  } catch (error) {
    return comoError(error);
  }
  redirect("/clan");
}

export async function salirDelClan(): Promise<EstadoClanAccion> {
  try {
    await llamar(`${PREFIJO}/clanes/miembros/yo`, { method: "DELETE" });
  } catch (error) {
    return comoError(error);
  }
  refresh();
  return {};
}

export async function expulsarMiembro(miembroId: number): Promise<EstadoClanAccion> {
  try {
    await llamar(`${PREFIJO}/clanes/miembros/${miembroId}`, { method: "DELETE" });
  } catch (error) {
    return comoError(error);
  }
  refresh();
  return {};
}

export async function disolverClan(): Promise<EstadoClanAccion> {
  try {
    await llamar(`${PREFIJO}/clanes`, { method: "DELETE" });
  } catch (error) {
    return comoError(error);
  }
  refresh();
  return {};
}

export async function alternarAplausoDeClan(
  logId: number,
  yaAplaudido: boolean,
): Promise<EstadoClanAccion> {
  try {
    await llamar(`${PREFIJO}/clanes/aplausos/${logId}`, {
      method: yaAplaudido ? "DELETE" : "POST",
    });
  } catch (error) {
    return comoError(error);
  }
  refresh();
  return {};
}

// --- Jurado (Fase 3, tarea 2) ---

export async function activarJurado(activo: boolean): Promise<EstadoClanAccion> {
  try {
    await llamar(`${PREFIJO}/jurado/activar`, { method: "POST", body: { activo } });
  } catch (error) {
    return comoError(error);
  }
  refresh();
  return {};
}

/**
 * Emite el voto sobre una evidencia del clan.
 *
 * El motivo es obligatorio para el "no válida" y lo comprueba el backend: aquí se manda
 * tal cual para que el mensaje que vea la persona sea el suyo y no una segunda redacción
 * de la misma regla que un día dejará de coincidir.
 */
export async function votarEvidencia(
  logId: number,
  voto: "valida" | "no_valida",
  motivo?: string,
): Promise<EstadoClanAccion> {
  try {
    await llamar(`${PREFIJO}/jurado/${logId}/voto`, {
      method: "POST",
      body: { voto, motivo: motivo?.trim() || null },
    });
  } catch (error) {
    return comoError(error);
  }
  refresh();
  return {};
}

// --- Tablón del clan (Fase 3, tarea 8) ---

export async function escribirEnTablon(
  _previo: EstadoClanAccion,
  datos: FormData,
): Promise<EstadoClanAccion> {
  const texto = String(datos.get("texto") ?? "").trim();
  if (!texto) return { error: "Escribe algo antes de enviar" };

  try {
    await llamar(`${PREFIJO}/clanes/tablon`, { method: "POST", body: { texto } });
  } catch (error) {
    return comoError(error);
  }
  refresh();
  return {};
}

export async function retirarDelTablon(mensajeId: number): Promise<EstadoClanAccion> {
  try {
    await llamar(`${PREFIJO}/clanes/tablon/${mensajeId}`, { method: "DELETE" });
  } catch (error) {
    return comoError(error);
  }
  refresh();
  return {};
}
