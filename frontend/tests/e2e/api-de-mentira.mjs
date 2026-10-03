/**
 * Un backend de pega, para los tests de navegador.
 *
 * Interceptar peticiones desde Playwright no sirve aquí: el frontend habla con la API
 * desde el servidor —Server Components y Server Actions—, no desde la página, y lo que el
 * navegador puede interceptar es solo lo que sale del navegador. Así que se levanta un
 * servidor de verdad y se arranca Next apuntándole.
 *
 * No imita al backend entero, y no debe: lo que se prueba con esto es el frontend. Las
 * respuestas son las mínimas para que cada pantalla se pinte; las reglas de negocio —qué
 * contraseña vale, cuándo caduca un token— tienen sus cuarenta y pico suites en
 * `backend/tests`. Duplicarlas aquí sería mantener dos versiones de lo mismo, y la de
 * mentira siempre acaba discrepando.
 *
 * Va en JavaScript y no en TypeScript a propósito: lo arranca `node` directamente desde
 * la configuración de Playwright, y hacerlo en TS obligaría a un flag experimental o a un
 * compilador más en el proyecto para un fichero de sesenta líneas.
 */

import { createServer } from "node:http";

const PUERTO = Number(process.env.PUERTO_API_DE_MENTIRA ?? 8099);

/**
 * Las dos cuentas con las que entran los tests, con la misma contraseña y distinto
 * perfil: Ana tiene contraseña, Gonzalo abrió la cuenta con Google y no tiene ninguna.
 *
 * Que Gonzalo entre aquí escribiendo una contraseña es un atajo del doble, no algo que
 * pase en el backend de verdad: hacen falta unas credenciales de Google reales para
 * llegar a esa sesión, y el vaivén con Google ya tiene su propia suite. Lo que este
 * atajo permite probar es lo de después: que su perfil no le pide una contraseña que no
 * tiene para poder borrarse.
 */
export const CUENTA = { identificador: "ana", password: "s3cr3ta-de-prueba" };
export const CUENTA_GOOGLE = { identificador: "gonzalo", password: "s3cr3ta-de-prueba" };

const USUARIO = {
  id: 1,
  username: "ana",
  display_name: "Ana",
  avatar_url: null,
  bio: null,
  nivel: 4,
  racha_actual: 12,
  email: "ana@ejemplo.es",
  email_verificado: true,
  timezone: "Europe/Madrid",
  fecha_nacimiento: "1990-05-01",
  xp_total: 640,
  hp_actual: "72",
  hp_max: 100,
  racha_maxima: 20,
  estado_cuenta: "activa",
  es_admin: false,
  tiene_password: true,
  google_vinculado: false,
  consent_evidencia: true,
  consent_ia: false,
  creado_en: "2026-01-01T00:00:00Z",
};

const USUARIO_GOOGLE = {
  ...USUARIO,
  id: 2,
  username: "gonzalo",
  display_name: "Gonzalo",
  email: "gonzalo@gmail.com",
  tiene_password: false,
  google_vinculado: true,
};

const TOKENS = {
  access_token: "access-de-prueba",
  refresh_token: "refresh-de-prueba",
  token_type: "bearer",
  expires_in: 1800,
};

/**
 * Los de la cuenta de Google. El access token distingue a las dos: es lo que llega en la
 * cabecera `Authorization` y lo único por lo que este servidor puede saber quién pregunta.
 */
const TOKENS_GOOGLE = {
  ...TOKENS,
  access_token: "access-de-google",
  refresh_token: "refresh-de-google",
};

const HABITOS = [
  {
    habit_id: 1,
    nombre: "Correr 20 minutos",
    criterio_exito: "Una foto del reloj al terminar",
    tipo_evidencia: "foto",
    dificultad: "medio",
    metrica_nombre: null,
    metrica_unidad: null,
    log: null,
  },
  {
    habit_id: 2,
    nombre: "Leer 10 páginas",
    criterio_exito: "Anotar hasta dónde has llegado",
    tipo_evidencia: "texto",
    dificultad: "facil",
    metrica_nombre: null,
    metrica_unidad: null,
    log: null,
  },
];

/**
 * Lo que contesta cada ruta, indexado por `MÉTODO /ruta` sin el prefijo de versión.
 *
 * Un valor `null` es un 204; una función decide según el cuerpo y el token recibidos, y
 * puede devolver `{ status, cuerpo }` para contestar con un error.
 */
const RUTAS = {
  "GET /auth/metodos": { password: true, google: true },
  "GET /auth/password-policy": { min_length: 10, max_bytes: 72, min_signup_age: 14 },
  "POST /auth/login": (cuerpo) => {
    if (cuerpo?.password !== CUENTA.password) {
      return { status: 401, cuerpo: { detail: "Credenciales incorrectas" } };
    }
    if (cuerpo?.identificador === CUENTA_GOOGLE.identificador) return TOKENS_GOOGLE;
    if (cuerpo?.identificador === CUENTA.identificador) return TOKENS;
    return { status: 401, cuerpo: { detail: "Credenciales incorrectas" } };
  },
  "POST /auth/refresh": (cuerpo) =>
    cuerpo?.refresh_token === TOKENS_GOOGLE.refresh_token ? TOKENS_GOOGLE : TOKENS,
  "POST /auth/logout": null,
  // Un destino de este mismo servidor: mandar el navegador a Google de verdad ataría el
  // test a una pantalla de terceros y a unas credenciales que no existen en CI.
  "GET /auth/google/inicio": { url: "/google-de-mentira?flujo=entrar", state: "state-de-prueba" },
  "GET /auth/google/confirmar": {
    url: "/google-de-mentira?flujo=confirmar",
    state: "state-de-prueba",
  },
  "GET /users/me": (_cuerpo, token) =>
    token === TOKENS_GOOGLE.access_token ? USUARIO_GOOGLE : USUARIO,
  "DELETE /users/me": null,
  "GET /notificaciones": { no_leidas: 2, items: [] },
  "GET /dia": {
    resumen: {
      fecha: "2026-09-08",
      programados: 2,
      cumplidos: 0,
      pendientes: 2,
      dia_completo: false,
      delta_hp_previsto: "-8",
      delta_hp_si_completo: "5",
    },
    habitos: HABITOS,
  },
  // El historial del panel (ADR-044): solo se lee la serie. Dos días completos y uno a
  // medias antes del día del test, para que el resumen y el calendario tengan qué pintar.
  "GET /boleta": {
    serie: [
      { fecha: "2026-09-05", programados: 2, cumplidos: 2, hp: "70", racha: 10 },
      { fecha: "2026-09-06", programados: 2, cumplidos: 2, hp: "75", racha: 11 },
      { fecha: "2026-09-07", programados: 2, cumplidos: 1, hp: "72", racha: 12 },
    ],
    por_habito: [],
  },
  // La agenda por días (ADR-045): una tarea para hoy y otra para dentro de dos días.
  "GET /agenda": [
    { id: 1, fecha: "2026-09-08", texto: "Comprar pan", hecha: false },
    { id: 2, fecha: "2026-09-10", texto: "Llamar al dentista", hecha: false },
  ],
  "GET /progreso": {
    nivel: 4,
    liga: "Bronce",
    xp_total: 640,
    xp_del_nivel: 40,
    xp_para_siguiente: 200,
  },
  // La lista completa, que «Hoy» pide para saber si un día vacío es de hábitos que
  // empiezan mañana. Los dos de siempre, activos desde antes del día del test.
  "GET /habits": HABITOS.map(({ habit_id, log: _log, ...resto }) => ({
    ...resto,
    id: habit_id,
    template_id: null,
    descripcion: null,
    frecuencia: "diario",
    dias_programados: [0, 1, 2, 3, 4, 5, 6],
    meta_metrica: null,
    activo: true,
    activo_desde: "2026-09-01",
    inactivo_desde: null,
    archivado: false,
    cooldown_hasta: null,
    creado_en: "2026-09-01T10:00:00Z",
  })),
  "GET /habits/resumen": {
    activos: 2,
    minimo: 3,
    maximo: 5,
    sin_evidencia: 0,
    max_sin_evidencia: 1,
  },
  "GET /meta/game-rules": {
    hp_max: 100,
    hp_low_threshold: 30,
    leagues: [
      { name: "Bronce", from_level: 1, to_level: 5 },
      { name: "Plata", from_level: 6, to_level: 10 },
    ],
  },
  "GET /push/clave": { clave: "clave-vapid-de-prueba" },
};

const servidor = createServer((peticion, respuesta) => {
  const trozos = [];
  peticion.on("data", (trozo) => trozos.push(trozo));
  peticion.on("end", () => {
    const ruta = new URL(peticion.url ?? "/", "http://localhost").pathname.replace("/api/v1", "");
    const clave = `${peticion.method} ${ruta}`;

    if (!(clave in RUTAS)) return responder(respuesta, 404, { detail: `Sin ruta para ${clave}` });

    const crudo = Buffer.concat(trozos).toString();
    const token = (peticion.headers.authorization ?? "").replace("Bearer ", "");
    const definicion = RUTAS[clave];
    const resultado =
      typeof definicion === "function"
        ? definicion(crudo ? JSON.parse(crudo) : null, token)
        : definicion;

    if (resultado === null) return respuesta.writeHead(204).end();
    if (resultado?.status) return responder(respuesta, resultado.status, resultado.cuerpo);
    return responder(respuesta, 200, resultado);
  });
});

function responder(respuesta, status, cuerpo) {
  const texto = JSON.stringify(cuerpo);
  respuesta.writeHead(status, {
    "Content-Type": "application/json",
    "Content-Length": Buffer.byteLength(texto),
  });
  respuesta.end(texto);
}

servidor.listen(PUERTO, "127.0.0.1", () => {
  console.log(`API de mentira escuchando en http://127.0.0.1:${PUERTO}`);
});
