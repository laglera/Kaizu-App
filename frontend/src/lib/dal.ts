/**
 * Capa de acceso a datos del usuario en sesión.
 *
 * Todo lo que necesita autenticación pasa por aquí, y no por `apiFetch` suelto en cada
 * página. Es lo que hace que "esta pantalla requiere sesión" sea una sola línea y no una
 * comprobación que alguien puede olvidarse de escribir en la próxima página.
 *
 * `cache()` de React deduplica dentro de una misma petición: el layout y la página piden
 * el perfil por separado y el backend lo sirve una vez.
 */

import "server-only";

import { redirect } from "next/navigation";
import { cache } from "react";

import { ApiError, PREFIJO, apiFetch } from "./api";
import { getAccessToken } from "./session";
import type {
  ActiveHabitsSummary,
  Boleta,
  BuddyEstado,
  ColaJurado,
  ClavePush,
  Tablon,
  EstadoCompartir,
  EstadoRetos,
  Logros,
  Clasificacion,
  ResultadoTemporada,
  DiaDelClan,
  EstadoClan,
  ColaModeracion,
  Dia,
  DiaDelCompanero,
  Habit,
  HabitTemplate,
  Notificaciones,
  ProgresoNivel,
  SaldoDescanso,
  Articulo,
  Sugerencias,
  Integraciones,
  Analitica,
  Propuestas,
  Conversion,
  Factura,
  Premium,
  TemaInterfaz,
  UserMe,
} from "./types";

async function conSesion<T>(path: string, opciones: Parameters<typeof apiFetch>[1] = {}) {
  const token = await getAccessToken();
  if (!token) redirect("/entrar");
  try {
    return await apiFetch<T>(path, { ...opciones, token });
  } catch (error) {
    // El access token pudo caducar entre el chequeo de `proxy.ts` y esta llamada. Volver
    // a /entrar es correcto: `proxy.ts` intentará el refresh en esa navegación y, si el
    // refresh sigue vivo, el usuario vuelve a su sitio sin escribir la contraseña.
    if (error instanceof ApiError && error.esNoAutorizado) redirect("/entrar");
    throw error;
  }
}

/**
 * El perfil, cacheado por token.
 *
 * Existe aparte de `getUsuario` para que el tema del layout raíz y el perfil del layout
 * de la aplicación compartan la misma llamada: `cache()` deduplica por función y
 * argumentos, así que dos envoltorios sobre esta comparten respuesta y el backend la
 * sirve una vez.
 */
const perfil = cache(async (token: string): Promise<UserMe> => {
  return apiFetch<UserMe>(`${PREFIJO}/users/me`, { token });
});

export const getUsuario = cache(async (): Promise<UserMe> => {
  const token = await getAccessToken();
  if (!token) redirect("/entrar");
  try {
    return await perfil(token);
  } catch (error) {
    if (error instanceof ApiError && error.esNoAutorizado) redirect("/entrar");
    throw error;
  }
});

/**
 * El tema con el que pintar la interfaz, para el layout raíz.
 *
 * No redirige y no falla: este layout envuelve también las pantallas sin sesión y la
 * pública de la boleta compartida. Sin sesión —o si la API no contesta— se pinta el tema
 * libre, que es el de siempre.
 */
export const getTema = cache(async (): Promise<TemaInterfaz> => {
  const token = await getAccessToken();
  if (!token) return "kaizu";
  try {
    return (await perfil(token)).tema;
  } catch {
    return "kaizu";
  }
});

export const getHabitos = cache(async (incluirArchivados = false): Promise<Habit[]> => {
  const query = incluirArchivados ? "?incluir_archivados=true" : "";
  return conSesion<Habit[]>(`${PREFIJO}/habits${query}`);
});

export const getResumenHabitos = cache(async (): Promise<ActiveHabitsSummary> => {
  return conSesion<ActiveHabitsSummary>(`${PREFIJO}/habits/resumen`);
});

export const getCatalogo = cache(async (): Promise<HabitTemplate[]> => {
  return conSesion<HabitTemplate[]>(`${PREFIJO}/habit-templates`);
});

// --- Fase 2 ---

export const getDia = cache(async (): Promise<Dia> => {
  return conSesion<Dia>(`${PREFIJO}/dia`);
});

export const getProgreso = cache(async (): Promise<ProgresoNivel> => {
  return conSesion<ProgresoNivel>(`${PREFIJO}/progreso`);
});

export const getBoleta = cache(async (dias = 30): Promise<Boleta> => {
  return conSesion<Boleta>(`${PREFIJO}/boleta?dias=${dias}`);
});

export const getNotificaciones = cache(async (): Promise<Notificaciones> => {
  return conSesion<Notificaciones>(`${PREFIJO}/notificaciones`);
});

export const getBuddy = cache(async (): Promise<BuddyEstado> => {
  return conSesion<BuddyEstado>(`${PREFIJO}/buddy`);
});

/**
 * El día del compañero. Devuelve `null` en lugar de propagar cuando no hay pareja: para
 * la pantalla, "aún no tienes compañero" es un estado normal y no un error.
 */
export const getDiaDelCompanero = cache(async (): Promise<DiaDelCompanero | null> => {
  try {
    return await conSesion<DiaDelCompanero>(`${PREFIJO}/buddy/dia`);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) return null;
    throw error;
  }
});

/**
 * La tienda y el descanso exigen cuenta desbloqueada. Un 403 aquí no es un fallo: es que
 * la cuenta está a 0 de vida, y la pantalla lo cuenta con su propio mensaje.
 */
async function siNoEstaBloqueado<T>(path: string): Promise<T | null> {
  try {
    return await conSesion<T>(path);
  } catch (error) {
    if (error instanceof ApiError && error.status === 403) return null;
    throw error;
  }
}

export const getDescanso = cache(async (): Promise<SaldoDescanso | null> => {
  return siNoEstaBloqueado<SaldoDescanso>(`${PREFIJO}/descanso`);
});

export const getTienda = cache(async (): Promise<Articulo[] | null> => {
  return siNoEstaBloqueado<Articulo[]>(`${PREFIJO}/tienda`);
});

export const getColaModeracion = cache(async (): Promise<ColaModeracion> => {
  return conSesion<ColaModeracion>(`${PREFIJO}/admin/cola`);
});

// --- Fase 3 ---

export const getClan = cache(async (): Promise<EstadoClan> => {
  return conSesion<EstadoClan>(`${PREFIJO}/clanes`);
});

/**
 * El día de cada miembro del clan. `null` en lugar de propagar cuando no hay clan: para
 * la pantalla, "aún no estás en ninguno" es un estado normal y no un error.
 */
export const getDiaDelClan = cache(async (): Promise<DiaDelClan | null> => {
  try {
    return await conSesion<DiaDelClan>(`${PREFIJO}/clanes/dia`);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) return null;
    throw error;
  }
});

/** Lo que espera el voto de esta persona. Vacío y apagado si su clan no juzga. */
export const getColaJurado = cache(async (): Promise<ColaJurado> => {
  return conSesion<ColaJurado>(`${PREFIJO}/jurado`);
});

/** La clasificación de la división de esta persona. Entrar inscribe en la temporada. */
export const getClasificacion = cache(async (): Promise<Clasificacion> => {
  return conSesion<Clasificacion>(`${PREFIJO}/liga`);
});

export const getTemporadaAnterior = cache(async (): Promise<ResultadoTemporada | null> => {
  return conSesion<ResultadoTemporada | null>(`${PREFIJO}/liga/anterior`);
});

export const getRetos = cache(async (): Promise<EstadoRetos> => {
  return conSesion<EstadoRetos>(`${PREFIJO}/retos`);
});

export const getLogros = cache(async (): Promise<Logros> => {
  return conSesion<Logros>(`${PREFIJO}/logros`);
});

export const getBoletaCompartida = cache(async (): Promise<EstadoCompartir> => {
  return conSesion<EstadoCompartir>(`${PREFIJO}/boleta/compartir`);
});

/** La clave VAPID pública. No necesita sesión: va incrustada en el bundle del navegador. */
export const getClavePush = cache(async (): Promise<ClavePush> => {
  return apiFetch<ClavePush>(`${PREFIJO}/push/clave`);
});

/** El tablón del clan. `null` si no está en ninguno, que es un estado normal. */
export const getTablon = cache(async (): Promise<Tablon | null> => {
  try {
    return await conSesion<Tablon>(`${PREFIJO}/clanes/tablon`);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) return null;
    throw error;
  }
});

// --- Fase 4 ---

/** Lo que el sistema propone ajustar. Vacío es el estado normal, no un fallo. */
export const getSugerencias = cache(async (): Promise<Sugerencias> => {
  return conSesion<Sugerencias>(`${PREFIJO}/sugerencias`);
});

/** Qué servicios hay conectados y qué se ha traído de ellos. */
export const getIntegraciones = cache(async (): Promise<Integraciones> => {
  return conSesion<Integraciones>(`${PREFIJO}/integraciones`);
});

/** La analítica de un periodo. `dias` es la ventana: 30, 90 o 365. */
export const getAnalitica = cache(async (dias = 90): Promise<Analitica> => {
  return conSesion<Analitica>(`${PREFIJO}/analitica?dias=${dias}`);
});

/** Lo que la comunidad propone para el catálogo, con lo ya resuelto detrás. */
export const getPropuestas = cache(async (): Promise<Propuestas> => {
  return conSesion<Propuestas>(`${PREFIJO}/propuestas`);
});

// --- Fase 5 ---

/** El estado de la suscripción, lo que incluye y lo que no. */
export const getPremium = cache(async (): Promise<Premium> => {
  return conSesion<Premium>(`${PREFIJO}/premium`);
});

/**
 * El historial de cobros. Lista vacía si no hay suscripción o si Stripe no responde:
 * para esta pantalla, "todavía no te hemos cobrado nada" es un estado normal.
 */
export const getFacturas = cache(async (): Promise<Factura[]> => {
  return conSesion<Factura[]>(`${PREFIJO}/premium/facturas`);
});

/** El embudo de conversión. Exige permiso de moderación en el backend. */
export const getConversion = cache(async (): Promise<Conversion> => {
  return conSesion<Conversion>(`${PREFIJO}/admin/conversion`);
});
