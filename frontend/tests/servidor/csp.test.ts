/**
 * La política de contenido (ADR-037).
 *
 * De todo lo que hay en el frontend, esta es la pieza donde un error no se ve: una
 * directiva de más rompe la aplicación entera y se nota al instante, pero una de menos
 * —o una escrita con una errata que el navegador ignora— no rompe nada y deja de
 * proteger en silencio. Por eso los tests miran directiva a directiva y no solo que la
 * cadena no esté vacía.
 */

import { afterEach, describe, expect, it, vi } from "vitest";

/**
 * `csp.ts` lee las variables de entorno al importarse, no al llamarse. Para probar qué
 * hace con otro valor hay que reimportarlo con el módulo ya olvidado.
 */
async function politicaCon(
  entorno: Record<string, string | undefined>,
  { desarrollo = false } = {},
) {
  vi.resetModules();
  for (const [clave, valor] of Object.entries(entorno)) {
    if (valor === undefined) vi.stubEnv(clave, "");
    else vi.stubEnv(clave, valor);
  }
  const { politica } = await import("@/lib/csp");
  return politica("NONCE-DE-PRUEBA", desarrollo);
}

/** Parte la cabecera en un mapa `directiva -> valores`, que es como la lee el navegador. */
function directivas(csp: string): Record<string, string[]> {
  return Object.fromEntries(
    csp.split("; ").map((trozo) => {
      const [nombre, ...valores] = trozo.split(" ");
      return [nombre, valores];
    }),
  );
}

afterEach(() => vi.unstubAllEnvs());

describe("la política de contenido", () => {
  it("pone el nonce que recibe en script-src, y solo ahí", async () => {
    const csp = await politicaCon({});
    const d = directivas(csp);

    expect(d["script-src"]).toContain("'nonce-NONCE-DE-PRUEBA'");
    // Si el nonce se colara en `style-src`, un atacante que consiguiera leer la cabecera
    // por otra vía tendría dos sitios donde gastarlo. Solo hay uno.
    expect(csp.match(/NONCE-DE-PRUEBA/g)).toHaveLength(1);
  });

  it("cambia el nonce entre llamadas sin tocar el resto", async () => {
    const { politica } = await import("@/lib/csp");
    const primera = politica("aaa", false);
    const segunda = politica("bbb", false);

    expect(primera).not.toEqual(segunda);
    expect(primera.replace("'nonce-aaa'", "X")).toEqual(segunda.replace("'nonce-bbb'", "X"));
  });

  it("no deja ejecutar nada fuera de lo que lleve el nonce", async () => {
    const d = directivas(await politicaCon({}));

    expect(d["script-src"]).toContain("'strict-dynamic'");
    // `unsafe-inline` en scripts anula el nonce entero: los navegadores que entienden
    // nonce lo ignoran, pero declararlo significa que alguien ha dejado de entender
    // para qué estaba el nonce.
    expect(d["script-src"]).not.toContain("'unsafe-inline'");
    expect(d["script-src"]).not.toContain("*");
  });

  it("solo admite `unsafe-eval` en desarrollo", async () => {
    const enDesarrollo = directivas(await politicaCon({}, { desarrollo: true }));
    const enProduccion = directivas(await politicaCon({}, { desarrollo: false }));

    // El refresco en caliente compila en el navegador y sin esto no arranca.
    expect(enDesarrollo["script-src"]).toContain("'unsafe-eval'");
    expect(enProduccion["script-src"]).not.toContain("'unsafe-eval'");
  });

  it("solo fuerza https fuera de desarrollo, donde todo es http a propósito", async () => {
    expect(await politicaCon({}, { desarrollo: false })).toContain("upgrade-insecure-requests");
    expect(await politicaCon({}, { desarrollo: true })).not.toContain("upgrade-insecure-requests");
  });

  it("deja hablar con la API configurada y con ninguna otra", async () => {
    const d = directivas(await politicaCon({ NEXT_PUBLIC_API_URL: "https://api.kaizu.app" }));

    expect(d["connect-src"]).toEqual(["'self'", "https://api.kaizu.app"]);
  });

  it("cierra las imágenes al origen de media cuando está declarado", async () => {
    const d = directivas(
      await politicaCon({ NEXT_PUBLIC_MEDIA_ORIGIN: "https://media.kaizu.app" }),
    );

    expect(d["img-src"]).toContain("https://media.kaizu.app");
    expect(d["img-src"]).not.toContain("https:");
    expect(d["media-src"]).toContain("https://media.kaizu.app");
  });

  it("acepta cualquier https para media si no hay origen declarado", async () => {
    // Es la decisión consciente del ADR-037: preferible a que la evidencia deje de verse
    // en un despliegue por una variable olvidada.
    const d = directivas(await politicaCon({ NEXT_PUBLIC_MEDIA_ORIGIN: undefined }));

    expect(d["img-src"]).toContain("https:");
  });

  it("en desarrollo deja ver la evidencia del almacenamiento local, que es http", async () => {
    const local = directivas(
      await politicaCon({ NEXT_PUBLIC_MEDIA_ORIGIN: undefined }, { desarrollo: true }),
    );
    expect(local["img-src"]).toContain("http://localhost:*");
    expect(local["media-src"]).toContain("http://localhost:*");

    // Y solo ahí: en producción el comodín local no pinta nada.
    const produccion = directivas(await politicaCon({ NEXT_PUBLIC_MEDIA_ORIGIN: undefined }));
    expect(produccion["img-src"]).not.toContain("http://localhost:*");
  });

  it("prohíbe lo que convierte un XSS en algo peor que un incordio", async () => {
    const d = directivas(await politicaCon({}));

    // Sin `base-uri`, una inyección repunta todas las URLs relativas a otro servidor.
    expect(d["base-uri"]).toEqual(["'self'"]);
    // Sin `form-action`, el formulario de contraseña se puede reapuntar a un tercero.
    expect(d["form-action"]).toEqual(["'self'"]);
    // Sin `frame-ancestors`, se puede montar una copia de la pantalla de acceso dentro
    // de otra web.
    expect(d["frame-ancestors"]).toEqual(["'none'"]);
    expect(d["object-src"]).toEqual(["'none'"]);
    expect(d["frame-src"]).toEqual(["'none'"]);
    expect(d["default-src"]).toEqual(["'self'"]);
  });

  it("no deja ninguna directiva con espacios de sobra que el navegador no sepa leer", async () => {
    const csp = await politicaCon({}, { desarrollo: false });

    expect(csp).not.toMatch(/\s{2,}/);
    expect(csp).not.toMatch(/;\s*;/);
    expect(csp.trim()).toEqual(csp);
  });
});
