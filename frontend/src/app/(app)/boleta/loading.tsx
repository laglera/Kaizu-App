import { Skeleton } from "@/components/ui";

/** La boleta: cuatro cifras, el gráfico de vida y la tabla por hábito. */
export default function CargandoBoleta() {
  return (
    <div className="flex flex-col gap-8">
      <div className="flex flex-col gap-2">
        <Skeleton className="h-8 w-44" />
        <Skeleton className="h-4 w-80" />
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {[0, 1, 2, 3].map((i) => (
          <Skeleton key={i} className="rounded-caja h-28" />
        ))}
      </div>

      <div className="flex flex-col gap-3">
        <Skeleton className="h-5 w-48" />
        <Skeleton className="rounded-caja h-44 w-full" />
      </div>

      <div className="flex flex-col gap-3">
        <Skeleton className="h-5 w-28" />
        <Skeleton className="h-40 w-full" />
      </div>
    </div>
  );
}
