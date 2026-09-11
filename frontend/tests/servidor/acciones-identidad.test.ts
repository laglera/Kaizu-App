/**
 * Las Server Actions de identidad.
 *
 * Todas devuelven un `EstadoFormulario` en vez de lanzar, porque una excepción en una
 * Server Action se convierte en una pantalla de error genérica justo cuando la persona
 * necesita saber qué campo ha fallado. Eso —qué se comprueba antes de salir, qué se
 * manda, y si al final se redirige o se vuelve con un mensaje— es lo que se prueba aquí.
 */

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import {
  almacenDeCookies,
  apiCaida,
  contesta,
  contestaPorTurnos,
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

beforeEach(() => {
  store = almacenDeCookies();
  redirect.mockClear();
  vi.spyOn(globalThis, "fetch");
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("entrar", () => {
  it("guarda la sesión y lleva al dashboard", async () => {
    const { entrar } = await import("@/lib/actions/auth");
    contesta(TOKENS);

    await esperarRedireccion(
      entrar({}, formulario({ identificador: "ana", password: "s3cr3ta" })),
      "/dashboard",
    );

    expect(cuerpoEnviado()).toEqual({ identificador: "ana", password: "s3cr3ta" });
    expect(store.cookies.get("kaizu_access")!.value).toEqual("access-abc");
  });

  it("devuelve a donde se iba antes de que le pidieran identificarse", async () => {
    const { entrar } = await import("@/lib/actions/auth");
    contesta(TOKENS);

    await esperarRedireccion(
      entrar({}, formulario({ identificador: "ana", password: "x", volver_a: "/clan" })),
      "/clan",
    );
  });

  it.each([
    "https://otra.web/entrar",
    "//otra.web/entrar",
    "/\\otra.web/entrar",
    "/\t/otra.web/entrar",
    "javascript:alert(1)",
  ])("no saca de Kaizu aunque `volver_a` apunte fuera: %s", async (destino) => {
    // Un enlace con el dominio de Kaizu que, tras la contraseña buena, deja a la persona
    // en una copia de la pantalla de acceso: es lo que se evita aquí.
    const { entrar } = await import("@/lib/actions/auth");
    contesta(TOKENS);

    await esperarRedireccion(
      entrar({}, formulario({ identificador: "ana", password: "x", volver_a: destino })),
      "/dashboard",
    );
  });

  it("conserva la consulta del destino interno", async () => {
    const { entrar } = await import("@/lib/actions/auth");
    contesta(TOKENS);

    await esperarRedireccion(
      entrar(
        {},
        formulario({ identificador: "ana", password: "x", volver_a: "/analitica?dias=90" }),
      ),
      "/analitica?dias=90",
    );
  });

  it("no gasta un viaje al backend con un campo vacío", async () => {
    const { entrar } = await import("@/lib/actions/auth");

    const estado = await entrar({}, formulario({ identificador: "ana", password: "" }));

    expect(estado.error).toEqual("Rellena tu correo o usuario y la contraseña");
    expect(globalThis.fetch).not.toHaveBeenCalled();
  });

  it("pinta el mensaje del backend en vez de reventar el formulario", async () => {
    const { entrar } = await import("@/lib/actions/auth");
    contesta({ detail: "Credenciales incorrectas" }, { status: 401 });

    const estado = await entrar({}, formulario({ identificador: "ana", password: "mal" }));

    expect(estado).toEqual({ error: "Credenciales incorrectas" });
    expect(redirect).not.toHaveBeenCalled();
    // Un login fallido no puede dejar media sesión escrita.
    expect(store.cookies.size).toEqual(0);
  });

  it("no se traga el error de red como si fuera un fallo de credenciales", async () => {
    const { entrar } = await import("@/lib/actions/auth");
    apiCaida();

    const estado = await entrar({}, formulario({ identificador: "ana", password: "x" }));

    // `ApiUnreachableError` es un `ApiError`, así que llega al formulario con su mensaje
    // en vez de convertirse en la pantalla de error genérica. Y ese mensaje está escrito
    // para quien lo lee: decirle "TypeError: fetch failed" a quien intenta entrar es
    // enseñarle un fallo que no puede interpretar ni arreglar.
    expect(estado.error).toContain("No hemos podido conectar con el servidor");
    expect(estado.error).not.toContain("fetch failed");
  });
});

describe("el atajo de desarrollo", () => {
  it("se niega en producción, donde esconder el botón no bastaría", async () => {
    vi.stubEnv("NODE_ENV", "production");
    vi.resetModules();
    const { entrarComoDev } = await import("@/lib/actions/auth");

    const estado = await entrarComoDev({}, formulario({}));

    // Una Server Action es un endpoint como cualquier otro: quien conozca su id puede
    // llamarla sin pasar por la pantalla que no pinta el botón.
    expect(estado.error).toEqual("El acceso de desarrollo no existe en producción");
    expect(globalThis.fetch).not.toHaveBeenCalled();
    vi.unstubAllEnvs();
  });

  it("apunta a `make dev-user` cuando la cuenta no existe todavía", async () => {
    const { entrarComoDev } = await import("@/lib/actions/auth");
    contesta({ detail: "Credenciales incorrectas" }, { status: 401 });

    const estado = await entrarComoDev({}, formulario({}));

    // El fallo típico no es la contraseña: es una base de datos recién creada.
    expect(estado.error).toContain("make dev-user");
  });
});

describe("crear cuenta", () => {
  const ALTA = {
    email: "ana@ejemplo.es",
    username: "Ana",
    password: "s3cr3ta-larga",
    password_repetida: "s3cr3ta-larga",
    fecha_nacimiento: "1990-05-01",
    timezone: "Europe/Madrid",
    acepta_terminos: "on",
  };

  it("da de alta, entra y manda a elegir hábitos", async () => {
    const { crearCuenta } = await import("@/lib/actions/auth");
    contestaPorTurnos({ cuerpo: { id: 1 } }, { cuerpo: TOKENS });

    // A un dashboard vacío, no: una cuenta sin hábitos no es nada.
    await esperarRedireccion(crearCuenta({}, formulario(ALTA)), "/habitos/elegir");

    expect(store.cookies.get("kaizu_access")!.value).toEqual("access-abc");
  });

  it("vuelve a la invitación que trajo a esta persona hasta aquí", async () => {
    const { crearCuenta } = await import("@/lib/actions/auth");
    contestaPorTurnos({ cuerpo: { id: 1 } }, { cuerpo: TOKENS });

    await esperarRedireccion(
      crearCuenta({}, formulario({ ...ALTA, volver_a: "/companero/invitacion/abc" })),
      "/companero/invitacion/abc",
    );
  });

  it("no sale de Kaizu tras el alta aunque `volver_a` apunte fuera", async () => {
    const { crearCuenta } = await import("@/lib/actions/auth");
    contestaPorTurnos({ cuerpo: { id: 1 } }, { cuerpo: TOKENS });

    await esperarRedireccion(
      crearCuenta({}, formulario({ ...ALTA, volver_a: "https://otra.web" })),
      "/habitos/elegir",
    );
  });

  it("baja el usuario a minúsculas antes de mandarlo", async () => {
    const { crearCuenta } = await import("@/lib/actions/auth");
    contestaPorTurnos({ cuerpo: { id: 1 } }, { cuerpo: TOKENS });

    await esperarRedireccion(crearCuenta({}, formulario(ALTA)), "/habitos/elegir");

    expect(cuerpoEnviado()).toMatchObject({ username: "ana" });
  });

  it("cae en Europe/Madrid si el navegador no mandó zona horaria", async () => {
    const { crearCuenta } = await import("@/lib/actions/auth");
    contestaPorTurnos({ cuerpo: { id: 1 } }, { cuerpo: TOKENS });

    await esperarRedireccion(
      crearCuenta({}, formulario({ ...ALTA, timezone: "" })),
      "/habitos/elegir",
    );

    // Sin zona horaria el juego no tiene concepto de "día".
    expect(cuerpoEnviado()).toMatchObject({ timezone: "Europe/Madrid" });
  });

  it("para las dos contraseñas distintas sin llamar a nadie", async () => {
    const { crearCuenta } = await import("@/lib/actions/auth");

    const estado = await crearCuenta({}, formulario({ ...ALTA, password_repetida: "otra" }));

    expect(estado.error).toEqual("Las dos contraseñas no coinciden");
    expect(globalThis.fetch).not.toHaveBeenCalled();
  });

  it("exige aceptar los términos", async () => {
    const { crearCuenta } = await import("@/lib/actions/auth");
    const sinTerminos = formulario({ ...ALTA });
    sinTerminos.delete("acepta_terminos");

    const estado = await crearCuenta({}, sinTerminos);

    expect(estado.error).toEqual("Hay que aceptar los términos para crear la cuenta");
    expect(globalThis.fetch).not.toHaveBeenCalled();
  });

  it("no deja sesión a medias si el alta pasa y el login falla", async () => {
    const { crearCuenta } = await import("@/lib/actions/auth");
    contestaPorTurnos(
      { cuerpo: { id: 1 } },
      { cuerpo: { detail: "Cuenta bloqueada" }, status: 403 },
    );

    const estado = await crearCuenta({}, formulario(ALTA));

    expect(estado).toEqual({ error: "Cuenta bloqueada" });
    expect(store.cookies.size).toEqual(0);
  });
});

describe("salir", () => {
  it("revoca el refresh en el servidor y no solo en este navegador", async () => {
    const { salir } = await import("@/lib/actions/auth");
    const { guardarSesion } = await import("@/lib/session");
    await guardarSesion(TOKENS);
    contesta(undefined, { status: 204 });

    await esperarRedireccion(salir(), "/entrar");

    // Borrar la cookie sin revocar dejaría el refresh válido 30 días para quien lo tenga.
    expect(String(llamadas()[0][0])).toContain("/auth/logout");
    expect(cuerpoEnviado()).toEqual({ refresh_token: "refresh-xyz" });
    expect(store.cookies.size).toEqual(0);
  });

  it("cierra la sesión local aunque la API no conteste", async () => {
    const { salir } = await import("@/lib/actions/auth");
    const { guardarSesion } = await import("@/lib/session");
    await guardarSesion(TOKENS);
    apiCaida();

    await esperarRedireccion(salir(), "/entrar");

    expect(store.cookies.size).toEqual(0);
  });

  it("no llama al backend si ya no había refresh", async () => {
    const { salir } = await import("@/lib/actions/auth");

    await esperarRedireccion(salir(), "/entrar");

    expect(globalThis.fetch).not.toHaveBeenCalled();
  });
});

describe("cambiar la contraseña", () => {
  it("cierra la sesión al terminar, porque el backend cierra todas", async () => {
    const { cambiarPassword } = await import("@/lib/actions/auth");
    const { guardarSesion } = await import("@/lib/session");
    await guardarSesion(TOKENS);
    contesta(undefined, { status: 204 });

    await esperarRedireccion(
      cambiarPassword(
        {},
        formulario({ password_actual: "vieja", password: "nueva-1", password_repetida: "nueva-1" }),
      ),
      "/entrar?password_cambiada=1",
    );

    // Quedarse dentro con una sesión que el backend ya ha invalidado es enseñar una
    // pantalla que fallará en la siguiente petición.
    expect(store.cookies.size).toEqual(0);
  });

  it("no cierra nada si la contraseña actual no era la buena", async () => {
    const { cambiarPassword } = await import("@/lib/actions/auth");
    const { guardarSesion } = await import("@/lib/session");
    await guardarSesion(TOKENS);
    contesta({ detail: "La contraseña actual no es correcta" }, { status: 400 });

    const estado = await cambiarPassword(
      {},
      formulario({ password_actual: "mal", password: "nueva-1", password_repetida: "nueva-1" }),
    );

    expect(estado.error).toEqual("La contraseña actual no es correcta");
    expect(store.cookies.get("kaizu_access")).toBeDefined();
  });
});

describe("poner la primera contraseña de una cuenta de Google", () => {
  it("deja la sesión abierta: aquí no hay ninguna anterior de la que sospechar", async () => {
    const { ponerPassword } = await import("@/lib/actions/auth");
    const { guardarSesion } = await import("@/lib/session");
    await guardarSesion(TOKENS);
    contesta({ detail: "Contraseña establecida" });

    const estado = await ponerPassword(
      {},
      formulario({ password: "nueva-larga", password_repetida: "nueva-larga" }),
    );

    expect(estado).toEqual({ exito: "Contraseña establecida" });
    expect(store.cookies.get("kaizu_access")).toBeDefined();
  });
});

describe("el vaivén con Google", () => {
  it("guarda el state antes de salir y se va a donde diga el backend", async () => {
    const { entrarConGoogle } = await import("@/lib/actions/auth");
    contesta({ url: "https://accounts.google.com/o/oauth2/v2/auth?x=1", state: "s-123" });

    await esperarRedireccion(
      entrarConGoogle({}, formulario({})),
      "https://accounts.google.com/o/oauth2/v2/auth?x=1",
    );

    // Sin la cookie escrita antes de salir, la vuelta no tendría contra qué comparar y
    // un enlace preparado por otra persona dejaría *su* cuenta conectada a esta sesión.
    expect(store.cookies.get("kaizu_oauth_state")!.value).toEqual("entrar:s-123");
  });

  it("distingue vincular de entrar en la misma cookie", async () => {
    const { vincularGoogle } = await import("@/lib/actions/auth");
    contesta({ url: "https://accounts.google.com/x", state: "s-456" });

    await esperarRedireccion(vincularGoogle({}, formulario({})), "https://accounts.google.com/x");

    expect(store.cookies.get("kaizu_oauth_state")!.value).toEqual("vincular:s-456");
  });

  it("no sale hacia Google si el backend no da la URL", async () => {
    const { entrarConGoogle } = await import("@/lib/actions/auth");
    contesta({ detail: "Entrar con Google no está configurado" }, { status: 503 });

    const estado = await entrarConGoogle({}, formulario({}));

    expect(estado.error).toEqual("Entrar con Google no está configurado");
    expect(store.cookies.has("kaizu_oauth_state")).toBe(false);
  });
});

describe("completar el alta de quien vino de Google", () => {
  const REGISTRO = {
    registro_token: "reg-1",
    email: "ana@gmail.com",
    nombre: "Ana",
    username_sugerido: "ana",
  };

  it("manda el token del registro y no el correo, que va firmado dentro", async () => {
    const { completarRegistroGoogle } = await import("@/lib/actions/auth");
    const { guardarRegistroGoogle } = await import("@/lib/session");
    await guardarRegistroGoogle(REGISTRO);
    contesta(TOKENS);

    await esperarRedireccion(
      completarRegistroGoogle(
        {},
        formulario({
          username: "Ana",
          fecha_nacimiento: "1990-05-01",
          timezone: "Europe/Madrid",
          acepta_terminos: "on",
        }),
      ),
      "/habitos/elegir",
    );

    const cuerpo = cuerpoEnviado();
    expect(cuerpo).toMatchObject({ registro_token: "reg-1", username: "ana" });
    expect(cuerpo).not.toHaveProperty("email");
    // El registro a medias se gasta al usarse.
    expect(store.cookies.has("kaizu_google_registro")).toBe(false);
  });

  it("dice que hay que volver a empezar cuando el registro ha caducado", async () => {
    const { completarRegistroGoogle } = await import("@/lib/actions/auth");

    const estado = await completarRegistroGoogle({}, formulario({ acepta_terminos: "on" }));

    expect(estado.error).toEqual("El registro ha caducado. Vuelve a entrar con Google.");
    expect(globalThis.fetch).not.toHaveBeenCalled();
  });

  it("sigue exigiendo los términos, que Google no puede aceptar por nadie", async () => {
    const { completarRegistroGoogle } = await import("@/lib/actions/auth");
    const { guardarRegistroGoogle } = await import("@/lib/session");
    await guardarRegistroGoogle(REGISTRO);

    const estado = await completarRegistroGoogle({}, formulario({ username: "ana" }));

    expect(estado.error).toEqual("Hay que aceptar los términos para crear la cuenta");
    expect(globalThis.fetch).not.toHaveBeenCalled();
  });
});

describe("recuperar la contraseña", () => {
  it("devuelve el mensaje del backend tal cual, que es el mismo exista el correo o no", async () => {
    const { pedirEnlaceDeRecuperacion } = await import("@/lib/actions/auth");
    contesta({ detail: "Si ese correo existe, te hemos enviado un enlace" });

    const estado = await pedirEnlaceDeRecuperacion({}, formulario({ email: "ana@ejemplo.es" }));

    // Un mensaje distinto según exista la cuenta convierte el formulario en un buscador
    // de correos registrados.
    expect(estado).toEqual({ exito: "Si ese correo existe, te hemos enviado un enlace" });
  });

  it("no manda un correo vacío al buzón de nadie", async () => {
    const { pedirEnlaceDeRecuperacion } = await import("@/lib/actions/auth");

    expect(await pedirEnlaceDeRecuperacion({}, formulario({ email: "  " }))).toEqual({
      error: "Escribe tu correo",
    });
    expect(globalThis.fetch).not.toHaveBeenCalled();
  });
});
