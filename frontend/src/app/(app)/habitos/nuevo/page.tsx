import type { Metadata } from "next";

import { HabitForm } from "@/components/forms/HabitForm";
import { getResumenHabitos } from "@/lib/dal";

export const metadata: Metadata = { title: "Nuevo hábito · Kaizu" };

export default async function NuevoHabitoPage() {
  const resumen = await getResumenHabitos();
  // La opción de "sin evidencia" solo aparece si le queda la única plaza que hay. Un menú
  // que ofrece algo y luego lo rechaza con un 409 es peor que un menú que no lo ofrece.
  const puedeSinEvidencia = resumen.sin_evidencia < resumen.max_sin_evidencia;

  return (
    <div className="flex flex-col gap-8">
      <header>
        <h1>Crear un hábito</h1>
        <p className="text-texto-suave mt-1 max-w-prose text-sm">
          A tu medida. Lo importante es que se pueda demostrar: cada día tendrás que subir la
          evidencia que elijas aquí.
          {puedeSinEvidencia
            ? " Para lo que no se puede fotografiar sin montar un teatro —dejar de fumar, no picar entre horas— puedes marcar uno sin prueba, a cambio de la mitad de XP."
            : " Ya tienes tu hábito sin evidencia; el resto se demuestran."}
        </p>
      </header>

      <HabitForm puedeSinEvidencia={puedeSinEvidencia} />
    </div>
  );
}
