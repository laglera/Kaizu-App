import type { Metadata } from "next";

import { Alert, ButtonLink, Card } from "@/components/ui";
import { conectarStrava } from "@/lib/actions/integraciones";

export const metadata: Metadata = { title: "Conectando Strava · Kaizu" };

/**
 * Donde aterriza el navegador al volver de Strava.
 *
 * El código se canjea aquí, en el servidor de Next y con la sesión puesta, y no en la
 * API: así el `access_token` de Strava no pasa nunca por el JavaScript del navegador,
 * igual que los tokens de sesión (ADR-010).
 *
 * Se canjea al renderizar y no tras pulsar un botón porque el código de OAuth es de un
 * solo uso y caduca en minutos: pedir una confirmación aquí solo añadiría una pantalla
 * más entre "he dicho que sí en Strava" y "ya está conectado".
 */
export default async function CallbackStravaPage({
  searchParams,
}: PageProps<"/conexiones/strava">) {
  const params = await searchParams;
  const code = typeof params.code === "string" ? params.code : "";
  const state = typeof params.state === "string" ? params.state : "";
  const denegado = typeof params.error === "string" ? params.error : "";

  const estado = code && state ? await conectarStrava(code, state) : { error: "" };

  return (
    <Card className="flex flex-col gap-4">
      <h1>Conectar Strava</h1>

      {denegado ? (
        <Alert tipo="aviso">
          No has dado permiso, así que no hemos conectado nada. Puedes intentarlo cuando quieras.
        </Alert>
      ) : !code || !state ? (
        <Alert tipo="error">Este enlace no trae el código de autorización.</Alert>
      ) : estado.error ? (
        <Alert tipo="error">{estado.error}</Alert>
      ) : (
        <Alert tipo="exito">
          Strava está conectado. A partir de ahora traeremos tus actividades cada hora.
        </Alert>
      )}

      <div>
        <ButtonLink href="/conexiones">Ver mis conexiones</ButtonLink>
      </div>
    </Card>
  );
}
