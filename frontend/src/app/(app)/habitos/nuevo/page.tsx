import type { Metadata } from "next";

import { HabitForm } from "@/components/forms/HabitForm";

export const metadata: Metadata = { title: "Nuevo hábito · Kaizu" };

export default function NuevoHabitoPage() {
  return (
    <div className="flex flex-col gap-8">
      <header>
        <h1 className="text-2xl font-semibold tracking-tight">Crear un hábito</h1>
        <p className="text-texto-suave mt-1 max-w-xl text-sm">
          A tu medida. Lo importante es que se pueda demostrar: cada día tendrás que subir la
          evidencia que elijas aquí.
        </p>
      </header>

      <HabitForm />
    </div>
  );
}
