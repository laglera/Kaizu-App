/**
 * Donde aterriza el navegador al volver de Google (Fase 7, ADR-035).
 *
 * Es un Route Handler y no una pantalla, a diferencia del callback de Strava, por una
 * razón concreta: aquí hay que **escribir** cookies —la sesión, o el registro a medias— y
 * un Server Component no puede hacerlo durante el render. Lo que se pinta después es la
 * pantalla de acceso o la de completar el alta, con el resultado ya guardado.
 *
 * El código se canjea en el servidor de Next y no en el navegador, igual que en Strava: el
 * `id_token` de Google no pasa nunca por el JavaScript de la página (ADR-010).
 */

import { NextResponse } from "next/server";

import { ApiError, PREFIJO, apiFetch } from "@/lib/api";
import {
  guardarRegistroGoogle,
  guardarSesion,
  tomarOAuthState,
  type RegistroGoogle,
} from "@/lib/session";
import type { TokenPair } from "@/lib/types";

function volverAEntrar(peticion: Request, motivo: string) {
  const destino = new URL("/entrar", new URL(peticion.url).origin);
  destino.searchParams.set("google_error", motivo);
  return NextResponse.redirect(destino);
}

export async function GET(peticion: Request) {
  const url = new URL(peticion.url);
  const code = url.searchParams.get("code") ?? "";
  const state = url.searchParams.get("state") ?? "";
  // Se lee y se borra siempre, salga bien o mal: un `state` vale para una vuelta.
  const { state: esperado } = await tomarOAuthState();

  // Quien pulsa "cancelar" en la pantalla de Google vuelve con `error=access_denied`. No
  // es un fallo: es una decisión, y se cuenta como tal.
  if (url.searchParams.get("error")) return volverAEntrar(peticion, "cancelado");
  if (!code || !state || !esperado) return volverAEntrar(peticion, "incompleto");

  let respuesta: { tokens: TokenPair | null; registro: RegistroGoogle | null };
  try {
    respuesta = await apiFetch(`${PREFIJO}/auth/google/callback`, {
      method: "POST",
      body: { code, state, state_esperado: esperado },
    });
  } catch (error) {
    return volverAEntrar(peticion, error instanceof ApiError ? error.code : "error");
  }

  if (respuesta.tokens) {
    await guardarSesion(respuesta.tokens);
    return NextResponse.redirect(new URL("/dashboard", url.origin));
  }

  if (respuesta.registro) {
    // Todavía no hay cuenta: Google no dice la edad ni acepta los términos por nadie.
    await guardarRegistroGoogle(respuesta.registro);
    return NextResponse.redirect(new URL("/crear-cuenta/google", url.origin));
  }

  return volverAEntrar(peticion, "error");
}
