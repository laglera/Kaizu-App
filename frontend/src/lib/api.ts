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

import { API_URL, ESPERA_API_MS, ESPERA_OPCIONAL_MS } from "./entorno";
import type { Habit } from "./types";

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

/**
 * La API no contesta: está apagada, reiniciándose o no hay red hasta ella.
 *
 * Este error acaba pintado en la pantalla, porque las Server Actions devuelven el
 * mensaje del error al formulario. Por eso el texto está escrito para quien lo va a
 * leer y no para quien lo programó: `TypeError: fetch failed` no le dice nada a nadie,
 * y la URL de la API es un detalle interno que en producción no se enseña —dice dónde
 * vive el servidor a cualquiera que provoque el fallo—.
 *
 * El detalle técnico no se pierde: `apiFetch` lo registra en el log del servidor antes
 * de lanzar, que es donde sirve de algo. Y en desarrollo sí va en el mensaje, con la
 * causa más probable, porque ahí quien lo lee es quien puede arreglarlo.
 */
export class ApiUnreachableError extends ApiError {
  constructor(readonly causa: unknown) {
    super(mensajeSinConexion(), 0, "sin_conexion");
    this.name = "ApiUnreachableError";
  }
}

function mensajeSinConexion(): string {
  const generico = "No hemos podido conectar con el servidor. Inténtalo de nuevo en unos segundos.";
  if (process.env.NODE_ENV === "production") return generico;
  // En local el fallo casi siempre es el mismo —el frontend arrancado y la API no— y
  // decirlo aquí ahorra el rato de buscar en qué terminal falta algo.
  return `${generico} (La API no responde en ${API_URL}: ¿has arrancado \`make api\`?)`;
}

type Opciones = {
  method?: "GET" | "POST" | "PATCH" | "PUT" | "DELETE";
  body?: unknown;
  token?: string | null;
  /** Cuerpo ya construido (subida de ficheros): se envía tal cual, sin cabecera JSON. */
  formData?: FormData;
  /** Milisegundos antes de dar la API por perdida (ver `ESPERA_API_MS`). */
  espera?: number;
};

export async function apiFetch<T>(path: string, opciones: Opciones = {}): Promise<T> {
  const { method = "GET", body, token, formData, espera = ESPERA_API_MS } = opciones;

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
      // Una API que no contesta se trata igual que una que no está: sin esto, la página
      // espera hasta que Vercel mata la función y enseña su propio 504.
      signal: AbortSignal.timeout(espera),
    });
  } catch (causa) {
    // El detalle va al log del servidor y no a la pantalla: aquí es donde sirve, y es
    // lo único que queda del fallo cuando el mensaje que ve la persona es genérico.
    //
    // "No contesta" y "no está" se registran distinto porque se arreglan distinto: lo
    // primero es un servicio dormido o atascado en el arranque, lo segundo una URL mal
    // puesta o un servicio apagado.
    const agotada = causa instanceof DOMException && causa.name === "TimeoutError";
    console.error(
      agotada
        ? `[api] ${method} ${path}: ${API_URL} no ha contestado en ${espera / 1000} s`
        : `[api] ${method} ${path}: no se pudo contactar con ${API_URL}`,
      causa,
    );
    throw new ApiUnreachableError(causa);
  }

  if (respuesta.status === 204) return undefined as T;

  const texto = await respuesta.text();
  let datos: unknown = null;
  if (texto) {
    try {
      datos = JSON.parse(texto);
    } catch {
      // La API siempre contesta JSON, así que un cuerpo que no lo es no viene de ella:
      // viene de algo que se ha puesto en medio. La página de error de un proxy, un 502
      // del proveedor, un servicio dormido que devuelve HTML, o una URL que ni siquiera
      // apunta a la API. Sin este `catch`, `JSON.parse` lanza un `SyntaxError` que no es
      // `ApiError`, así que las Server Actions lo dejan escapar y la pantalla se queda
      // sin ningún mensaje: peor que un error, porque no hay nada que leer.
      console.error(
        `[api] ${method} ${path}: respuesta que no es JSON (HTTP ${respuesta.status})`,
        texto.slice(0, 300),
      );
      throw new ApiError(
        `El servidor ha contestado algo inesperado (HTTP ${respuesta.status}). Inténtalo de nuevo en unos segundos.`,
        respuesta.status,
        "respuesta_no_json",
      );
    }
  }

  if (!respuesta.ok) {
    const codigo = (datos as { code?: string } | null)?.code ?? "error";
    throw new ApiError(mensajeDeError(datos), respuesta.status, codigo);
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
    // Sin repetir: el mismo campo puede fallar en dos esquemas y leerse dos veces.
    const mensajes = [...new Set(detail.map(errorDeValidacion).filter(Boolean))];
    if (mensajes.length > 0) return mensajes.join(". ");
  }
  return "Ha ocurrido un error inesperado";
}

/**
 * Cómo se llama cada campo en una frase. Los que no estén aquí se nombran en genérico:
 * la lista es de lo que una persona escribe a mano, que es lo que puede salir mal.
 */
const CAMPOS: Record<string, string> = {
  nombre: "el nombre",
  criterio_exito: "el criterio de cuándo cuenta",
  descripcion: "la descripción",
  titulo: "el título",
  texto: "el texto",
  nota: "la nota",
  motivo: "el motivo",
  comentario: "el comentario",
  bio: "«Sobre ti»",
  display_name: "el nombre visible",
  username: "el usuario",
  email: "el correo",
  password: "la contraseña",
  metrica_nombre: "el nombre de la métrica",
  metrica_unidad: "la unidad",
  meta_metrica: "el objetivo",
};

/**
 * Un error de validación de Pydantic, en español.
 *
 * Los validadores propios del backend ya escriben su mensaje en español y llegan como
 * `value_error`. Los de tipo y longitud los redacta Pydantic, en inglés —«String should
 * have at least 3 characters»—, y son justo los que se disparan con un nombre que solo
 * tenía espacios. Esos se reescriben aquí con el nombre del campo.
 */
function errorDeValidacion(error: unknown): string | null {
  if (!error || typeof error !== "object") return null;
  const { type, msg, loc, ctx } = error as {
    type?: string;
    msg?: unknown;
    loc?: unknown[];
    ctx?: { min_length?: number; max_length?: number };
  };
  if (typeof msg !== "string") return null;

  const clave = Array.isArray(loc) ? String(loc.at(-1)) : "";
  const campo = CAMPOS[clave];
  const Campo = campo ? campo[0].toUpperCase() + campo.slice(1) : "Un campo";

  // `EmailStr` también responde con `value_error`, pero el texto lo redacta él, en inglés.
  // Un `ana@gmail` sin `.com` pasa la validación del navegador y acaba aquí.
  if (msg.startsWith("value is not a valid email address")) {
    return "Ese correo no es válido: revisa lo que va después de la @";
  }

  switch (type) {
    case undefined:
    case "value_error":
    case "assertion_error":
      return msg.replace(/^(Value|Assertion) error, /, "");
    case "missing":
      return campo ? `Falta ${campo}` : "Falta un dato obligatorio";
    case "string_too_short":
      return ctx?.min_length && ctx.min_length > 1
        ? `${Campo} necesita al menos ${ctx.min_length} caracteres`
        : campo
          ? `Falta ${campo}`
          : "Falta un dato obligatorio";
    case "string_too_long":
      return `${Campo} admite como mucho ${ctx?.max_length ?? "unos pocos"} caracteres`;
    default:
      return campo ? `Revisa ${campo}: el valor no es válido` : "Hay un dato que no es válido";
  }
}

/**
 * Endpoints públicos, sin sesión.
 *
 * Todos con la espera corta: quien los llama durante el render tiene un valor de respaldo
 * por si fallan, y la pantalla de acceso no puede quedarse en blanco un minuto porque la
 * API esté despertando (ver `ESPERA_OPCIONAL_MS`).
 */
const opcional = { espera: ESPERA_OPCIONAL_MS };

export const publicApi = {
  passwordPolicy: () =>
    apiFetch<{ min_length: number; max_bytes: number; min_signup_age: number }>(
      `${PREFIJO}/auth/password-policy`,
      opcional,
    ),
  /**
   * Con qué se puede entrar en este servidor (Fase 7). Lo decide el backend y no una
   * variable del frontend: las credenciales de Google viven allí, y dos sitios donde
   * escribir si el método existe son dos sitios que pueden discrepar — un botón que
   * lleva a un 409 es peor que no tener botón.
   */
  metodos: () =>
    apiFetch<{ password: boolean; google: boolean }>(`${PREFIJO}/auth/metodos`, opcional),
};

export { API_URL, PREFIJO };
export type { Habit };
