/**
 * Capa de acceso a datos del usuario en sesión.
 *
 * Todo lo que necesita autenticación pasa por aquí, y no por `apiFetch` suelto en cada
 * página. Es lo que hace que "esta pantalla requiere sesión" sea una sola línea y no una
 * comprobación que alguien puede olvidarse de escribir en la próxima página.
 *
 * `cache()` de React deduplica dentro de una misma petición: el layout y la página piden
 * el perfil por separado y el backend lo sirve una vez.
 */

import "server-only";

import { redirect } from "next/navigation";
import { cache } from "react";

import { ApiError, PREFIJO, apiFetch } from "./api";
import { getAccessToken } from "./session";
import type { Boleta, Dia, Habit, TareaAgendada, UserMe } from "./types";

async function conSesion<T>(path: string, opciones: Parameters<typeof apiFetch>[1] = {}) {
  const token = await getAccessToken();
  if (!token) redirect("/entrar");
  try {
    return await apiFetch<T>(path, { ...opciones, token });
  } catch (error) {
    // El access token pudo caducar entre el chequeo de `proxy.ts` y esta llamada. Volver
    // a /entrar es correcto: `proxy.ts` intentará el refresh en esa navegación y, si el
    // refresh sigue vivo, el usuario vuelve a su sitio sin escribir la contraseña.
    if (error instanceof ApiError && error.esNoAutorizado) redirect("/entrar");
    throw error;
  }
}

/**
 * El perfil, cacheado por token.
 *
 * Existe aparte de `getUsuario` para que los envoltorios que lo necesiten compartan la
 * misma llamada: `cache()` deduplica por función y argumentos, así que dos envoltorios
 * sobre esta comparten respuesta y el backend la sirve una vez.
 */
const perfil = cache(async (token: string): Promise<UserMe> => {
  return apiFetch<UserMe>(`${PREFIJO}/users/me`, { token });
});

export const getUsuario = cache(async (): Promise<UserMe> => {
  const token = await getAccessToken();
  if (!token) redirect("/entrar");
  try {
    return await perfil(token);
  } catch (error) {
    if (error instanceof ApiError && error.esNoAutorizado) redirect("/entrar");
    throw error;
  }
});

export const getHabitos = cache(async (incluirArchivados = false): Promise<Habit[]> => {
  const query = incluirArchivados ? "?incluir_archivados=true" : "";
  return conSesion<Habit[]>(`${PREFIJO}/habits${query}`);
});

export const getDia = cache(async (): Promise<Dia> => {
  return conSesion<Dia>(`${PREFIJO}/dia`);
});

export const getBoleta = cache(async (dias = 30): Promise<Boleta> => {
  return conSesion<Boleta>(`${PREFIJO}/boleta?dias=${dias}`);
});

/** Las tareas agendadas entre dos días, ambos incluidos (ADR-045). */
export const getAgenda = cache(async (desde: string, hasta: string): Promise<TareaAgendada[]> => {
  return conSesion<TareaAgendada[]>(`${PREFIJO}/agenda?desde=${desde}&hasta=${hasta}`);
});
