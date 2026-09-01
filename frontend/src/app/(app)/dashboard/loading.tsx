import { Skeleton } from "@/components/ui";

/** El día de hoy: saludo, HUD, resumen y la lista de hábitos pendientes. */
export default function CargandoDashboard() {
  return (
    <div className="flex flex-col gap-8">
      <div className="flex flex-col gap-2">
        <Skeleton className="h-8 w-64" />
        <Skeleton className="h-4 w-48" />
      </div>

      <Skeleton className="rounded-caja h-32 w-full" />
      <Skeleton className="rounded-caja h-20 w-full" />

      <div className="flex flex-col gap-3">
        <Skeleton className="h-5 w-44" />
        {[0, 1, 2].map((i) => (
          <Skeleton key={i} className="rounded-caja h-28 w-full" />
        ))}
      </div>
    </div>
  );
}
