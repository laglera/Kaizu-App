import { Skeleton } from "@/components/ui";

/** La lista de hábitos: encabezado con sus dos acciones y las tarjetas. */
export default function CargandoHabitos() {
  return (
    <div className="flex flex-col gap-8">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="flex flex-col gap-2">
          <Skeleton className="h-8 w-48" />
          <Skeleton className="h-4 w-64" />
        </div>
        <div className="flex gap-2">
          <Skeleton className="rounded-control h-9 w-32" />
          <Skeleton className="rounded-control h-9 w-28" />
        </div>
      </div>

      <div className="flex flex-col gap-3">
        <Skeleton className="h-5 w-24" />
        {[0, 1, 2].map((i) => (
          <Skeleton key={i} className="rounded-caja h-36 w-full" />
        ))}
      </div>
    </div>
  );
}
