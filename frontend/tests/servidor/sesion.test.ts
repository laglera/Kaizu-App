/**
 * La sesión en cookies (ADR-002) y el vaivén con Google (ADR-035).
 *
 * Lo que importa aquí no es que se guarde el token, sino *cómo*: `httpOnly` es lo único
 * que separa un XSS de un robo de sesión, y una cookie de `state` que sobreviva a su
 * primer uso convierte la comprobación de la vuelta de Google en decorado.
 */

import { beforeEach, describe, expect, it, vi } from "vitest";

import { almacenDeCookies } from "../dobles";

let store: ReturnType<typeof almacenDeCookies>;

vi.mock("next/headers", () => ({ cookies: async () => store }));

beforeEach(() => {
  store = almacenDeCookies();
});

const TOKENS = {
  access_token: "access-abc",
  refresh_token: "refresh-xyz",
  token_type: "bearer",
  expires_in: 1800,
};

describe("guardar y borrar la sesión", () => {
  it("deja los dos tokens fuera del alcance del JavaScript de la página", async () => {
    const { COOKIE_ACCESS, COOKIE_REFRESH, guardarSesion } = await import("@/lib/session");

    await guardarSesion(TOKENS);

    for (const nombre of [COOKIE_ACCESS, COOKIE_REFRESH]) {
      // Sin `httpOnly` cualquier XSS se lleva la sesión, y la sesión da acceso a fotos
      // personales. Es la premisa entera de guardarlas aquí y no en `localStorage`.
      expect(store.cookies.get(nombre)!.opciones).toMatchObject({
        httpOnly: true,
        sameSite: "lax",
        path: "/",
      });
    }
  });

  it("le da a cada token la vida que le toca", async () => {
    const { COOKIE_ACCESS, COOKIE_REFRESH, guardarSesion } = await import("@/lib/session");

    await guardarSesion(TOKENS);

    // El access vive lo que diga el backend, no una constante escrita aquí que un día
    // dejaría de coincidir con la suya.
    expect(store.cookies.get(COOKIE_ACCESS)!.opciones.maxAge).toEqual(1800);
    expect(store.cookies.get(COOKIE_REFRESH)!.opciones.maxAge).toEqual(60 * 60 * 24 * 30);
  });

  it("no marca `secure` en desarrollo, donde una cookie así no se guardaría", async () => {
    const { opcionesCookie } = await import("@/lib/session");

    // En `http://localhost` el navegador descarta las cookies `secure`, y el desarrollo
    // entero se quedaría sin sesión.
    expect(opcionesCookie.secure).toBe(process.env.NODE_ENV === "production");
  });

  it("borra las dos, no solo el access", async () => {
    const { borrarSesion, getAccessToken, getRefreshToken, guardarSesion } =
      await import("@/lib/session");
    await guardarSesion(TOKENS);

    await borrarSesion();

    // Dejar vivo el refresh es dejar la sesión abierta: `proxy.ts` la resucita en la
    // siguiente navegación.
    expect(await getAccessToken()).toBeNull();
    expect(await getRefreshToken()).toBeNull();
  });

  it("lee los tokens que hay, y null cuando no hay ninguno", async () => {
    const { getAccessToken, getRefreshToken, guardarSesion } = await import("@/lib/session");

    expect(await getAccessToken()).toBeNull();

    await guardarSesion(TOKENS);

    expect(await getAccessToken()).toEqual("access-abc");
    expect(await getRefreshToken()).toEqual("refresh-xyz");
  });
});

describe("el state del vaivén con Google", () => {
  it("guarda el propósito junto al state, fuera de la URL", async () => {
    const { COOKIE_OAUTH_STATE, guardarOAuthState } = await import("@/lib/session");

    await guardarOAuthState("s-123", "confirmar");

    const cookie = store.cookies.get(COOKIE_OAUTH_STATE)!;
    // En la URL el propósito lo podría cambiar quien pegase el enlace: convertir un
    // "vincular" en un "borrar la cuenta" es justo el ataque que el `state` impide.
    expect(cookie.value).toEqual("confirmar:s-123");
    expect(cookie.opciones).toMatchObject({ httpOnly: true, maxAge: 60 * 15 });
  });

  it("entra como `entrar` cuando nadie dice otra cosa", async () => {
    const { guardarOAuthState, tomarOAuthState } = await import("@/lib/session");

    await guardarOAuthState("s-123");

    expect(await tomarOAuthState()).toEqual({ state: "s-123", proposito: "entrar" });
  });

  it("devuelve los dos trozos y deja la cookie gastada", async () => {
    const { COOKIE_OAUTH_STATE, guardarOAuthState, tomarOAuthState } =
      await import("@/lib/session");
    await guardarOAuthState("s-123", "vincular");

    expect(await tomarOAuthState()).toEqual({ state: "s-123", proposito: "vincular" });

    // Un `state` sirve para una vuelta y solo una: si sobreviviera, valdría para repetir
    // la misma autorización más tarde.
    expect(store.cookies.has(COOKIE_OAUTH_STATE)).toBe(false);
    expect(await tomarOAuthState()).toEqual({ state: "", proposito: "entrar" });
  });

  it("no parte por el primer `:` del state en vez de por el del propósito", async () => {
    const { guardarOAuthState, tomarOAuthState } = await import("@/lib/session");
    await guardarOAuthState("eyJhbGc:parte2:parte3", "confirmar");

    // El `state` viene firmado por el backend y puede llevar `:` dentro. Partir por el
    // último, o por todos, devolvería un state truncado que nunca cuadraría.
    expect(await tomarOAuthState()).toEqual({
      state: "eyJhbGc:parte2:parte3",
      proposito: "confirmar",
    });
  });

  it("trata una cookie sin propósito como si no hubiera nada", async () => {
    const { COOKIE_OAUTH_STATE, tomarOAuthState } = await import("@/lib/session");
    store.set(COOKIE_OAUTH_STATE, "solo-el-state-sin-dos-puntos");

    // Un state vacío no cuadra con el de la URL, que es exactamente lo que debe pasar.
    expect(await tomarOAuthState()).toEqual({ state: "", proposito: "entrar" });
  });
});

describe("el registro a medias de quien entra con Google", () => {
  const REGISTRO = {
    registro_token: "reg-1",
    email: "quien@ejemplo.es",
    nombre: "Quien",
    username_sugerido: "quien",
  };

  it("va y vuelve entero", async () => {
    const { getRegistroGoogle, guardarRegistroGoogle } = await import("@/lib/session");

    await guardarRegistroGoogle(REGISTRO);

    expect(await getRegistroGoogle()).toEqual(REGISTRO);
  });

  it("caduca antes que la sesión: es un registro a medias, no una cuenta", async () => {
    const { COOKIE_REGISTRO_GOOGLE, guardarRegistroGoogle } = await import("@/lib/session");

    await guardarRegistroGoogle(REGISTRO);

    expect(store.cookies.get(COOKIE_REGISTRO_GOOGLE)!.opciones).toMatchObject({
      httpOnly: true,
      maxAge: 60 * 30,
    });
  });

  it("trata una cookie ilegible como una cookie vieja, sin reventar la pantalla", async () => {
    const { COOKIE_REGISTRO_GOOGLE, getRegistroGoogle } = await import("@/lib/session");
    store.set(COOKIE_REGISTRO_GOOGLE, "{esto no es json");

    await expect(getRegistroGoogle()).resolves.toBeNull();
  });

  it("no deja rastro al borrarse", async () => {
    const { borrarRegistroGoogle, getRegistroGoogle, guardarRegistroGoogle } =
      await import("@/lib/session");
    await guardarRegistroGoogle(REGISTRO);

    await borrarRegistroGoogle();

    expect(await getRegistroGoogle()).toBeNull();
  });
});
