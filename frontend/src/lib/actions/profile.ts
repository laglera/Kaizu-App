"use server";

/** Acciones de la cuenta: el consentimiento de evidencia y el borrado. */

import { refresh } from "next/cache";
import { redirect } from "next/navigation";

import { ApiError, PREFIJO, apiFetch } from "@/lib/api";
import { borrarSesion, getAccessToken, guardarOAuthState } from "@/lib/session";
import type { UserMe } from "@/lib/types";

export type EstadoPerfil = {
  error?: string;
  exito?: string;
};

function comoError(error: unknown): EstadoPerfil {
  if (error instanceof ApiError) return { error: error.message };
  throw error;
}

/**
 * Dar o retirar el consentimiento para guardar fotos y vídeos de evidencia.
 *
 * Es lo único del perfil que sigue teniendo interruptor (ADR-044): sin él, una tarea con
 * foto no se puede completar, y quien lo retira tiene que poder hacerlo sin borrar la
 * cuenta (RGPD, art. 7.3).
 */
export async function cambiarConsentimientoEvidencia(consiente: boolean): Promise<EstadoPerfil> {
  try {
    await apiFetch<UserMe>(`${PREFIJO}/users/me`, {
      method: "PATCH",
      token: await getAccessToken(),
      body: { consiente_evidencia: consiente },
    });
  } catch (error) {
    return comoError(error);
  }
  refresh();
  return {};
}

export async function borrarCuenta(_previo: EstadoPerfil, datos: FormData): Promise<EstadoPerfil> {
  const password = String(datos.get("password") ?? "");
  if (!password) return { error: "Escribe tu contraseña para confirmar" };
  if (String(datos.get("confirmacion") ?? "") !== "BORRAR") {
    return { error: "Escribe BORRAR en mayúsculas para confirmar" };
  }
  try {
    await apiFetch(`${PREFIJO}/users/me`, {
      method: "DELETE",
      token: await getAccessToken(),
      body: { password },
    });
  } catch (error) {
    return comoError(error);
  }
  await borrarSesion();
  redirect("/entrar?cuenta_borrada=1");
}

/**
 * El mismo borrado para quien abrió su cuenta con Google y nunca se puso contraseña
 * (Fase 8, ADR-038).
 *
 * Aquí no termina nada: se sale hacia Google y la cuenta se borra al volver, en
 * `/perfil/google`. La confirmación escrita se exige **antes** de salir, que es donde la
 * persona está mirando esta pantalla; al volver ya no habría dónde pedirla.
 */
export async function borrarCuentaConGoogle(
  _previo: EstadoPerfil,
  datos: FormData,
): Promise<EstadoPerfil> {
  if (String(datos.get("confirmacion") ?? "") !== "BORRAR") {
    return { error: "Escribe BORRAR en mayúsculas para confirmar" };
  }
  let url: string;
  try {
    const inicio = await apiFetch<{ url: string; state: string }>(
      `${PREFIJO}/auth/google/confirmar`,
      { token: await getAccessToken() },
    );
    // El propósito va en la cookie junto al `state`: es lo que hará que la vuelta borre
    // la cuenta en vez de vincular, y lo que impide que nadie lo cambie por el camino.
    await guardarOAuthState(inicio.state, "confirmar");
    url = inicio.url;
  } catch (error) {
    return comoError(error);
  }
  redirect(url);
}
