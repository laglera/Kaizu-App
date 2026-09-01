"use server";

/**
 * Acciones de identidad.
 *
 * Todas devuelven un `EstadoFormulario` en vez de lanzar: el formulario necesita volver
 * a pintarse con el mensaje del backend, y una excepción en una Server Action se
 * convierte en una pantalla de error genérica que no le dice nada al usuario.
 *
 * La validación de verdad la hace el backend. Aquí solo se comprueba lo que evita un
 * viaje inútil —campos vacíos, contraseñas que no coinciden—: duplicar las reglas de
 * negocio en el cliente es garantizarse que un día dejen de coincidir.
 */

import { redirect } from "next/navigation";

import { ApiError, PREFIJO, apiFetch } from "@/lib/api";
import { borrarSesion, getAccessToken, getRefreshToken, guardarSesion } from "@/lib/session";
import type { TokenPair, UserMe } from "@/lib/types";

export type EstadoFormulario = {
  error?: string;
  exito?: string;
};

function texto(datos: FormData, campo: string): string {
  return String(datos.get(campo) ?? "").trim();
}

// Cuenta de desarrollo: los mismos valores que `backend/app/db/dev_user.py`. No son
// secretos —la cuenta solo existe en local— pero se quedan en el servidor de todos modos.
const DEV_IDENTIFICADOR = process.env.DEV_USER_IDENTIFICADOR ?? "dev";
const DEV_PASSWORD = process.env.DEV_USER_PASSWORD ?? "kaizu-dev-1234";

function comoError(error: unknown): EstadoFormulario {
  if (error instanceof ApiError) return { error: error.message };
  throw error;
}

/** Autentica y guarda la sesión. Devuelve `null` si salió bien, o el error a pintar. */
async function autenticar(
  identificador: string,
  password: string,
): Promise<EstadoFormulario | null> {
  try {
    const tokens = await apiFetch<TokenPair>(`${PREFIJO}/auth/login`, {
      method: "POST",
      body: { identificador, password },
    });
    await guardarSesion(tokens);
    return null;
  } catch (error) {
    return comoError(error);
  }
}

export async function entrar(
  _previo: EstadoFormulario,
  datos: FormData,
): Promise<EstadoFormulario> {
  const identificador = texto(datos, "identificador");
  const password = String(datos.get("password") ?? "");
  if (!identificador || !password) {
    return { error: "Rellena tu correo o usuario y la contraseña" };
  }

  const fallo = await autenticar(identificador, password);
  if (fallo) return fallo;

  // Fuera del try: `redirect` funciona lanzando una excepción de control que el
  // framework captura, y un `catch` genérico se la comería.
  redirect(texto(datos, "volver_a") || "/dashboard");
}

/**
 * Atajo de desarrollo: entra con la cuenta que crea `make dev-user`
 * (`backend/app/db/dev_user.py`), sin pasar por el formulario.
 *
 * Las credenciales viven en el servidor y no viajan al navegador, y la acción se niega a
 * hacer nada fuera de desarrollo. Las dos cosas importan: la comprobación de entorno del
 * cliente solo decide si se pinta el botón, y esconder un botón no es impedir que se
 * llame a la acción —una Server Action es un endpoint como cualquier otro—.
 */
export async function entrarComoDev(
  _previo: EstadoFormulario,
  datos: FormData,
): Promise<EstadoFormulario> {
  if (process.env.NODE_ENV === "production") {
    return { error: "El acceso de desarrollo no existe en producción" };
  }

  const fallo = await autenticar(DEV_IDENTIFICADOR, DEV_PASSWORD);
  if (fallo) {
    // El fallo típico no es la contraseña: es una base de datos recién creada donde la
    // cuenta todavía no existe. Decirlo aquí ahorra el viaje al backend a buscar por qué.
    return { error: `${fallo.error} — ¿has ejecutado \`make dev-user\`?` };
  }

  redirect(texto(datos, "volver_a") || "/dashboard");
}

export async function crearCuenta(
  _previo: EstadoFormulario,
  datos: FormData,
): Promise<EstadoFormulario> {
  const password = String(datos.get("password") ?? "");
  if (password !== String(datos.get("password_repetida") ?? "")) {
    return { error: "Las dos contraseñas no coinciden" };
  }
  if (datos.get("acepta_terminos") !== "on") {
    return { error: "Hay que aceptar los términos para crear la cuenta" };
  }

  const cuerpo = {
    email: texto(datos, "email"),
    username: texto(datos, "username").toLowerCase(),
    password,
    fecha_nacimiento: texto(datos, "fecha_nacimiento"),
    // La detecta el navegador y el formulario la manda en un campo oculto: sin zona
    // horaria el juego no tiene concepto de "día" (DECISIONS.md §4.1).
    timezone: texto(datos, "timezone") || "Europe/Madrid",
    display_name: texto(datos, "display_name") || null,
    acepta_terminos: true,
    consiente_evidencia: datos.get("consiente_evidencia") === "on",
  };

  try {
    await apiFetch<UserMe>(`${PREFIJO}/auth/signup`, { method: "POST", body: cuerpo });
    const tokens = await apiFetch<TokenPair>(`${PREFIJO}/auth/login`, {
      method: "POST",
      body: { identificador: cuerpo.email, password },
    });
    await guardarSesion(tokens);
  } catch (error) {
    return comoError(error);
  }

  // Directo a elegir hábitos: una cuenta sin hábitos no es nada, y mandar al usuario a
  // un dashboard vacío es pedirle que adivine cuál es el siguiente paso.
  redirect("/habitos/elegir");
}

export async function salir(): Promise<void> {
  const refresh = await getRefreshToken();
  if (refresh) {
    try {
      // Se revoca también en el servidor: borrar la cookie solo la quita de este
      // navegador y dejaría el refresh válido 30 días para quien lo tuviera.
      await apiFetch(`${PREFIJO}/auth/logout`, {
        method: "POST",
        body: { refresh_token: refresh },
      });
    } catch {
      // Si la API no responde, al menos que la sesión local desaparezca.
    }
  }
  await borrarSesion();
  redirect("/entrar");
}

export async function pedirEnlaceDeRecuperacion(
  _previo: EstadoFormulario,
  datos: FormData,
): Promise<EstadoFormulario> {
  const email = texto(datos, "email");
  if (!email) return { error: "Escribe tu correo" };
  try {
    const { detail } = await apiFetch<{ detail: string }>(`${PREFIJO}/auth/forgot-password`, {
      method: "POST",
      body: { email },
    });
    return { exito: detail };
  } catch (error) {
    return comoError(error);
  }
}

export async function restablecerPassword(
  _previo: EstadoFormulario,
  datos: FormData,
): Promise<EstadoFormulario> {
  const password = String(datos.get("password") ?? "");
  if (password !== String(datos.get("password_repetida") ?? "")) {
    return { error: "Las dos contraseñas no coinciden" };
  }
  try {
    await apiFetch(`${PREFIJO}/auth/reset-password`, {
      method: "POST",
      body: { token: texto(datos, "token"), password },
    });
  } catch (error) {
    return comoError(error);
  }
  redirect("/entrar?password_cambiada=1");
}

export async function verificarEmail(token: string): Promise<EstadoFormulario> {
  try {
    await apiFetch<UserMe>(`${PREFIJO}/auth/verify-email`, {
      method: "POST",
      body: { token },
    });
    return { exito: "Correo confirmado" };
  } catch (error) {
    return comoError(error);
  }
}

export async function reenviarVerificacion(): Promise<EstadoFormulario> {
  try {
    const { detail } = await apiFetch<{ detail: string }>(`${PREFIJO}/auth/resend-verification`, {
      method: "POST",
      token: await getAccessToken(),
    });
    return { exito: detail };
  } catch (error) {
    return comoError(error);
  }
}

export async function cambiarPassword(
  _previo: EstadoFormulario,
  datos: FormData,
): Promise<EstadoFormulario> {
  const password = String(datos.get("password") ?? "");
  if (password !== String(datos.get("password_repetida") ?? "")) {
    return { error: "Las dos contraseñas no coinciden" };
  }
  try {
    await apiFetch(`${PREFIJO}/auth/change-password`, {
      method: "POST",
      token: await getAccessToken(),
      body: { password_actual: String(datos.get("password_actual") ?? ""), password },
    });
  } catch (error) {
    return comoError(error);
  }
  // Cambiar la contraseña cierra todas las sesiones, incluida esta.
  await borrarSesion();
  redirect("/entrar?password_cambiada=1");
}
