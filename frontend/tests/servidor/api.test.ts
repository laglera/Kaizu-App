/**
 * El cliente de la API.
 *
 * Lo que se prueba aquí es la traducción: qué llega al `fetch` y en qué se convierte lo
 * que vuelve. El aplanado de errores de Pydantic tiene test propio porque es la
 * diferencia entre que un formulario diga qué campo falla o enseñe `[object Object]`.
 */

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError, ApiUnreachableError, apiFetch } from "@/lib/api";

/**
 * Hace que `fetch` conteste eso. Construye un `Response` nuevo en cada llamada y no
 * devuelve siempre el mismo: un cuerpo solo se puede leer una vez, y reutilizarlo hace
 * fallar al segundo `apiFetch` con un error que no tiene que ver con lo que se prueba.
 */
function contesta(cuerpo: unknown, { status = 200 } = {}) {
  const texto = cuerpo === undefined ? null : JSON.stringify(cuerpo);
  vi.mocked(globalThis.fetch).mockImplementation(async () => new Response(texto, { status }));
}

/** Los argumentos con los que se llamó a `fetch`, en orden. */
function llamadas() {
  return vi.mocked(globalThis.fetch).mock.calls;
}

/**
 * Ejecuta la llamada y devuelve el error que lanzó, ya tipado.
 *
 * `catch` entrega un `unknown`, que es lo correcto, pero obliga a estrechar el tipo en
 * cada aserción. Como aquí todo lo que puede lanzar `apiFetch` es un `ApiError`, se
 * estrecha una vez y en un sitio.
 */
async function elErrorDe(llamada: Promise<unknown>): Promise<ApiError> {
  return llamada.then(
    () => {
      throw new Error("Se esperaba un error y la llamada salió bien");
    },
    (error: ApiError) => error,
  );
}

beforeEach(() => {
  vi.spyOn(globalThis, "fetch");
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("apiFetch", () => {
  it("pide a la URL de la API y devuelve el cuerpo ya parseado", async () => {
    contesta({ nivel: 3 });

    await expect(apiFetch("/api/v1/progreso")).resolves.toEqual({ nivel: 3 });

    const [url, opciones] = llamadas()[0];
    expect(String(url)).toEqual("http://localhost:8000/api/v1/progreso");
    expect(opciones?.method).toEqual("GET");
  });

  it("nunca cachea: un dato viejo de una sola persona es peor que ninguno", async () => {
    contesta({});

    await apiFetch("/api/v1/dia");

    expect(llamadas()[0][1]?.cache).toEqual("no-store");
  });

  it("manda el token como Bearer cuando lo hay, y no manda cabecera cuando no", async () => {
    contesta({});

    await apiFetch("/x", { token: "abc123" });
    await apiFetch("/x", { token: null });

    expect(llamadas()[0][1]?.headers).toMatchObject({ Authorization: "Bearer abc123" });
    expect(llamadas()[1][1]?.headers).not.toHaveProperty("Authorization");
  });

  it("serializa el cuerpo a JSON y declara el tipo", async () => {
    contesta({});

    await apiFetch("/x", { method: "POST", body: { a: 1 } });

    const opciones = llamadas()[0][1];
    expect(opciones?.body).toEqual('{"a":1}');
    expect(opciones?.headers).toMatchObject({ "Content-Type": "application/json" });
  });

  it("manda el FormData tal cual, sin cabecera JSON", async () => {
    contesta({});
    const formData = new FormData();
    formData.append("file", new Blob(["x"]), "foto.jpg");

    await apiFetch("/x", { method: "PUT", formData });

    const opciones = llamadas()[0][1];
    expect(opciones?.body).toBe(formData);
    // Ponerla a mano rompe la subida: sin el `boundary` que el navegador calcula, el
    // backend no sabe dónde empieza el fichero.
    expect(opciones?.headers).not.toHaveProperty("Content-Type");
  });

  it("devuelve indefinido en un 204 en vez de intentar parsear un cuerpo vacío", async () => {
    contesta(undefined, { status: 204 });

    await expect(apiFetch("/x", { method: "DELETE" })).resolves.toBeUndefined();
  });

  it("convierte la API caída en un error propio y no en un fallo de red suelto", async () => {
    vi.mocked(globalThis.fetch).mockRejectedValue(new TypeError("fetch failed"));

    const error = await elErrorDe(apiFetch("/x"));

    expect(error).toBeInstanceOf(ApiUnreachableError);
    expect(error.status).toEqual(0);
    expect(error.code).toEqual("sin_conexion");
    // El mensaje nombra la URL: el fallo típico en local es tener el backend apagado.
    expect(error.message).toContain("http://localhost:8000");
  });
});

describe("los errores que devuelve el backend", () => {
  it("conservan el código estable, no solo el texto", async () => {
    contesta({ detail: "No te quedan monedas", code: "saldo_insuficiente" }, { status: 409 });

    const error = await elErrorDe(apiFetch("/x"));

    expect(error).toBeInstanceOf(ApiError);
    expect(error.status).toEqual(409);
    expect(error.code).toEqual("saldo_insuficiente");
    expect(error.message).toEqual("No te quedan monedas");
  });

  it("marcan el 401 aparte, que es lo que dispara la vuelta a /entrar", async () => {
    contesta({ detail: "Token caducado" }, { status: 401 });

    const error = await elErrorDe(apiFetch("/x"));

    expect(error.esNoAutorizado).toBe(true);
    expect(error.code).toEqual("error");
  });

  it("aplanan la lista de validación de Pydantic a una frase legible", async () => {
    contesta(
      {
        detail: [
          { loc: ["body", "password"], msg: "Value error, La contraseña es demasiado corta" },
          { loc: ["body", "email"], msg: "Value error, No parece un correo" },
        ],
      },
      { status: 422 },
    );

    const error = await elErrorDe(apiFetch("/x"));

    // El prefijo `Value error, ` lo pone Pydantic y no significa nada para quien lee.
    expect(error.message).toEqual("La contraseña es demasiado corta. No parece un correo");
  });

  it("caen en un mensaje genérico cuando el cuerpo no dice nada útil", async () => {
    for (const cuerpo of [null, {}, { detail: [] }, { detail: [{ sin_msg: 1 }] }, "texto suelto"]) {
      contesta(cuerpo, { status: 500 });

      const error = await elErrorDe(apiFetch("/x"));

      expect(error.message).toEqual("Ha ocurrido un error inesperado");
    }
  });
});
