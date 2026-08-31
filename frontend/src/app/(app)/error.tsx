"use client";

import { useEffect } from "react";

import { Button, ButtonLink, Card } from "@/components/ui";

/**
 * Frontera de error de las pantallas con sesión.
 *
 * Da dos salidas y no una: reintentar, que es lo que arregla un fallo pasajero del
 * backend sin perder el sitio, y volver a hoy, que es lo que arregla el resto. Una
 * pantalla de error sin salida es una sesión terminada.
 *
 * El `digest` es lo único que se enseña del fallo: el mensaje real puede llevar rutas
 * internas o datos de la petición, y en producción Next ya lo sustituye por ese
 * identificador, que es lo que sirve para buscarlo en los registros.
 */
export default function ErrorApp({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  useEffect(() => {
    console.error(error);
  }, [error]);

  return (
    <div className="flex flex-col gap-6">
      <header>
        <h1>Algo ha fallado</h1>
        <p className="text-texto-suave mt-1 max-w-prose text-sm">
          No hemos podido cargar esta pantalla. Tu progreso no se ha tocado: los hábitos, la vida y
          la racha están guardados en el servidor.
        </p>
      </header>

      <Card className="flex flex-col gap-4">
        <h2>Qué puedes hacer</h2>
        <div className="flex flex-wrap gap-3">
          <Button onClick={reset}>Reintentar</Button>
          <ButtonLink href="/dashboard" variante="secundario">
            Volver a hoy
          </ButtonLink>
        </div>
        {error.digest ? (
          <p className="text-texto-suave text-xs">
            Si vuelve a pasar, este es el código del fallo:{" "}
            <code className="font-mono">{error.digest}</code>
          </p>
        ) : null}
      </Card>
    </div>
  );
}
