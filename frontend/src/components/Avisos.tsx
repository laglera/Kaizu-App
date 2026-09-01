"use client";

import { useEffect, useState, useTransition } from "react";

import { Button, Card } from "@/components/ui";
import { borrarPush, registrarPush } from "@/lib/actions/push";

/**
 * Activar los avisos del navegador.
 *
 * Todo esto vive en el cliente porque las tres piezas —permiso, service worker y
 * suscripción— solo existen ahí. El servidor solo guarda el resultado.
 *
 * **No se pide el permiso al entrar.** Un navegador que pregunta por notificaciones en el
 * primer segundo recibe un "no" que después no se puede deshacer sin ir a los ajustes del
 * sistema: el permiso se pide cuando alguien pulsa el botón, habiendo leído para qué es.
 */
export function ActivarAvisos({ clavePublica }: { clavePublica: string }) {
  const [estado, setEstado] = useState<"cargando" | "sin-soporte" | "activo" | "inactivo">(
    "cargando",
  );
  const [error, setError] = useState<string | null>(null);
  const [pendiente, startTransition] = useTransition();

  useEffect(() => {
    // Todo el estado se resuelve dentro de la promesa, incluida la comprobación de
    // soporte: un `setEstado` en el cuerpo del efecto encadena un render extra en cuanto
    // el componente se monta, y el linter de React lo rechaza con razón.
    let montado = true;

    void (async () => {
      // `serviceWorker` y `PushManager` faltan en Safari sin la app instalada y en
      // cualquier contexto no seguro. Decirlo es mejor que enseñar un botón inútil.
      if (!("serviceWorker" in navigator) || !("PushManager" in window)) {
        if (montado) setEstado("sin-soporte");
        return;
      }
      try {
        const registro = await navigator.serviceWorker.getRegistration();
        const suscripcion = (await registro?.pushManager.getSubscription()) ?? null;
        if (montado) setEstado(suscripcion ? "activo" : "inactivo");
      } catch {
        if (montado) setEstado("inactivo");
      }
    })();

    return () => {
      montado = false;
    };
  }, []);

  async function activar() {
    setError(null);
    const permiso = await Notification.requestPermission();
    if (permiso !== "granted") {
      setError(
        "El navegador ha bloqueado los avisos. Puedes volver a permitirlos desde sus ajustes de sitio.",
      );
      return;
    }

    const registro = await navigator.serviceWorker.register("/sw.js");
    const suscripcion = await registro.pushManager.subscribe({
      // Sin esto, Chrome rechaza la suscripción: obliga a que todo push tenga contenido
      // visible, precisamente para que nadie use el canal para rastrear en silencio.
      userVisibleOnly: true,
      applicationServerKey: base64UrlABytes(clavePublica),
    });

    const json = suscripcion.toJSON();
    const resultado = await registrarPush(
      suscripcion.endpoint,
      json.keys?.p256dh ?? "",
      json.keys?.auth ?? "",
    );
    if (resultado.error) setError(resultado.error);
    else setEstado("activo");
  }

  async function desactivar() {
    const registro = await navigator.serviceWorker.getRegistration();
    const suscripcion = await registro?.pushManager.getSubscription();
    if (suscripcion) {
      await borrarPush(suscripcion.endpoint);
      await suscripcion.unsubscribe();
    }
    setEstado("inactivo");
  }

  return (
    <Card className="flex flex-col gap-3">
      <div>
        <h2>Avisos en el móvil</h2>
        <p className="text-texto-suave mt-1 text-sm">
          Solo lo que caduca: el hábito que queda pendiente al final del día, la evidencia que
          espera tu voto, el reto que acaba. Los aplausos y las novedades del clan se quedan en la
          campana.
        </p>
      </div>

      {estado === "sin-soporte" ? (
        <p className="text-texto-suave text-sm">
          Este navegador no admite avisos. En iPhone hay que añadir Kaizu a la pantalla de inicio
          primero.
        </p>
      ) : (
        <div>
          <Button
            variante={estado === "activo" ? "secundario" : "primario"}
            disabled={pendiente || estado === "cargando"}
            onClick={() =>
              startTransition(async () => {
                try {
                  if (estado === "activo") await desactivar();
                  else await activar();
                } catch {
                  setError("No hemos podido configurar los avisos en este navegador.");
                }
              })
            }
          >
            {estado === "activo" ? "Desactivar los avisos" : "Activar los avisos"}
          </Button>
        </div>
      )}

      {error ? <p className="text-peligro text-sm">{error}</p> : null}
    </Card>
  );
}

/**
 * La clave VAPID viaja en base64url y `subscribe()` exige un `Uint8Array`.
 *
 * base64url cambia `+/` por `-_` y se come el relleno, así que hay que deshacer las dos
 * cosas antes de que `atob` la entienda.
 */
function base64UrlABytes(base64url: string): Uint8Array<ArrayBuffer> {
  const relleno = "=".repeat((4 - (base64url.length % 4)) % 4);
  const base64 = (base64url + relleno).replace(/-/g, "+").replace(/_/g, "/");
  const binario = atob(base64);

  // Se reserva el `ArrayBuffer` a mano en vez de usar `Uint8Array.from`: el tipo que
  // devuelve ese atajo es `Uint8Array<ArrayBufferLike>`, que podría estar respaldado por
  // un `SharedArrayBuffer`, y `subscribe()` solo acepta un búfer normal.
  const bytes = new Uint8Array(new ArrayBuffer(binario.length));
  for (let i = 0; i < binario.length; i += 1) bytes[i] = binario.charCodeAt(i);
  return bytes;
}
