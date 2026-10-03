/**
 * Sesión en cookies `httpOnly`.
 *
 * Los tokens no llegan nunca al JavaScript del navegador: el access token viaja en una
 * cookie que solo el servidor lee, y el frontend habla con la API desde Server
 * Components y Server Actions. La alternativa habitual —guardarlos en `localStorage`—
 * convierte cualquier XSS en un robo de sesión, y aquí la sesión da acceso a fotos
 * personales.
 *
 * El access token dura 30 minutos y el refresh 30 días (ADR-002). Renovarlo es trabajo
 * de `proxy.ts`, que corre antes de cada navegación y sí puede escribir cookies.
 */

import "server-only";

import { cookies } from "next/headers";

import { escenaDistinta } from "./escenas";

import type { TokenPair } from "./types";

export const COOKIE_ACCESS = "kaizu_access";
export const COOKIE_REFRESH = "kaizu_refresh";
/**
 * La escena de fondo de esta sesión (ADR-044). La pone `proxy.ts` cuando no hay ninguna y
 * `borrarSesion` la cambia por otra: así el fondo no cambia al añadir una tarea —cada
 * refresco vuelve a pintar el layout raíz— y sí cambia al salir.
 */
export const COOKIE_ESCENA = "kaizu_escena";
/**
 * El `state` del vaivén con Google (Fase 7). Se guarda aquí, en una cookie que el
 * JavaScript de la página no puede leer, y se compara con el que trae la URL de vuelta.
 * Es lo que ata la vuelta al navegador que empezó: un `state` firmado que solo viaje por
 * la URL lo puede colocar cualquiera en el enlace que te manda.
 */
export const COOKIE_OAUTH_STATE = "kaizu_oauth_state";
/** El registro a medias de quien entró con Google y todavía no tiene cuenta. */
export const COOKIE_REGISTRO_GOOGLE = "kaizu_google_registro";

const DIAS_30 = 60 * 60 * 24 * 30;
// Lo que tarda alguien en pasar por la pantalla de Google, con margen. Más vida es más
// tiempo en el que un `state` filtrado seguiría sirviendo.
const MINUTOS_15 = 60 * 15;
const MINUTOS_30 = 60 * 30;

/**
 * `secure` solo en producción: en `http://localhost` una cookie `secure` no se guarda, y
 * el desarrollo entero se quedaría sin sesión.
 */
export const opcionesCookie = {
  httpOnly: true,
  secure: process.env.NODE_ENV === "production",
  sameSite: "lax" as const,
  path: "/",
};

export async function guardarSesion(tokens: TokenPair): Promise<void> {
  const store = await cookies();
  store.set(COOKIE_ACCESS, tokens.access_token, {
    ...opcionesCookie,
    maxAge: tokens.expires_in,
  });
  store.set(COOKIE_REFRESH, tokens.refresh_token, { ...opcionesCookie, maxAge: DIAS_30 });
}

export async function borrarSesion(): Promise<void> {
  const store = await cookies();
  store.delete(COOKIE_ACCESS);
  store.delete(COOKIE_REFRESH);
  // Con la sesión se va la escena, y se sortea ya otra distinta en vez de solo borrarla:
  // la pantalla de acceso a la que se vuelve se pinta en esta misma respuesta, sin pasar
  // por el proxy, y sin cookie saldría una escena al azar que nadie habría guardado.
  store.set(COOKIE_ESCENA, escenaDistinta(store.get(COOKIE_ESCENA)?.value).id, {
    ...opcionesCookie,
    maxAge: DIAS_30,
  });
}

export async function getAccessToken(): Promise<string | null> {
  return (await cookies()).get(COOKIE_ACCESS)?.value ?? null;
}

export async function getRefreshToken(): Promise<string | null> {
  return (await cookies()).get(COOKIE_REFRESH)?.value ?? null;
}

// --- El vaivén con Google (Fase 7, ADR-035) ---

/**
 * A qué se va a Google. Vincular y confirmar vuelven por la misma pantalla —una URI de
 * redirección menos que declarar en la consola— así que al volver hay que saber cuál de
 * las dos era, y el `state` viene firmado por el backend: aquí no se puede abrir.
 *
 * El propósito viaja en la misma cookie `httpOnly` que el `state`, no en la URL. En la URL
 * lo podría cambiar quien pegase el enlace: convertir un "vincular" en un "borrar la
 * cuenta" sería exactamente el ataque que el `state` está para impedir.
 */
export type PropositoOAuth = "entrar" | "vincular" | "confirmar";

export type OAuthPendiente = { state: string; proposito: PropositoOAuth };

export async function guardarOAuthState(
  state: string,
  proposito: PropositoOAuth = "entrar",
): Promise<void> {
  (await cookies()).set(COOKIE_OAUTH_STATE, `${proposito}:${state}`, {
    ...opcionesCookie,
    maxAge: MINUTOS_15,
  });
}

export async function tomarOAuthState(): Promise<OAuthPendiente> {
  /** Se lee y se borra: un `state` sirve para una vuelta y solo una. */
  const store = await cookies();
  const valor = store.get(COOKIE_OAUTH_STATE)?.value ?? "";
  store.delete(COOKIE_OAUTH_STATE);

  const corte = valor.indexOf(":");
  if (corte === -1) return { state: "", proposito: "entrar" };
  return {
    state: valor.slice(corte + 1),
    proposito: valor.slice(0, corte) as PropositoOAuth,
  };
}

export type RegistroGoogle = {
  registro_token: string;
  email: string;
  nombre: string | null;
  username_sugerido: string;
};

export async function guardarRegistroGoogle(registro: RegistroGoogle): Promise<void> {
  (await cookies()).set(COOKIE_REGISTRO_GOOGLE, JSON.stringify(registro), {
    ...opcionesCookie,
    maxAge: MINUTOS_30,
  });
}

export async function getRegistroGoogle(): Promise<RegistroGoogle | null> {
  const valor = (await cookies()).get(COOKIE_REGISTRO_GOOGLE)?.value;
  if (!valor) return null;
  try {
    return JSON.parse(valor) as RegistroGoogle;
  } catch {
    // Una cookie ilegible es una cookie vieja: se trata como si no estuviera.
    return null;
  }
}

export async function borrarRegistroGoogle(): Promise<void> {
  (await cookies()).delete(COOKIE_REGISTRO_GOOGLE);
}
