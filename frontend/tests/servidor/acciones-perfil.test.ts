/**
 * El consentimiento de evidencia y el borrado de cuenta (ADR-038, ADR-044).
 *
 * El borrado tiene dos caminos porque una cuenta abierta con Google no tiene contraseña
 * que pedir, y la Fase 7 la dejó sin salida: un derecho del RGPD detrás de un trámite
 * imposible. Lo que se prueba aquí es que cada cuenta usa la prueba que tiene, que la
 * confirmación escrita se exige **antes** de salir hacia Google —al volver ya no habría
 * dónde pedirla— y que ningún camino borra la sesión sin haber borrado la cuenta.
 */

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import {
  almacenDeCookies,
  cookiesDeSesion,
  contesta,
  cuerpoEnviado,
  esperarRedireccion,
  formulario,
  llamadas,
  redirect,
} from "../dobles";

let store: ReturnType<typeof almacenDeCookies>;

vi.mock("next/headers", () => ({ cookies: async () => store }));
vi.mock("next/navigation", () => ({ redirect }));
vi.mock("next/cache", () => ({ refresh: vi.fn() }));

const TOKENS = {
  access_token: "access-abc",
  refresh_token: "refresh-xyz",
  token_type: "bearer",
  expires_in: 1800,
};

async function conSesion() {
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

describe("el consentimiento de evidencia", () => {
  it("manda solo ese campo, para no pisar el resto del perfil", async () => {
    const { cambiarConsentimientoEvidencia } = await import("@/lib/actions/profile");
    await conSesion();
    contesta({});

    await expect(cambiarConsentimientoEvidencia(false)).resolves.toEqual({});

    expect(llamadas()[0][1]?.method).toBe("PATCH");
    expect(cuerpoEnviado()).toEqual({ consiente_evidencia: false });
  });

  it("enseña el error del backend en vez de reventar", async () => {
    const { cambiarConsentimientoEvidencia } = await import("@/lib/actions/profile");
    await conSesion();
    contesta({ detail: "No se pudo" }, { status: 400 });

    await expect(cambiarConsentimientoEvidencia(true)).resolves.toEqual({ error: "No se pudo" });
  });
});

describe("borrar la cuenta con contraseña", () => {
  const CONFIRMADO = { password: "s3cr3ta", confirmacion: "BORRAR" };

  it("borra, cierra la sesión y lo dice al volver a /entrar", async () => {
    const { borrarCuenta } = await import("@/lib/actions/profile");
    await conSesion();
    contesta(undefined, { status: 204 });

    await esperarRedireccion(borrarCuenta({}, formulario(CONFIRMADO)), "/entrar?cuenta_borrada=1");

    expect(llamadas()[0][1]?.method).toEqual("DELETE");
    expect(cuerpoEnviado()).toEqual({ password: "s3cr3ta" });
    expect(cookiesDeSesion(store)).toEqual([]);
  });

  it("exige la palabra escrita en mayúsculas y nada parecido", async () => {
    const { borrarCuenta } = await import("@/lib/actions/profile");

    for (const confirmacion of ["borrar", "Borrar", "BORRAR ", "SI", ""]) {
      const estado = await borrarCuenta({}, formulario({ password: "s3cr3ta", confirmacion }));
      expect(estado.error).toEqual("Escribe BORRAR en mayúsculas para confirmar");
    }
    expect(globalThis.fetch).not.toHaveBeenCalled();
  });

  it("pide la contraseña antes que la confirmación escrita", async () => {
    const { borrarCuenta } = await import("@/lib/actions/profile");

    expect(await borrarCuenta({}, formulario({ password: "", confirmacion: "BORRAR" }))).toEqual({
      error: "Escribe tu contraseña para confirmar",
    });
    expect(globalThis.fetch).not.toHaveBeenCalled();
  });

  it("deja la sesión intacta si el backend rechaza la contraseña", async () => {
    const { borrarCuenta } = await import("@/lib/actions/profile");
    await conSesion();
    contesta({ detail: "La contraseña no es correcta" }, { status: 400 });

    const estado = await borrarCuenta({}, formulario(CONFIRMADO));

    // Cerrar la sesión sin haber borrado la cuenta dejaría a la persona fuera creyendo
    // que su cuenta ya no existe.
    expect(estado).toEqual({ error: "La contraseña no es correcta" });
    expect(store.cookies.get("kaizu_access")).toBeDefined();
    expect(redirect).not.toHaveBeenCalled();
  });
});

describe("borrar la cuenta que solo tiene Google", () => {
  it("pide la confirmación escrita antes de salir, que es donde la persona está mirando", async () => {
    const { borrarCuentaConGoogle } = await import("@/lib/actions/profile");
    await conSesion();

    const estado = await borrarCuentaConGoogle({}, formulario({ confirmacion: "borrar" }));

    // Al volver de Google ya no habría formulario donde pedirla.
    expect(estado.error).toEqual("Escribe BORRAR en mayúsculas para confirmar");
    expect(globalThis.fetch).not.toHaveBeenCalled();
  });

  it("sale hacia Google con el propósito guardado en la cookie, no en la URL", async () => {
    const { borrarCuentaConGoogle } = await import("@/lib/actions/profile");
    await conSesion();
    contesta({ url: "https://accounts.google.com/o/oauth2/v2/auth?x=1", state: "s-789" });

    await esperarRedireccion(
      borrarCuentaConGoogle({}, formulario({ confirmacion: "BORRAR" })),
      "https://accounts.google.com/o/oauth2/v2/auth?x=1",
    );

    // El propósito en la URL lo podría cambiar quien pegase el enlace: es la diferencia
    // entre vincular una cuenta y borrarla.
    expect(store.cookies.get("kaizu_oauth_state")!.value).toEqual("confirmar:s-789");
  });

  it("aquí no borra nada: la cuenta se borra al volver", async () => {
    const { borrarCuentaConGoogle } = await import("@/lib/actions/profile");
    await conSesion();
    contesta({ url: "https://accounts.google.com/x", state: "s-789" });

    await esperarRedireccion(
      borrarCuentaConGoogle({}, formulario({ confirmacion: "BORRAR" })),
      "https://accounts.google.com/x",
    );

    expect(llamadas().every(([, opciones]) => opciones?.method !== "DELETE")).toBe(true);
    // La sesión tiene que seguir en pie: hace falta para volver e identificarse.
    expect(store.cookies.get("kaizu_access")).toBeDefined();
  });

  it("no deja el state escrito si el backend no da la URL", async () => {
    const { borrarCuentaConGoogle } = await import("@/lib/actions/profile");
    await conSesion();
    contesta({ detail: "Entrar con Google no está disponible" }, { status: 503 });

    const estado = await borrarCuentaConGoogle({}, formulario({ confirmacion: "BORRAR" }));

    expect(estado.error).toEqual("Entrar con Google no está disponible");
    expect(store.cookies.has("kaizu_oauth_state")).toBe(false);
  });
});
