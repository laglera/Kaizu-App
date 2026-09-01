import { Skeleton } from "@/components/ui";

/**
 * Esqueleto por defecto de las pantallas con sesión.
 *
 * Todas piden datos al backend en el servidor, así que sin esto la navegación se queda
 * en la pantalla anterior hasta que la respuesta llega. El esqueleto tiene la silueta de
 * lo que viene (encabezado, un bloque ancho, una lista) para que al llegar el contenido
 * nada se mueva de sitio. Las pantallas con una forma muy distinta traen el suyo propio.
 */
export default function Cargando() {
  return (
    <div className="flex flex-col gap-8">
      <div className="flex flex-col gap-2">
        <Skeleton className="h-8 w-56" />
        <Skeleton className="h-4 w-72" />
      </div>
      <Skeleton className="rounded-caja h-28 w-full" />
      <div className="flex flex-col gap-3">
        <Skeleton className="h-5 w-40" />
        <Skeleton className="rounded-caja h-24 w-full" />
        <Skeleton className="rounded-caja h-24 w-full" />
      </div>
    </div>
  );
}
