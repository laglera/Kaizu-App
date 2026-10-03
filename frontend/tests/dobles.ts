/**
 * Los dobles que comparten varias suites.
 *
 * Están aquí y no repetidos en cada fichero porque las piezas de Next que hay que
 * sustituir —el almacén de cookies, el `redirect` que funciona lanzando— tienen un
 * comportamiento con truco, y escribirlo mal en un solo sitio es un test que miente.
 */

import { expect, vi } from "vitest";

export type CookieGuardada = { value: string; opciones: Record<string, unknown> };

/**
 * Un almacén de cookies con la misma API que el de `next/headers`.
 *
 * Se prefiere a espías sueltos porque estas funciones se prueban en pareja —se guarda y
 * se lee, se toma y ya no está— y con `vi.fn()` habría que escribir a mano lo que un
 * almacén de verdad hace solo.
 */
export function almacenDeCookies() {
  const cookies = new Map<string, CookieGuardada>();
  return {
    cookies,
    get: (nombre: string) =>
      cookies.has(nombre) ? { name: nombre, value: cookies.get(nombre)!.value } : undefined,
    set: (nombre: string, value: string, opciones: Record<string, unknown> = {}) => {
      cookies.set(nombre, { value, opciones });
    },
    delete: (nombre: string) => cookies.delete(nombre),
  };
}

/**
 * Las cookies que quedan de la sesión. La de la escena de fondo no cuenta: salir la
 * cambia por otra en vez de borrarla (ADR-044), y no dice nada de si se está dentro.
 */
export function cookiesDeSesion(store: ReturnType<typeof almacenDeCookies>): string[] {
  return [...store.cookies.keys()].filter((nombre) => nombre !== "kaizu_escena");
}

/**
 * El error que lanza el `redirect` de Next.
 *
 * Redirigir en Next no devuelve: lanza una excepción de control que el framework captura
 * más arriba. Un doble que solo anote la llamada y siga dejaría correr el código que
 * viene después del `redirect`, que en producción no se ejecuta nunca.
 */
export class Redireccion extends Error {
  constructor(readonly destino: string) {
    super(`redirect(${destino})`);
    this.name = "Redireccion";
  }
}

export const redirect = vi.fn((destino: string) => {
  throw new Redireccion(destino);
});

/**
 * Ejecuta la acción y afirma que terminó redirigiendo a `destino`.
 *
 * Que una acción redirija en vez de devolver un estado no es un detalle: es la
 * diferencia entre que el formulario se quede pintado con un mensaje o que la persona
 * acabe en otra pantalla.
 */
export async function esperarRedireccion(accion: Promise<unknown>, destino: string) {
  const resultado = await accion.then(
    (valor) => ({ valor }),
    (error: unknown) => ({ error }),
  );

  if (!("error" in resultado)) {
    expect.unreachable(`Se esperaba una redirección a ${destino} y devolvió un estado`);
  }
  if (!(resultado.error instanceof Redireccion)) throw resultado.error;
  expect(resultado.error.destino).toEqual(destino);
}

/** Hace que `fetch` conteste eso, con un `Response` nuevo en cada llamada. */
export function contesta(cuerpo: unknown, { status = 200 } = {}) {
  const texto = cuerpo === undefined ? null : JSON.stringify(cuerpo);
  vi.mocked(globalThis.fetch).mockImplementation(async () => new Response(texto, { status }));
}

/**
 * Encola una respuesta distinta por llamada, en orden.
 *
 * Hace falta donde una sola acción llama al backend más de una vez —crear la cuenta son
 * un alta y un login— y hay que poder hacer fallar la segunda y no la primera.
 */
export function contestaPorTurnos(...respuestas: Array<{ cuerpo?: unknown; status?: number }>) {
  let turno = 0;
  vi.mocked(globalThis.fetch).mockImplementation(async () => {
    const { cuerpo, status = 200 } = respuestas[Math.min(turno++, respuestas.length - 1)];
    return new Response(cuerpo === undefined ? null : JSON.stringify(cuerpo), { status });
  });
}

/**
 * Hace que la API esté caída, como cuando el backend no está arrancado.
 *
 * Silencia de paso el `console.error` con el que `apiFetch` registra el detalle
 * técnico: en estos tests el fallo es a propósito, y sin esto la salida se llena de
 * pilas de llamadas que parecen problemas y no lo son. Devuelve el espía para poder
 * comprobar que ese registro se hace, que es lo único que queda del fallo cuando el
 * mensaje que ve la persona es genérico.
 */
export function apiCaida(causa: unknown = new TypeError("fetch failed")) {
  vi.mocked(globalThis.fetch).mockRejectedValue(causa);
  return vi.spyOn(console, "error").mockImplementation(() => {});
}

/**
 * Una API que acepta la conexión y no contesta nunca.
 *
 * Es distinta de `apiCaida` y es la que tumbó `/entrar` en producción: Render retiene la
 * petición mientras el servicio arranca, y si no llega a arrancar no la suelta. El único
 * modo de salir es el `signal` del `fetch`, así que el doble lo respeta y nada más.
 *
 * Las esperas reales son de segundos; aquí se acortan a `ms` para que el test no las
 * sufra, y se devuelve el espía para comprobar cuánto se pidió esperar.
 */
export function apiMuda(ms = 5) {
  const timeout = AbortSignal.timeout.bind(AbortSignal);
  const espera = vi.spyOn(AbortSignal, "timeout").mockImplementation(() => timeout(ms));
  vi.mocked(globalThis.fetch).mockImplementation(
    (_url, init) =>
      new Promise((_resolve, reject) => {
        init?.signal?.addEventListener("abort", () => reject(init.signal!.reason));
      }),
  );
  vi.spyOn(console, "error").mockImplementation(() => {});
  return espera;
}

/** Los argumentos con los que se llamó a `fetch`, en orden. */
export function llamadas() {
  return vi.mocked(globalThis.fetch).mock.calls;
}

/** El cuerpo JSON que se mandó en la llamada número `indice`. */
export function cuerpoEnviado(indice = 0): Record<string, unknown> {
  return JSON.parse(String(llamadas()[indice][1]?.body));
}

/** Un `FormData` a partir de un objeto, que es como se escriben en los tests. */
export function formulario(campos: Record<string, string>): FormData {
  const datos = new FormData();
  for (const [nombre, valor] of Object.entries(campos)) datos.append(nombre, valor);
  return datos;
}
