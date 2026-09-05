/**
 * Cliente de la API de Kaizu.
 *
 * Solo se usa desde el servidor —Server Components y Server Actions—, nunca desde el
 * navegador. Esa restricción es lo que permite guardar los tokens en cookies `httpOnly`:
 * si el JavaScript de la página pudiera leerlos, cualquier XSS se llevaría la sesión.
 *
 * Las reglas del juego y los límites de media se piden al backend en lugar de duplicarse
 * aquí: recalibrar el balance no debe exigir un despliegue del frontend.
 */

import "server-only";

import type { GameRules, Habit } from "./types";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
const PREFIJO = "/api/v1";

/** Error con el `code` estable que devuelve el backend, no solo el texto. */
export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly code: string = "error",
  ) {
    super(message);
    this.name = "ApiError";
  }

  get esNoAutorizado(): boolean {
    return this.status === 401;
  }
}

export class ApiUnreachableError extends ApiError {
  constructor(causa: unknown) {
    super(`No se pudo contactar con la API en ${API_URL}: ${String(causa)}`, 0, "sin_conexion");
    this.name = "ApiUnreachableError";
  }
}

type Opciones = {
  method?: "GET" | "POST" | "PATCH" | "PUT" | "DELETE";
  body?: unknown;
  token?: string | null;
  /** Cuerpo ya construido (subida de ficheros): se envía tal cual, sin cabecera JSON. */
  formData?: FormData;
};

export async function apiFetch<T>(path: string, opciones: Opciones = {}): Promise<T> {
  const { method = "GET", body, token, formData } = opciones;

  const headers: Record<string, string> = {};
  if (token) headers.Authorization = `Bearer ${token}`;
  if (body !== undefined) headers["Content-Type"] = "application/json";

  let respuesta: Response;
  try {
    respuesta = await fetch(`${API_URL}${path}`, {
      method,
      headers,
      body: formData ?? (body !== undefined ? JSON.stringify(body) : undefined),
      // Nada de esta API se cachea: son datos de una sola persona que cambian al
      // instante en que ella actúa. Un dato viejo aquí es peor que ninguno.
      cache: "no-store",
    });
  } catch (causa) {
    throw new ApiUnreachableError(causa);
  }

  if (respuesta.status === 204) return undefined as T;

  const texto = await respuesta.text();
  const datos = texto ? JSON.parse(texto) : null;

  if (!respuesta.ok) {
    throw new ApiError(mensajeDeError(datos), respuesta.status, datos?.code ?? "error");
  }
  return datos as T;
}

/**
 * Extrae un mensaje legible del cuerpo de error.
 *
 * FastAPI devuelve `detail` como cadena en los errores de dominio y como lista de
 * objetos en los de validación de Pydantic (422). Sin este aplanado, el formulario
 * enseñaría `[object Object]` justo cuando el usuario necesita saber qué campo falla.
 */
function mensajeDeError(datos: unknown): string {
  if (!datos || typeof datos !== "object") return "Ha ocurrido un error inesperado";
  const detail = (datos as { detail?: unknown }).detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    const mensajes = detail
      .map((e) => (typeof e?.msg === "string" ? e.msg.replace(/^Value error, /, "") : null))
      .filter(Boolean);
    if (mensajes.length > 0) return mensajes.join(". ");
  }
  return "Ha ocurrido un error inesperado";
}

/** Endpoints públicos, sin sesión. */
export const publicApi = {
  gameRules: () => apiFetch<GameRules>(`${PREFIJO}/meta/game-rules`),
  passwordPolicy: () =>
    apiFetch<{ min_length: number; max_bytes: number; min_signup_age: number }>(
      `${PREFIJO}/auth/password-policy`,
    ),
  /**
   * Con qué se puede entrar en este servidor (Fase 7). Lo decide el backend y no una
   * variable del frontend: las credenciales de Google viven allí, y dos sitios donde
   * escribir si el método existe son dos sitios que pueden discrepar — un botón que
   * lleva a un 409 es peor que no tener botón.
   */
  metodos: () => apiFetch<{ password: boolean; google: boolean }>(`${PREFIJO}/auth/metodos`),
};

export { API_URL, PREFIJO };
export type { Habit };
