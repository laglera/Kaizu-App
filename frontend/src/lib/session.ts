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

import type { TokenPair } from "./types";

export const COOKIE_ACCESS = "kaizu_access";
export const COOKIE_REFRESH = "kaizu_refresh";

const DIAS_30 = 60 * 60 * 24 * 30;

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
}

export async function getAccessToken(): Promise<string | null> {
  return (await cookies()).get(COOKIE_ACCESS)?.value ?? null;
}

export async function getRefreshToken(): Promise<string | null> {
  return (await cookies()).get(COOKIE_REFRESH)?.value ?? null;
}
