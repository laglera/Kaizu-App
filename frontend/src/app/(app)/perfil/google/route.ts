/**
 * La vuelta de Google cuando se vincula desde el perfil (Fase 7, ADR-035).
 *
 * Mismo motivo que en `/entrar/google` para ser un Route Handler y no una pantalla: hay
 * que borrar la cookie del `state`, y eso no se puede hacer durante el render.
 */

import { NextResponse } from "next/server";

import { ApiError, PREFIJO, apiFetch } from "@/lib/api";
import { getAccessToken, tomarOAuthState } from "@/lib/session";

function alPerfil(peticion: Request, parametro: string, valor: string) {
  const destino = new URL("/perfil", new URL(peticion.url).origin);
  destino.searchParams.set(parametro, valor);
  return NextResponse.redirect(destino);
}

export async function GET(peticion: Request) {
  const url = new URL(peticion.url);
  const code = url.searchParams.get("code") ?? "";
  const state = url.searchParams.get("state") ?? "";
  const esperado = await tomarOAuthState();

  if (url.searchParams.get("error")) return alPerfil(peticion, "google_error", "cancelado");
  if (!code || !state || !esperado) return alPerfil(peticion, "google_error", "incompleto");

  // La sesión pudo caducar mientras la pantalla de Google estaba abierta. Se vuelve al
  // perfil y no a `/entrar`: el refresh sigue vivo, así que la navegación de vuelta lo
  // renueva sola y lo único que se ha perdido es este intento de vincular.
  const token = await getAccessToken();
  if (!token) return alPerfil(peticion, "google_error", "sesion_caducada");

  try {
    await apiFetch(`${PREFIJO}/auth/google/vincular`, {
      method: "POST",
      token,
      body: { code, state, state_esperado: esperado },
    });
  } catch (error) {
    return alPerfil(peticion, "google_error", error instanceof ApiError ? error.code : "error");
  }

  return alPerfil(peticion, "google", "vinculado");
}
