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

import { refresh } from "next/cache";
import { redirect } from "next/navigation";

import { ApiError, PREFIJO, apiFetch } from "@/lib/api";
import { destinoInterno } from "@/lib/destino";
import {
  borrarRegistroGoogle,
  borrarSesion,
  getAccessToken,
  getRefreshToken,
  getRegistroGoogle,
  guardarOAuthState,
  guardarSesion,
} from "@/lib/session";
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
  redirect(destinoInterno(texto(datos, "volver_a")));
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

  redirect(destinoInterno(texto(datos, "volver_a")));
}

/**
 * Empieza el vaivén con Google (Fase 7, ADR-035).
 *
 * El `state` que devuelve el backend se guarda en una cookie `httpOnly` antes de salir, y
 * la ruta de vuelta lo compara con el que traiga la URL. Sin esa comparación, un enlace
 * preparado por otra persona podría dejar *su* cuenta de Google conectada a tu sesión.
 *
 * Es una Server Action y no un enlace directo porque hay que escribir esa cookie: un
 * `<a href>` a Google saldría sin nada guardado.
 */
export async function entrarConGoogle(
  _previo: EstadoFormulario,
  _datos: FormData,
): Promise<EstadoFormulario> {
  let url: string;
  try {
    const inicio = await apiFetch<{ url: string; state: string }>(`${PREFIJO}/auth/google/inicio`);
    await guardarOAuthState(inicio.state);
    url = inicio.url;
  } catch (error) {
    return comoError(error);
  }
  redirect(url);
}

/**
 * Termina el alta de quien ha entrado con Google y todavía no tenía cuenta.
 *
 * El correo no viaja en el formulario: va dentro del token de registro que firmó el
 * backend tras verificar el `id_token`. Lo que se pide aquí es lo que Google no puede
 * decir por nadie — la edad y los términos (DECISIONS.md §6.1) —.
 */
export async function completarRegistroGoogle(
  _previo: EstadoFormulario,
  datos: FormData,
): Promise<EstadoFormulario> {
  const registro = await getRegistroGoogle();
  if (!registro) {
    return { error: "El registro ha caducado. Vuelve a entrar con Google." };
  }
  if (datos.get("acepta_terminos") !== "on") {
    return { error: "Hay que aceptar los términos para crear la cuenta" };
  }

  try {
    const tokens = await apiFetch<TokenPair>(`${PREFIJO}/auth/google/completar`, {
      method: "POST",
      body: {
        registro_token: registro.registro_token,
        username: texto(datos, "username").toLowerCase(),
        fecha_nacimiento: texto(datos, "fecha_nacimiento"),
        timezone: texto(datos, "timezone") || "Europe/Madrid",
        display_name: texto(datos, "display_name") || null,
        acepta_terminos: true,
        consiente_evidencia: datos.get("consiente_evidencia") === "on",
      },
    });
    await guardarSesion(tokens);
    await borrarRegistroGoogle();
  } catch (error) {
    return comoError(error);
  }

  redirect("/habitos/elegir");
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
  // un dashboard vacío es pedirle que adivine cuál es el siguiente paso. Salvo que
  // viniera de una invitación: es la razón por la que se ha registrado, y «Hoy» le
  // pedirá los hábitos en cuanto la acepte.
  redirect(destinoInterno(texto(datos, "volver_a"), "/habitos/elegir"));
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

/**
 * Primera contraseña de una cuenta abierta con Google (Fase 7).
 *
 * Acción distinta de `cambiarPassword` y no un caso suyo, igual que en el backend: aquella
 * pide la contraseña actual, y aquí la gracia es que no hay ninguna.
 */
export async function ponerPassword(
  _previo: EstadoFormulario,
  datos: FormData,
): Promise<EstadoFormulario> {
  const password = String(datos.get("password") ?? "");
  if (password !== String(datos.get("password_repetida") ?? "")) {
    return { error: "Las dos contraseñas no coinciden" };
  }
  try {
    const { detail } = await apiFetch<{ detail: string }>(`${PREFIJO}/auth/set-password`, {
      method: "POST",
      token: await getAccessToken(),
      body: { password },
    });
    // No se cierra la sesión, al revés que al cambiarla: aquí no hay ninguna contraseña
    // anterior de la que sospechar.
    refresh();
    return { exito: detail };
  } catch (error) {
    return comoError(error);
  }
}

/** Empieza el vaivén para vincular Google a la sesión abierta, desde el perfil. */
export async function vincularGoogle(
  _previo: EstadoFormulario,
  _datos: FormData,
): Promise<EstadoFormulario> {
  let url: string;
  try {
    const inicio = await apiFetch<{ url: string; state: string }>(
      `${PREFIJO}/auth/google/vincular`,
      { token: await getAccessToken() },
    );
    await guardarOAuthState(inicio.state, "vincular");
    url = inicio.url;
  } catch (error) {
    return comoError(error);
  }
  redirect(url);
}

export async function desvincularGoogle(
  _previo: EstadoFormulario,
  _datos: FormData,
): Promise<EstadoFormulario> {
  try {
    await apiFetch<UserMe>(`${PREFIJO}/auth/google`, {
      method: "DELETE",
      token: await getAccessToken(),
    });
  } catch (error) {
    return comoError(error);
  }
  refresh();
  return { exito: "Google desvinculado" };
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
