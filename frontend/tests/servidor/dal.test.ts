/**
 * La capa de acceso a datos con sesión.
 *
 * Su trabajo no es pedir datos —eso lo hace `apiFetch`— sino decidir qué significa cada
 * fallo. Un 401 es "vuelve a /entrar"; un 404 en el compañero es "aún no tienes"; un 403
 * en la tienda es "tu cuenta está a cero de vida". Confundir cualquiera de los tres
 * convierte un estado normal en una pantalla de error, o al revés: enseña una pantalla
 * vacía donde hacía falta echar a alguien fuera.
 */

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { almacenDeCookies, contesta, esperarRedireccion, llamadas, redirect } from "../dobles";

let store: ReturnType<typeof almacenDeCookies>;

vi.mock("next/headers", () => ({ cookies: async () => store }));
vi.mock("next/navigation", () => ({ redirect }));

const TOKENS = {
  access_token: "access-abc",
  refresh_token: "refresh-xyz",
  token_type: "bearer",
  expires_in: 1800,
};

/**
 * El DAL entero está envuelto en `cache()` de React, que memoriza por petición. Entre
 * tests hay que olvidar los módulos o el segundo test lee la respuesta del primero.
 */
async function dal() {
  vi.resetModules();
  return import("@/lib/dal");
}

async function conSesion() {
  vi.resetModules();
  const { guardarSesion } = await import("@/lib/session");
  await guardarSesion(TOKENS);
}

beforeEach(() => {
  store = almacenDeCookies();
  redirect.mockClear();
  vi.spyOn(globalThis, "fetch");
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("sin sesión", () => {
  it("no llega a llamar al backend: manda a /entrar directamente", async () => {
    const { getHabitos } = await dal();

    await esperarRedireccion(getHabitos(), "/entrar");

    expect(globalThis.fetch).not.toHaveBeenCalled();
  });

  it("el perfil también", async () => {
    const { getUsuario } = await dal();

    await esperarRedireccion(getUsuario(), "/entrar");
  });
});

describe("con la sesión caducada entre el proxy y la llamada", () => {
  it("vuelve a /entrar en vez de reventar la pantalla", async () => {
    await conSesion();
    const { getDia } = await dal();
    contesta({ detail: "Token caducado" }, { status: 401 });

    // `proxy.ts` reintentará el refresh en esa navegación y, si sigue vivo, la persona
    // vuelve a su sitio sin escribir la contraseña.
    await esperarRedireccion(getDia(), "/entrar");
  });

  it("el perfil también, que es el que valida la sesión de verdad", async () => {
    await conSesion();
    const { getUsuario } = await dal();
    contesta({ detail: "Token caducado" }, { status: 401 });

    await esperarRedireccion(getUsuario(), "/entrar");
  });

  it("pero un 500 no se disfraza de sesión caducada", async () => {
    await conSesion();
    const { getDia } = await dal();
    contesta({ detail: "Boom" }, { status: 500 });

    // Mandar a /entrar por un fallo del servidor es esconder la avería y dejar a la
    // persona dando vueltas por la pantalla de acceso con una sesión perfectamente válida.
    await expect(getDia()).rejects.toThrow("Boom");
    expect(redirect).not.toHaveBeenCalled();
  });
});

describe("el tema del layout raíz", () => {
  it("cae en el tema libre sin sesión, sin redirigir", async () => {
    const { getTema } = await dal();

    // Este layout envuelve también las pantallas sin sesión y la boleta pública: si
    // redirigiera, no se podría abrir ninguna.
    await expect(getTema()).resolves.toEqual("kaizu");
    expect(redirect).not.toHaveBeenCalled();
  });

  it("cae en el tema libre si la API no contesta", async () => {
    await conSesion();
    const { getTema } = await dal();
    vi.mocked(globalThis.fetch).mockRejectedValue(new TypeError("fetch failed"));

    await expect(getTema()).resolves.toEqual("kaizu");
  });

  it("usa el tema del perfil cuando lo hay", async () => {
    await conSesion();
    const { getTema } = await dal();
    contesta({ tema: "ciruela" });

    await expect(getTema()).resolves.toEqual("ciruela");
  });

  it("pide exactamente lo mismo que el perfil, que es lo que permite deduplicarlo", async () => {
    await conSesion();
    const { getTema, getUsuario } = await dal();
    contesta({ tema: "indigo", username: "ana" });

    await Promise.all([getTema(), getUsuario()]);

    // El layout raíz y el de la aplicación piden el perfil por separado, y `cache()` los
    // funde en una sola llamada al backend. La fusión no se puede afirmar desde aquí
    // —`cache()` solo memoriza dentro del render de Next, y esto no es un render— pero
    // sí su condición: que las dos pidan la misma URL con el mismo token. En cuanto una
    // de las dos deje de hacerlo, dejarán de compartir respuesta sin que nada falle.
    const [primera, segunda] = llamadas();
    expect(String(primera[0])).toMatch(/\/users\/me$/);
    expect(String(segunda[0])).toEqual(String(primera[0]));
    expect(segunda[1]?.headers).toEqual(primera[1]?.headers);
  });
});

describe("los estados que no son errores", () => {
  it("no tener compañero es null, no una excepción", async () => {
    await conSesion();
    const { getDiaDelCompanero } = await dal();
    contesta({ detail: "Sin compañero" }, { status: 404 });

    await expect(getDiaDelCompanero()).resolves.toBeNull();
  });

  it("no estar en ningún clan es null", async () => {
    await conSesion();
    const { getDiaDelClan } = await dal();
    contesta({ detail: "Sin clan" }, { status: 404 });

    await expect(getDiaDelClan()).resolves.toBeNull();
  });

  it("no tener tablón es null", async () => {
    await conSesion();
    const { getTablon } = await dal();
    contesta({ detail: "Sin clan" }, { status: 404 });

    await expect(getTablon()).resolves.toBeNull();
  });

  it("la cuenta bloqueada deja la tienda en null, con su propio mensaje en pantalla", async () => {
    await conSesion();
    const { getTienda } = await dal();
    contesta({ detail: "Cuenta bloqueada" }, { status: 403 });

    await expect(getTienda()).resolves.toBeNull();
  });

  it("y el descanso igual", async () => {
    await conSesion();
    const { getDescanso } = await dal();
    contesta({ detail: "Cuenta bloqueada" }, { status: 403 });

    await expect(getDescanso()).resolves.toBeNull();
  });

  it("pero un 404 en el clan no se traga un 500 del mismo endpoint", async () => {
    await conSesion();
    const { getDiaDelClan } = await dal();
    contesta({ detail: "Boom" }, { status: 500 });

    await expect(getDiaDelClan()).rejects.toThrow("Boom");
  });

  it("y un 403 en la tienda no se traga un 404", async () => {
    await conSesion();
    const { getTienda } = await dal();
    contesta({ detail: "No existe" }, { status: 404 });

    await expect(getTienda()).rejects.toThrow("No existe");
  });
});

describe("los parámetros de las ventanas de tiempo", () => {
  it("la boleta pide 30 días por defecto y los que le pidan si no", async () => {
    await conSesion();
    const { getBoleta } = await dal();
    contesta({});

    await getBoleta();
    await getBoleta(90);

    expect(String(llamadas()[0][0])).toContain("/boleta?dias=30");
    expect(String(llamadas()[1][0])).toContain("/boleta?dias=90");
  });

  it("la analítica pide 90 por defecto", async () => {
    await conSesion();
    const { getAnalitica } = await dal();
    contesta({});

    await getAnalitica();

    expect(String(llamadas()[0][0])).toContain("/analitica?dias=90");
  });

  it("los hábitos no traen los archivados salvo que se pidan", async () => {
    await conSesion();
    const { getHabitos } = await dal();
    contesta([]);

    await getHabitos();
    await getHabitos(true);

    expect(String(llamadas()[0][0])).toMatch(/\/habits$/);
    expect(String(llamadas()[1][0])).toContain("incluir_archivados=true");
  });
});

describe("la clave de push", () => {
  it("se pide sin sesión: va incrustada en el bundle del navegador", async () => {
    const { getClavePush } = await dal();
    contesta({ clave: "BPabc" });

    await expect(getClavePush()).resolves.toEqual({ clave: "BPabc" });
    expect(llamadas()[0][1]?.headers).not.toHaveProperty("Authorization");
  });
});
