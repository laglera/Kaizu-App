/**
 * Digital Asset Links: la prueba de que la app de Google Play y este dominio son la misma
 * cosa (Fase 6, ADR-033; runbook en [MOVIL.md](../../../../../MOVIL.md)).
 *
 * La aplicación de Play es una TWA: un contenedor que abre esta misma web a pantalla
 * completa. Android solo le quita la barra de direcciones si encuentra aquí la huella del
 * certificado con el que está firmada; si no la encuentra, la app se abre igual pero con
 * la barra de Chrome encima, que es exactamente el aspecto que nadie quiere después de
 * pasar por una tienda.
 *
 * **Inerte sin las dos variables**, como Sentry sin DSN o el push sin VAPID: mientras no
 * exista la app en Play no hay nada que declarar, y publicar un fichero con un paquete
 * inventado es peor que no publicarlo —cualquiera podría firmar una app con ese nombre y
 * este dominio estaría diciendo que es suya—. Las dos salen de Play Console y no antes:
 * la huella la genera la firma de Google al subir el primer paquete.
 */

// Se resuelve en cada petición: la huella se configura en el panel de despliegue y no
// debería hacer falta reconstruir la aplicación para publicarla.
export const dynamic = "force-dynamic";

export function GET() {
  const paquete = process.env.ANDROID_APP_PACKAGE?.trim();
  const huellas = (process.env.ANDROID_APP_FINGERPRINTS ?? "")
    .split(",")
    .map((huella) => huella.trim().toUpperCase())
    // 32 bytes en hexadecimal separados por dos puntos. Se filtra en vez de confiar:
    // una huella mal copiada aquí se traduce en una app que se abre con barra de
    // direcciones y sin ningún error que lo explique.
    .filter((huella) => /^([0-9A-F]{2}:){31}[0-9A-F]{2}$/.test(huella));

  if (!paquete || huellas.length === 0) {
    return new Response("Not Found", { status: 404 });
  }

  return Response.json(
    [
      {
        relation: ["delegate_permission/common.handle_all_urls"],
        target: {
          namespace: "android_app",
          package_name: paquete,
          // Suelen ser dos: la del certificado de subida y la que usa Play App Signing
          // para firmar lo que llega a los dispositivos. Con solo la primera, la app
          // funciona en las pruebas locales y falla al instalarse desde la tienda.
          sha256_cert_fingerprints: huellas,
        },
      },
    ],
    { headers: { "Cache-Control": "public, max-age=0, s-maxage=3600" } },
  );
}
