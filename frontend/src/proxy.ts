/**
 * Se ejecuta antes de cada navegación.
 *
 * Hace dos cosas que ningún otro sitio puede hacer bien:
 *
 * 1. **Renueva el access token.** Es el único punto del ciclo de render que puede
 *    escribir cookies durante una navegación normal: un Server Component no puede. Sin
 *    esto, la sesión se caería cada 30 minutos aunque el refresh siga vivo 30 días.
 * 2. **Aparta al usuario de donde no le toca**: sin sesión fuera de la aplicación, y con
 *    sesión fuera de las pantallas de acceso.
 * 3. **Firma cada respuesta con su política de contenido** (Fase 8, ADR-037). El nonce
 *    tiene que ser distinto en cada petición y solo aquí se sabe cuál es: es el único
 *    punto por el que pasan todas las navegaciones antes de que se pinte nada.
 *
 * La comprobación es optimista: mira si hay cookie, no si el token es válido. La
 * autorización de verdad la hace el backend en cada petición.
 */

import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";

import { politica } from "@/lib/csp";
import { COOKIE_ACCESS, COOKIE_REFRESH, opcionesCookie } from "@/lib/session";
import type { TokenPair } from "@/lib/types";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

const RUTAS_PUBLICAS = [
  "/entrar",
  "/crear-cuenta",
  "/recuperar-password",
  "/restablecer-password",
  "/verificar-email",
];

/**
 * Rutas abiertas a todo el mundo, con sesión o sin ella.
 *
 * Distintas de las públicas: a `/entrar` con sesión no se debe llegar —de ahí la
 * redirección a /dashboard—, pero una boleta compartida tiene que abrirse igual la vea un
 * desconocido desde Twitter o su propio autor con la sesión puesta. Si a este último lo
 * mandáramos al dashboard, no habría forma de comprobar qué está enseñando su enlace.
 */
const RUTAS_ABIERTAS = ["/b/"];

export async function proxy(request: NextRequest) {
  const { pathname } = request.nextUrl;
  const seguridad = prepararSeguridad(request);

  if (RUTAS_ABIERTAS.some((ruta) => pathname.startsWith(ruta))) {
    return seguridad.aplicar(NextResponse.next(seguridad.contexto));
  }

  const esPublica = RUTAS_PUBLICAS.some((ruta) => pathname.startsWith(ruta));

  let access = request.cookies.get(COOKIE_ACCESS)?.value ?? null;
  const refresh = request.cookies.get(COOKIE_REFRESH)?.value ?? null;
  let tokensNuevos: TokenPair | null = null;

  if (!access && refresh) {
    tokensNuevos = await renovar(refresh);
    access = tokensNuevos?.access_token ?? null;
  }

  const respuesta = decidirDestino(
    request,
    pathname,
    esPublica,
    Boolean(access),
    Boolean(refresh),
    seguridad.contexto,
  );

  if (tokensNuevos) {
    respuesta.cookies.set(COOKIE_ACCESS, tokensNuevos.access_token, {
      ...opcionesCookie,
      maxAge: tokensNuevos.expires_in,
    });
    respuesta.cookies.set(COOKIE_REFRESH, tokensNuevos.refresh_token, {
      ...opcionesCookie,
      maxAge: 60 * 60 * 24 * 30,
    });
  } else if (!access && refresh) {
    // El refresh tampoco vale: se limpia para no reintentarlo en cada navegación.
    respuesta.cookies.delete(COOKIE_REFRESH);
  }

  return seguridad.aplicar(respuesta);
}

/**
 * Prepara el nonce y la política de esta petición.
 *
 * La cabecera se pone dos veces y no es un descuido: en la **petición** para que Next lea
 * el nonce de ahí y se lo ponga a sus propios scripts, y en la **respuesta** para que el
 * navegador la haga cumplir. Sin la primera, los scripts de Next salen sin nonce y con
 * `strict-dynamic` no se ejecuta ninguno: pantalla en blanco.
 */
function prepararSeguridad(request: NextRequest) {
  const desarrollo = process.env.NODE_ENV !== "production";
  const nonce = Buffer.from(crypto.randomUUID()).toString("base64");
  const csp = politica(nonce, desarrollo);

  const cabeceras = new Headers(request.headers);
  cabeceras.set("x-nonce", nonce);
  cabeceras.set("Content-Security-Policy", csp);

  return {
    contexto: { request: { headers: cabeceras } },
    aplicar(respuesta: NextResponse) {
      respuesta.headers.set("Content-Security-Policy", csp);
      return respuesta;
    },
  };
}

function decidirDestino(
  request: NextRequest,
  pathname: string,
  esPublica: boolean,
  haySesion: boolean,
  hayRefresh: boolean,
  contexto: { request: { headers: Headers } },
) {
  if (!haySesion && !esPublica && pathname !== "/") {
    const destino = new URL("/entrar", request.url);
    // Se recuerda a dónde iba para devolverlo ahí tras identificarse.
    if (pathname !== "/dashboard") destino.searchParams.set("volver_a", pathname);
    return NextResponse.redirect(destino);
  }
  // `/verificar-email` se deja pasar con sesión: el enlace del correo puede abrirse en el
  // mismo navegador donde ya se está dentro.
  if (haySesion && esPublica && !pathname.startsWith("/verificar-email")) {
    return NextResponse.redirect(new URL("/dashboard", request.url));
  }
  if (pathname === "/") {
    return NextResponse.redirect(
      new URL(haySesion || hayRefresh ? "/dashboard" : "/entrar", request.url),
    );
  }
  return NextResponse.next(contexto);
}

async function renovar(refresh: string): Promise<TokenPair | null> {
  try {
    const respuesta = await fetch(`${API_URL}/api/v1/auth/refresh`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh_token: refresh }),
      cache: "no-store",
    });
    if (!respuesta.ok) return null;
    return (await respuesta.json()) as TokenPair;
  } catch {
    // La API caída no puede traducirse en cerrar la sesión de todo el mundo.
    return null;
  }
}

export const config = {
  // Se excluyen los estáticos: renovar el token no tiene sentido al pedir un icono.
  //
  // `sw.js` y `manifest.webmanifest` van en la lista por un motivo distinto y más grave
  // que el rendimiento: el navegador los pide **sin cookies**, así que el proxy los veía
  // como una visita sin sesión y los redirigía a /entrar. Un service worker que responde
  // 307 no se registra, y sin registro no hay notificaciones push.
  //
  // `offline.html` está por lo mismo llevado al extremo: el service worker se la guarda al
  // instalarse, y si el proxy la redirige a /entrar lo que acaba guardado como "pantalla
  // sin conexión" es la pantalla de acceso. Nadie lo vería hasta quedarse sin red.
  //
  // `.well-known` es el tercer caso de lo mismo: quien pide `assetlinks.json` es el
  // verificador de Android, que no tiene sesión ni la va a tener.
  matcher: [
    "/((?!_next/static|_next/image|favicon.ico|sw.js|offline.html|manifest.webmanifest|\\.well-known|.*\\.(?:svg|png|jpg|jpeg|gif|webp)$).*)",
  ],
};
