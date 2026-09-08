/**
 * De dónde sale la dirección de la API.
 *
 * Este fichero existe por una avería concreta: el formulario de acceso enseñando "no se
 * pudo contactar con la API en http://localhost:8000" mientras la API estaba levantada y
 * escuchando en otro puerto. La causa no era la API sino el valor por defecto, escrito
 * tres veces a mano en tres ficheros, que no coincidía con el `.env` del proyecto.
 */

import { afterEach, describe, expect, it, vi } from "vitest";

/** Reimporta el módulo con ese entorno: la URL se resuelve al cargarlo, no al usarlo. */
async function con(entorno: Record<string, string>) {
  vi.resetModules();
  for (const [clave, valor] of Object.entries(entorno)) vi.stubEnv(clave, valor);
  return import("@/lib/entorno");
}

afterEach(() => {
  vi.unstubAllEnvs();
  vi.restoreAllMocks();
});

describe("la dirección de la API", () => {
  it("es la declarada en el entorno", async () => {
    const { API_URL } = await con({ NEXT_PUBLIC_API_URL: "https://api.kaizu.app" });

    expect(API_URL).toEqual("https://api.kaizu.app");
  });

  it("cae en el puerto local si no está, para que un clon recién hecho arranque", async () => {
    const aviso = vi.spyOn(console, "warn").mockImplementation(() => {});

    const { API_URL } = await con({ NEXT_PUBLIC_API_URL: "" });

    expect(API_URL).toEqual("http://localhost:8000");
    // El aviso es la mitad del arreglo: sin él, tener el `.env` en un puerto y el
    // frontend en otro no da señal ninguna hasta que alguien intenta entrar.
    expect(aviso).toHaveBeenCalledWith(expect.stringContaining("NEXT_PUBLIC_API_URL"));
  });

  it("se niega a construir el build de producción sin ella", async () => {
    vi.spyOn(console, "warn").mockImplementation(() => {});

    // En producción `localhost` es la garantía de que nada funciona. Mejor que el build
    // se pare a que se publique una aplicación que no puede hablar con su servidor.
    await expect(con({ NEXT_PUBLIC_API_URL: "", NODE_ENV: "production" })).rejects.toThrow(
      /NEXT_PUBLIC_API_URL/,
    );
  });
});

describe("los tres sitios que la usan", () => {
  it("hablan del mismo servidor por construcción", async () => {
    // Es la invariante que importa. El cliente decide a qué servidor se llama y la CSP
    // decide a cuál se puede llamar: si divergen, la aplicación arranca, se pinta entera
    // y el navegador bloquea las peticiones sin más rastro que una línea en su consola.
    const { API_URL } = await con({ NEXT_PUBLIC_API_URL: "https://api.kaizu.app" });
    const { API_URL: enElCliente } = await import("@/lib/api");
    const { politica } = await import("@/lib/csp");

    expect(enElCliente).toEqual(API_URL);
    expect(politica("n", false)).toContain(`connect-src 'self' ${API_URL}`);
  });

  it("y el proxy renueva el token contra ese mismo servidor", async () => {
    const { API_URL } = await con({ NEXT_PUBLIC_API_URL: "https://api.kaizu.app" });
    const { proxy } = await import("@/proxy");
    const { NextRequest } = await import("next/server");
    const fetchFalso = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValue(new Response(null, { status: 401 }));

    const peticion = new NextRequest(new URL("/dashboard", "https://kaizu.app"));
    peticion.cookies.set("kaizu_refresh", "r");
    await proxy(peticion);

    expect(String(fetchFalso.mock.calls[0][0])).toEqual(`${API_URL}/api/v1/auth/refresh`);
  });
});
