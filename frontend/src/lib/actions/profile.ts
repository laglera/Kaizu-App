"use server";

/** Acciones del perfil: datos, avatar y borrado de cuenta. */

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

export async function guardarPerfil(_previo: EstadoPerfil, datos: FormData): Promise<EstadoPerfil> {
  const cuerpo = {
    display_name: String(datos.get("display_name") ?? "").trim() || null,
    bio: String(datos.get("bio") ?? "").trim() || null,
    timezone: String(datos.get("timezone") ?? "").trim(),
    consiente_evidencia: datos.get("consiente_evidencia") === "on",
    consiente_ia: datos.get("consiente_ia") === "on",
  };
  try {
    await apiFetch<UserMe>(`${PREFIJO}/users/me`, {
      method: "PATCH",
      token: await getAccessToken(),
      body: cuerpo,
    });
  } catch (error) {
    return comoError(error);
  }
  refresh();
  return { exito: "Perfil guardado" };
}

export async function subirAvatar(_previo: EstadoPerfil, datos: FormData): Promise<EstadoPerfil> {
  const fichero = datos.get("file");
  if (!(fichero instanceof File) || fichero.size === 0) {
    return { error: "Elige una imagen" };
  }
  const cuerpo = new FormData();
  cuerpo.append("file", fichero);
  try {
    await apiFetch<UserMe>(`${PREFIJO}/users/me/avatar`, {
      method: "PUT",
      token: await getAccessToken(),
      formData: cuerpo,
    });
  } catch (error) {
    return comoError(error);
  }
  refresh();
  return { exito: "Avatar actualizado" };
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
