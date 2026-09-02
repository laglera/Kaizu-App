"use server";

/** Acciones del perfil: datos, avatar y borrado de cuenta. */

import { refresh } from "next/cache";
import { redirect } from "next/navigation";

import { ApiError, PREFIJO, apiFetch } from "@/lib/api";
import { borrarSesion, getAccessToken } from "@/lib/session";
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
