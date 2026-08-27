import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { HabitForm } from "@/components/forms/HabitForm";
import { getHabitos } from "@/lib/dal";

export const metadata: Metadata = { title: "Editar hábito · Kaizu" };

export default async function EditarHabitoPage({ params }: PageProps<"/habitos/[id]/editar">) {
  const { id } = await params;
  const habitos = await getHabitos(true);
  const habit = habitos.find((h) => String(h.id) === id);

  if (!habit) notFound();

  return (
    <div className="flex flex-col gap-8">
      <header>
        <h1 className="text-2xl font-semibold tracking-tight">Editar hábito</h1>
        <p className="text-texto-suave mt-1 text-sm">
          Puedes ajustar el nombre, el criterio y los días. Para sacarlo de tu lista activa, usa el
          botón de la tarjeta.
        </p>
      </header>

      <HabitForm habit={habit} />
    </div>
  );
}
