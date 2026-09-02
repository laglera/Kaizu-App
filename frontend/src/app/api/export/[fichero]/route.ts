/**
 * Descarga de la exportación de datos.
 *
 * Es el único Route Handler de la aplicación, y existe por una razón concreta: una
 * descarga la inicia el navegador siguiendo un enlace, y el navegador no tiene el token
 * —vive en una cookie `httpOnly` que solo el servidor lee (ADR-010)—. Una Server Action
 * tampoco sirve: puede devolver datos, pero no una respuesta con `Content-Disposition`
 * que el navegador guarde como fichero.
 *
 * Así que el enlace apunta aquí, el servidor de Next añade la cabecera de autorización y
 * retransmite lo que responde la API sin tocarlo.
 */

import { NextResponse } from "next/server";

import { API_URL, PREFIJO } from "@/lib/api";
import { getAccessToken } from "@/lib/session";

// La lista es cerrada a propósito: sin ella, el segmento de ruta se concatenaría a la URL
// de la API y este endpoint sería un proxy autenticado a cualquier ruta del backend.
const FICHEROS: Record<string, string> = {
  "datos.json": "datos.json",
  "registros.csv": "registros.csv",
  "dias.csv": "dias.csv",
  "semanas.csv": "semanas.csv",
};

export async function GET(
  _peticion: Request,
  { params }: { params: Promise<{ fichero: string }> },
) {
  const { fichero } = await params;
  const destino = FICHEROS[fichero];
  if (!destino) return new NextResponse("No encontrado", { status: 404 });

  const token = await getAccessToken();
  if (!token) return NextResponse.redirect(new URL("/entrar", API_URL));

  const respuesta = await fetch(`${API_URL}${PREFIJO}/export/${destino}`, {
    headers: { Authorization: `Bearer ${token}` },
    cache: "no-store",
  });

  if (!respuesta.ok) {
    return new NextResponse("No se ha podido generar la exportación", {
      status: respuesta.status,
    });
  }

  return new NextResponse(respuesta.body, {
    status: 200,
    headers: {
      "Content-Type": respuesta.headers.get("content-type") ?? "application/octet-stream",
      "Content-Disposition":
        respuesta.headers.get("content-disposition") ?? `attachment; filename="${destino}"`,
      // Los datos personales no se guardan en ninguna caché intermedia.
      "Cache-Control": "no-store",
    },
  });
}
