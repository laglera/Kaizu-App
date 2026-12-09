/**
 * El cliente de la API.
 *
 * Lo que se prueba aquí es la traducción: qué llega al `fetch` y en qué se convierte lo
 * que vuelve. El aplanado de errores de Pydantic tiene test propio porque es la
 * diferencia entre que un formulario diga qué campo falla o enseñe `[object Object]`.
 */

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { apiCaida, apiMuda } from "../dobles";

import { ApiError, ApiUnreachableError, apiFetch, publicApi } from "@/lib/api";
import { ESPERA_API_MS, ESPERA_OPCIONAL_MS } from "@/lib/entorno";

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

    await expect(apiFetch("/api/v1/dia")).resolves.toEqual({ nivel: 3 });

    const [url, opciones] = llamadas()[0];
    expect(String(url)).toEqual("http://localhost:8000/api/v1/dia");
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
    apiCaida();

    const error = await elErrorDe(apiFetch("/x"));

    expect(error).toBeInstanceOf(ApiUnreachableError);
    expect(error.status).toEqual(0);
    expect(error.code).toEqual("sin_conexion");
  });

  it("dice a la persona qué ha pasado, no qué excepción lanzó `fetch`", async () => {
    apiCaida();

    const error = await elErrorDe(apiFetch("/x"));

    // Este mensaje acaba pintado en el formulario: `TypeError: fetch failed` no le dice
    // nada a nadie, y enseñarlo es lo que convierte una API reiniciándose en una
    // pantalla que parece rota.
    expect(error.message).toContain("No hemos podido conectar con el servidor");
    expect(error.message).not.toContain("TypeError");
    expect(error.message).not.toContain("fetch failed");
  });

  it("en desarrollo apunta a la causa más probable, que es el backend apagado", async () => {
    apiCaida();

    const error = await elErrorDe(apiFetch("/x"));

    expect(error.message).toContain("http://localhost:8000");
    expect(error.message).toContain("make api");
  });

  it("en producción no filtra dónde vive la API", async () => {
    vi.stubEnv("NODE_ENV", "production");
    vi.stubEnv("NEXT_PUBLIC_API_URL", "https://api.kaizu.app");
    vi.resetModules();
    const { apiFetch: enProduccion } = await import("@/lib/api");
    apiCaida();

    const error = await elErrorDe(enProduccion("/x"));

    // La URL es un detalle interno: enseñarla se lo cuenta a cualquiera que provoque el
    // fallo, y quien lo lee ahí no puede hacer nada con ella.
    expect(error.message).not.toContain("api.kaizu.app");
    expect(error.message).not.toContain("make api");
    expect(error.message).toContain("No hemos podido conectar con el servidor");
    vi.unstubAllEnvs();
  });

  it("no se queda esperando a una API que acepta la conexión y no contesta", async () => {
    // Sin límite, la página espera hasta que Vercel mata la función y la persona ve el 504
    // del hosting en vez de la pantalla de acceso: así se cayó `/entrar` en producción.
    apiMuda();

    const error = await elErrorDe(apiFetch("/x"));

    expect(error).toBeInstanceOf(ApiUnreachableError);
    expect(error.message).toContain("No hemos podido conectar con el servidor");
  });

  it("espera por defecto lo que tarda Render en despertar, y no más", async () => {
    const espera = apiMuda();

    await elErrorDe(apiFetch("/x"));

    expect(espera).toHaveBeenCalledWith(ESPERA_API_MS);
    expect(ESPERA_API_MS).toBeGreaterThanOrEqual(50_000);
    // Por debajo del límite de la función de Vercel, con margen para lo que venga detrás:
    // la respuesta tiene que darla Kaizu y no el hosting.
    expect(ESPERA_API_MS).toBeLessThanOrEqual(90_000);
  });

  it("dice en el log que la API no contestó, que no es lo mismo que no estar", async () => {
    apiMuda();

    await elErrorDe(apiFetch("/api/v1/auth/metodos"));

    expect(console.error).toHaveBeenCalledWith(
      expect.stringContaining("no ha contestado"),
      expect.anything(),
    );
  });

  it("no espera un minuto por lo que la página puede pintar sin ello", async () => {
    // Las dos tienen un valor de respaldo donde se usan: la pantalla de acceso se pinta
    // igual, y la petición cortada ya ha despertado la API para cuando se envíe el formulario.
    const espera = apiMuda();

    for (const llamada of [publicApi.metodos, publicApi.passwordPolicy]) {
      await elErrorDe(llamada());
    }

    expect(espera.mock.calls).toEqual([[ESPERA_OPCIONAL_MS], [ESPERA_OPCIONAL_MS]]);
  });

  it("registra el detalle técnico en el servidor, que es donde sirve", async () => {
    const log = apiCaida(new TypeError("fetch failed"));

    await elErrorDe(apiFetch("/api/v1/auth/login", { method: "POST", body: {} }));

    // Si el mensaje de pantalla es genérico, este registro es lo único que queda del
    // fallo: sin él, una API caída en producción no dejaría rastro en ninguna parte.
    expect(log).toHaveBeenCalledWith(
      expect.stringContaining("POST /api/v1/auth/login"),
      expect.any(TypeError),
    );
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

  it("traducen los mensajes que redacta Pydantic, que llegan en inglés", async () => {
    // Lo que contesta el backend a un nombre que solo tenía espacios: el formulario lo
    // recorta, el campo llega vacío y Pydantic lo dice en su idioma, dos veces.
    contesta(
      {
        detail: [
          {
            type: "string_too_short",
            loc: ["body", "nombre"],
            msg: "String should have at least 3 characters",
            ctx: { min_length: 3 },
          },
          {
            type: "string_too_short",
            loc: ["body", "nombre"],
            msg: "String should have at least 3 characters",
            ctx: { min_length: 3 },
          },
          {
            type: "string_too_long",
            loc: ["body", "nota"],
            msg: "String should have at most 280 characters",
            ctx: { max_length: 280 },
          },
          { type: "missing", loc: ["body", "criterio_exito"], msg: "Field required" },
          { type: "decimal_parsing", loc: ["body", "x"], msg: "Input should be a valid decimal" },
        ],
      },
      { status: 422 },
    );

    const error = await elErrorDe(apiFetch("/x"));

    expect(error.message).toEqual(
      "El nombre necesita al menos 3 caracteres. " +
        "La nota admite como mucho 280 caracteres. " +
        "Falta el criterio de cuándo cuenta. " +
        "Hay un dato que no es válido",
    );
  });

  it("dicen en castellano que el correo no vale, aunque Pydantic lo diga en inglés", async () => {
    // `ana@gmail` pasa la validación del navegador, que no exige un punto tras la @, y
    // `EmailStr` la rechaza con un `value_error` redactado por él.
    contesta(
      {
        detail: [
          {
            type: "value_error",
            loc: ["body", "email"],
            msg: "value is not a valid email address: The part after the @-sign is not valid. It should have a period.",
          },
        ],
      },
      { status: 422 },
    );

    const error = await elErrorDe(apiFetch("/x"));

    expect(error.message).toEqual("Ese correo no es válido: revisa lo que va después de la @");
  });

  it("caen en un mensaje genérico cuando el cuerpo no dice nada útil", async () => {
    for (const cuerpo of [null, {}, { detail: [] }, { detail: [{ sin_msg: 1 }] }, "texto suelto"]) {
      contesta(cuerpo, { status: 500 });

      const error = await elErrorDe(apiFetch("/x"));

      expect(error.message).toEqual("Ha ocurrido un error inesperado");
    }
  });
});

describe("una respuesta que no es JSON", () => {
  it("se convierte en un error con mensaje, no en una pantalla muda", async () => {
    // Es lo que devuelve algo que se ha puesto en medio: la página de error de un proxy,
    // un 502 del proveedor, o una URL que ni siquiera apunta a la API. Sin este trato,
    // `JSON.parse` lanza un `SyntaxError` que no es `ApiError`, las Server Actions lo
    // dejan escapar y el formulario se queda sin nada que enseñar.
    const log = vi.spyOn(console, "error").mockImplementation(() => {});
    vi.mocked(globalThis.fetch).mockImplementation(
      async () => new Response("<html>Not Found</html>", { status: 404 }),
    );

    const error = await elErrorDe(apiFetch("/x"));

    expect(error).toBeInstanceOf(ApiError);
    expect(error.code).toEqual("respuesta_no_json");
    expect(error.status).toEqual(404);
    expect(error.message).toContain("HTTP 404");
    expect(log).toHaveBeenCalled();
  });

  it("tampoco se traga una respuesta rota con código de éxito", async () => {
    vi.spyOn(console, "error").mockImplementation(() => {});
    vi.mocked(globalThis.fetch).mockImplementation(
      async () => new Response("no soy json", { status: 200 }),
    );

    const error = await elErrorDe(apiFetch("/x"));

    expect(error.code).toEqual("respuesta_no_json");
  });

  it("no registra el cuerpo entero: una página de error puede ser enorme", async () => {
    const log = vi.spyOn(console, "error").mockImplementation(() => {});
    vi.mocked(globalThis.fetch).mockImplementation(
      async () => new Response("x".repeat(5000), { status: 502 }),
    );

    await elErrorDe(apiFetch("/x"));

    expect(String(log.mock.calls[0][1]).length).toBeLessThanOrEqual(300);
  });
});
