/**
 * La vuelta de Google desde el menú de la cuenta (Fase 7, ADR-035; Fase 8, ADR-038).
 *
 * Sigue viviendo en `/perfil/google` aunque la pantalla del perfil ya no existe
 * (ADR-044): es la URI de redirección declarada en la consola de Google, y cambiarla
 * rompería el borrado en producción hasta que alguien la actualizara allí a mano.
 *
 * Mismo motivo que en `/entrar/google` para ser un Route Handler y no una pantalla: hay
 * que borrar la cookie del `state`, y eso no se puede hacer durante el render.
 *
 * Aquí aterrizan dos vaivenes distintos —vincular Google, y confirmar la identidad antes
 * de borrar la cuenta— porque comparten URI de redirección a propósito: cada una hay que
 * declararla a mano en la consola de Google y la que se olvide falla solo en producción.
 * Cuál de los dos era lo dice la cookie, no la URL: en la URL lo podría cambiar quien
 * pegase el enlace, y convertir un "vincular" en un "borrar la cuenta" es justo el ataque
 * que el `state` existe para impedir.
 */

import { NextResponse } from "next/server";

import { ApiError, PREFIJO, apiFetch } from "@/lib/api";
import { borrarSesion, getAccessToken, tomarOAuthState } from "@/lib/session";

function alPanel(peticion: Request, parametro: string, valor: string) {
  const destino = new URL("/dashboard", new URL(peticion.url).origin);
  destino.searchParams.set(parametro, valor);
  return NextResponse.redirect(destino);
}

export async function GET(peticion: Request) {
  const url = new URL(peticion.url);
  const code = url.searchParams.get("code") ?? "";
  const state = url.searchParams.get("state") ?? "";
  const { state: esperado, proposito } = await tomarOAuthState();

  if (url.searchParams.get("error")) return alPanel(peticion, "google_error", "cancelado");
  if (!code || !state || !esperado) return alPanel(peticion, "google_error", "incompleto");

  // La sesión pudo caducar mientras la pantalla de Google estaba abierta. Se vuelve al
  // panel y no a `/entrar`: el refresh sigue vivo, así que la navegación de vuelta lo
  // renueva sola y lo único que se ha perdido es este intento.
  const token = await getAccessToken();
  if (!token) return alPanel(peticion, "google_error", "sesion_caducada");

  if (proposito === "confirmar") {
    try {
      await apiFetch(`${PREFIJO}/users/me`, {
        method: "DELETE",
        token,
        body: {
          google_code: code,
          google_state: state,
          google_state_esperado: esperado,
        },
      });
    } catch (error) {
      return alPanel(peticion, "google_error", error instanceof ApiError ? error.code : "error");
    }
    // La cuenta ya no existe: quedarse con las cookies de sesión solo produciría un 401
    // en la siguiente navegación.
    await borrarSesion();
    return NextResponse.redirect(new URL("/entrar?cuenta_borrada=1", url.origin));
  }

  try {
    await apiFetch(`${PREFIJO}/auth/google/vincular`, {
      method: "POST",
      token,
      body: { code, state, state_esperado: esperado },
    });
  } catch (error) {
    return alPanel(peticion, "google_error", error instanceof ApiError ? error.code : "error");
  }

  return alPanel(peticion, "google", "vinculado");
}
