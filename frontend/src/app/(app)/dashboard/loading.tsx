import { Skeleton } from "@/components/ui";

/** La silueta del panel: cabecera, resumen anual, y debajo hoy y el calendario. */
export default function CargandoPanel() {
  return (
    <div className="flex flex-col gap-5">
      <div className="flex items-center justify-between">
        <Skeleton className="h-8 w-40" />
        <Skeleton className="h-9 w-28" />
      </div>
      <Skeleton className="rounded-caja h-48 w-full" />
      <div className="grid gap-5 lg:grid-cols-[minmax(16rem,20rem)_1fr]">
        <Skeleton className="rounded-caja h-96" />
        <Skeleton className="rounded-caja h-96" />
      </div>
    </div>
  );
}
