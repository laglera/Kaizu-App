import type { Metadata } from "next";

import { HabitCard } from "@/components/HabitCard";
import { Sugerencias } from "@/components/Sugerencias";
import { ButtonLink, EmptyState } from "@/components/ui";
import { getHabitos, getResumenHabitos, getSugerencias } from "@/lib/dal";

export const metadata: Metadata = { title: "Mis hábitos · Kaizu" };

export default async function HabitosPage() {
  const [habitos, resumen, sugerencias] = await Promise.all([
    getHabitos(true),
    getResumenHabitos(),
    getSugerencias(),
  ]);

  const activos = habitos.filter((h) => h.activo);
  const inactivos = habitos.filter((h) => !h.activo && !h.archivado);
  const archivados = habitos.filter((h) => h.archivado);

  return (
    <div className="flex flex-col gap-8">
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1>Mis hábitos</h1>
          <p className="text-texto-suave mt-1 max-w-prose text-sm">
            {resumen.activos} {resumen.activos === 1 ? "activo" : "activos"}. Los que lleves los
            decides tú: fallar uno resta lo mismo tengas tres o diez.
          </p>
        </div>
        <div className="flex gap-2">
          <ButtonLink href="/habitos/elegir" variante="secundario">
            Del catálogo
          </ButtonLink>
          <ButtonLink href="/habitos/nuevo">Crear el mío</ButtonLink>
        </div>
      </header>

      {habitos.length === 0 ? (
        <EmptyState
          titulo="Aún no has creado ningún hábito"
          descripcion="Empieza por el catálogo si no sabes por dónde tirar, o crea uno a tu medida."
        >
          <ButtonLink href="/habitos/elegir">Ver el catálogo</ButtonLink>
        </EmptyState>
      ) : null}

      <Sugerencias items={sugerencias.items} ventanaDias={sugerencias.ventana_dias} />

      <Seccion titulo="Activos" habitos={activos} />
      <Seccion titulo="Sin activar" habitos={inactivos} />
      <Seccion
        titulo="Archivados"
        habitos={archivados}
        nota="Se guardan para que tu histórico y tus estadísticas sigan cuadrando."
      />
    </div>
  );
}

function Seccion({
  titulo,
  habitos,
  nota,
}: {
  titulo: string;
  habitos: Awaited<ReturnType<typeof getHabitos>>;
  nota?: string;
}) {
  if (habitos.length === 0) return null;
  return (
    <section>
      <h2>{titulo}</h2>
      {nota ? <p className="text-texto-suave mt-1 text-xs">{nota}</p> : null}
      <ul className="mt-3 flex flex-col gap-3">
        {habitos.map((habit) => (
          <HabitCard key={habit.id} habit={habit} />
        ))}
      </ul>
    </section>
  );
}
