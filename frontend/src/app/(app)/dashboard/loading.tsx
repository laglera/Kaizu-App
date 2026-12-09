import { Skeleton } from "@/components/ui";

/** La silueta del panel: cabecera, y debajo hoy a la izquierda y el año y el mes a la derecha. */
export default function CargandoPanel() {
  return (
    <div className="flex flex-col gap-6 sm:gap-8">
      <div className="flex items-center justify-between">
        <Skeleton className="h-8 w-28" />
        <Skeleton className="h-11 w-32 rounded-full" />
      </div>
      <div className="grid items-start gap-6 lg:grid-cols-[minmax(20rem,24rem)_minmax(0,1fr)]">
        <Skeleton className="rounded-caja h-[32rem]" />
        <div className="flex flex-col gap-6">
          <Skeleton className="rounded-caja h-56" />
          <Skeleton className="rounded-caja h-96" />
        </div>
      </div>
    </div>
  );
}
