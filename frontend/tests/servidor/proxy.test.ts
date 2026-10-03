/**
 * El proxy que corre antes de cada navegación.
 *
 * Hace tres cosas que ningún otro sitio puede hacer —renovar el token, apartar a quien no
 * debe estar donde está, y firmar la respuesta con su política de contenido— y las tres
 * fallan en silencio: una sesión que no se renueva se nota media hora después, y una CSP
 * mal puesta deja la pantalla en blanco solo en producción, que es donde `strict-dynamic`
 * está activo. De ahí que esta sea la suite más larga del frontend.
 */

import { NextRequest } from "next/server";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { apiMuda } from "../dobles";

import { ESPERA_API_MS, ESPERA_OPCIONAL_MS } from "@/lib/entorno";
import { proxy } from "@/proxy";

const COOKIE_ACCESS = "kaizu_access";
const COOKIE_REFRESH = "kaizu_refresh";

const BASE = "https://kaizu.app";

/** Una navegación a `ruta`, con las cookies que se le pasen. */
function navegacion(ruta: string, cookies: Record<string, string> = {}) {
  const peticion = new NextRequest(new URL(ruta, BASE));
  for (const [nombre, valor] of Object.entries(cookies)) {
    peticion.cookies.set(nombre, valor);
  }
  return peticion;
}

/** A dónde manda una respuesta, o `null` si deja pasar. */
function destino(respuesta: Response): string | null {
  if (respuesta.status !== 307 && respuesta.status !== 308) return null;
  const location = respuesta.headers.get("location")!;
  return location.startsWith(BASE) ? location.slice(BASE.length) : location;
}

const TOKENS_NUEVOS = {
  access_token: "access-nuevo",
  refresh_token: "refresh-nuevo",
  token_type: "bearer",
  expires_in: 1800,
};

beforeEach(() => {
  vi.spyOn(globalThis, "fetch");
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("a dónde deja llegar", () => {
  it("manda a /entrar a quien no tiene sesión", async () => {
    const respuesta = await proxy(navegacion("/habitos"));

    expect(destino(respuesta)).toEqual("/entrar?volver_a=%2Fhabitos");
  });

  it("recuerda a dónde iba para devolverlo ahí después de entrar", async () => {
    const respuesta = await proxy(navegacion("/clan/invitacion/abc123"));

    expect(destino(respuesta)).toEqual("/entrar?volver_a=%2Fclan%2Finvitacion%2Fabc123");
  });

  it("no arrastra un `volver_a` al dashboard, que ya es el destino por defecto", async () => {
    const respuesta = await proxy(navegacion("/dashboard"));

    expect(destino(respuesta)).toEqual("/entrar");
  });

  it("deja pasar las pantallas de acceso a quien no tiene sesión", async () => {
    for (const ruta of [
      "/entrar",
      "/crear-cuenta",
      "/recuperar-password",
      "/restablecer-password",
      "/verificar-email",
    ]) {
      expect(destino(await proxy(navegacion(ruta)))).toBeNull();
    }
  });

  it("aparta de las pantallas de acceso a quien ya está dentro", async () => {
    const respuesta = await proxy(navegacion("/entrar", { [COOKIE_ACCESS]: "a" }));

    expect(destino(respuesta)).toEqual("/dashboard");
  });

  it("deja abrir /verificar-email con la sesión puesta", async () => {
    // El enlace del correo puede abrirse en el mismo navegador donde ya se está dentro;
    // mandarlo al dashboard dejaría el correo sin confirmar para siempre.
    const respuesta = await proxy(navegacion("/verificar-email?token=x", { [COOKIE_ACCESS]: "a" }));

    expect(destino(respuesta)).toBeNull();
  });

  it("reparte la raíz según haya sesión o no", async () => {
    expect(destino(await proxy(navegacion("/")))).toEqual("/entrar");
    expect(destino(await proxy(navegacion("/", { [COOKIE_ACCESS]: "a" })))).toEqual("/dashboard");
  });

  it("manda la raíz al dashboard con solo el refresh, para que allí se renueve", async () => {
    expect(destino(await proxy(navegacion("/", { [COOKIE_REFRESH]: "r" })))).toEqual("/dashboard");
  });
});

describe("la renovación del token", () => {
  it("renueva con el refresh cuando el access ha caducado, y deja seguir la navegación", async () => {
    vi.mocked(globalThis.fetch).mockResolvedValue(Response.json(TOKENS_NUEVOS));

    const respuesta = await proxy(navegacion("/dashboard", { [COOKIE_REFRESH]: "refresh-viejo" }));

    expect(destino(respuesta)).toBeNull();
    expect(respuesta.cookies.get(COOKIE_ACCESS)?.value).toEqual("access-nuevo");
    // El refresh también se rota: el backend devuelve uno nuevo y quedarse con el viejo
    // sería alargar la vida del que ya se ha gastado.
    expect(respuesta.cookies.get(COOKIE_REFRESH)?.value).toEqual("refresh-nuevo");
  });

  it("le da al access renovado la vida que dice el backend", async () => {
    vi.mocked(globalThis.fetch).mockResolvedValue(Response.json(TOKENS_NUEVOS));

    const respuesta = await proxy(navegacion("/dashboard", { [COOKIE_REFRESH]: "r" }));

    expect(respuesta.cookies.get(COOKIE_ACCESS)?.maxAge).toEqual(1800);
    expect(respuesta.cookies.get(COOKIE_REFRESH)?.maxAge).toEqual(60 * 60 * 24 * 30);
    expect(respuesta.cookies.get(COOKIE_ACCESS)?.httpOnly).toBe(true);
  });

  it("no gasta un viaje al backend si el access sigue vivo", async () => {
    await proxy(navegacion("/dashboard", { [COOKIE_ACCESS]: "a", [COOKIE_REFRESH]: "r" }));

    expect(globalThis.fetch).not.toHaveBeenCalled();
  });

  it("limpia el refresh que el backend ya no acepta, para no reintentarlo cada vez", async () => {
    vi.mocked(globalThis.fetch).mockResolvedValue(new Response(null, { status: 401 }));

    const respuesta = await proxy(navegacion("/dashboard", { [COOKIE_REFRESH]: "caducado" }));

    expect(destino(respuesta)).toEqual("/entrar");
    expect(respuesta.cookies.get(COOKIE_REFRESH)?.value).toEqual("");
  });

  it("no cierra la sesión de todo el mundo porque la API esté caída", async () => {
    vi.mocked(globalThis.fetch).mockRejectedValue(new TypeError("fetch failed"));

    const respuesta = await proxy(navegacion("/dashboard", { [COOKIE_REFRESH]: "r" }));

    // Se va a /entrar, que es lo correcto sin token; lo que no puede pasar es que la
    // caída de la API reviente la navegación con una excepción sin capturar.
    expect(destino(respuesta)).toEqual("/entrar");
    // Ni que se lleve el refresh por delante: puede seguir vivo, y en cuanto la API
    // vuelva la siguiente navegación lo renueva sin pedir la contraseña.
    expect(respuesta.cookies.get(COOKIE_REFRESH)).toBeUndefined();
  });

  it("tampoco lo borra si quien falla es el servidor y no el refresh", async () => {
    // Un 502 es Render con el servicio a medio arrancar, no un veredicto sobre el token.
    vi.mocked(globalThis.fetch).mockResolvedValue(new Response(null, { status: 502 }));

    const respuesta = await proxy(navegacion("/dashboard", { [COOKIE_REFRESH]: "r" }));

    expect(respuesta.cookies.get(COOKIE_REFRESH)).toBeUndefined();
  });

  it("no deja la navegación colgada si la API acepta la conexión y no contesta", async () => {
    // Sin límite, esto termina en el 504 de Vercel. Con él, en la pantalla de acceso y
    // con el refresh intacto para cuando la API despierte.
    apiMuda();

    const respuesta = await proxy(navegacion("/dashboard", { [COOKIE_REFRESH]: "r" }));

    expect(destino(respuesta)).toEqual("/entrar");
    expect(respuesta.cookies.get(COOKIE_REFRESH)).toBeUndefined();
  });

  it("espera a que la API despierte donde la página la va a necesitar igualmente", async () => {
    const espera = apiMuda();

    await proxy(navegacion("/dashboard", { [COOKIE_REFRESH]: "r" }));

    expect(espera).toHaveBeenCalledWith(ESPERA_API_MS);
  });

  it("no hace esperar a la pantalla de acceso por un atajo", async () => {
    // En /entrar la renovación solo sirve para saltarse el formulario; si la API no está,
    // el formulario tiene que salir ya y no dentro de un minuto.
    const espera = apiMuda();

    const respuesta = await proxy(navegacion("/entrar", { [COOKIE_REFRESH]: "r" }));

    expect(espera).toHaveBeenCalledWith(ESPERA_OPCIONAL_MS);
    expect(destino(respuesta)).toBeNull();
  });
});

describe("la política de contenido", () => {
  it("firma todas las respuestas, también las redirecciones", async () => {
    const rutas: Array<[string, Record<string, string>]> = [
      ["/dashboard", { [COOKIE_ACCESS]: "a" }],
      ["/entrar", {}],
      ["/dashboard", {}],
      ["/", {}],
    ];

    for (const [ruta, cookies] of rutas) {
      const respuesta = await proxy(navegacion(ruta, cookies));
      expect(respuesta.headers.get("Content-Security-Policy")).toContain("default-src 'self'");
    }
  });

  it("usa un nonce distinto en cada petición", async () => {
    const nonce = async () =>
      (await proxy(navegacion("/entrar"))).headers
        .get("Content-Security-Policy")!
        .match(/'nonce-([^']+)'/)![1];

    // Un nonce reutilizado es un nonce que un atacante puede haber visto ya en el HTML
    // de una página anterior, y entonces no es un secreto.
    expect(await nonce()).not.toEqual(await nonce());
  });

  it("pone el mismo nonce en la petición, que es de donde Next lee el suyo", async () => {
    // Sin la copia en la petición, los scripts de Next salen sin nonce y con
    // `strict-dynamic` no se ejecuta ninguno: pantalla en blanco.
    const peticion = navegacion("/entrar");
    const respuesta = await proxy(peticion);

    const enviado = respuesta.headers.get("Content-Security-Policy")!;
    const nonce = enviado.match(/'nonce-([^']+)'/)![1];
    expect(nonce).toBeTruthy();
    expect(enviado).toContain(`'nonce-${nonce}'`);
  });

  it("genera un nonce que no se puede adivinar", async () => {
    const respuesta = await proxy(navegacion("/entrar"));
    const nonce = respuesta.headers.get("Content-Security-Policy")!.match(/'nonce-([^']+)'/)![1];

    // Base64 de un UUID v4: suficiente entropía y ningún carácter que rompa la cabecera.
    expect(nonce).toMatch(/^[A-Za-z0-9+/]+=*$/);
    expect(Buffer.from(nonce, "base64").toString()).toMatch(/^[0-9a-f-]{36}$/);
  });
});

describe("qué peticiones ve", () => {
  /**
   * El matcher tal y como lo aplica Next: anclado a la ruta entera. Sin las anclas el
   * mismo patrón encuentra coincidencias a mitad de camino y el test daría por filtrado
   * lo que en producción sí pasa por el proxy.
   */
  async function matcher() {
    const { config } = await import("@/proxy");
    return new RegExp(`^${config.matcher[0]}$`);
  }

  it("se aparta de lo que el navegador pide sin cookies", async () => {
    const patron = await matcher();

    // Las tres se piden sin sesión: si el proxy las redirigiera a /entrar, el service
    // worker no se registraría —y sin registro no hay push—, lo que quedaría guardado
    // como pantalla sin conexión sería la de acceso, y Android no podría verificar la app.
    for (const ruta of ["/sw.js", "/offline.html", "/manifest.webmanifest", "/.well-known/x"]) {
      expect(patron.test(ruta)).toBe(false);
    }
  });

  it("no gasta una renovación de token en pedir un icono", async () => {
    const patron = await matcher();

    for (const ruta of ["/_next/static/chunk.js", "/favicon.ico", "/icono.png", "/logo.svg"]) {
      expect(patron.test(ruta)).toBe(false);
    }
  });

  it("sí ve las navegaciones de verdad", async () => {
    const patron = await matcher();

    for (const ruta of ["/", "/dashboard", "/entrar", "/crear-cuenta"]) {
      expect(patron.test(ruta)).toBe(true);
    }
  });
});

describe("la escena de fondo de la sesión", () => {
  const ESCENAS = ["cielo", "asfalto", "santorini", "verano"];

  it("sortea una si no hay ninguna, y la deja en la respuesta y en la propia petición", async () => {
    const respuesta = await proxy(navegacion("/entrar"));

    const escena = respuesta.cookies.get("kaizu_escena");
    expect(ESCENAS).toContain(escena?.value);
    expect(escena?.httpOnly).toBe(true);
    // La petición que sigue hasta el layout la lleva ya: sin esto, la primera visita
    // pintaría una escena y la siguiente otra.
    expect(respuesta.headers.get("x-middleware-request-cookie")).toContain(
      `kaizu_escena=${escena?.value}`,
    );
  });

  it("no la cambia mientras exista: añadir una tarea refresca y el fondo sigue", async () => {
    const respuesta = await proxy(
      navegacion("/dashboard", { [COOKIE_ACCESS]: "a", kaizu_escena: "verano" }),
    );

    expect(respuesta.cookies.get("kaizu_escena")).toBeUndefined();
  });

  it("también la pone en una redirección, que es lo primero que ve quien llega sin sesión", async () => {
    const respuesta = await proxy(navegacion("/dashboard"));

    expect(destino(respuesta)).toBe("/entrar");
    expect(ESCENAS).toContain(respuesta.cookies.get("kaizu_escena")?.value);
  });
});
