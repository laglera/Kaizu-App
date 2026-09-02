import type { Metadata } from "next";

import { CatalogPicker } from "@/components/CatalogPicker";
import { ButtonLink } from "@/components/ui";
import { getCatalogo, getHabitos, getResumenHabitos } from "@/lib/dal";

export const metadata: Metadata = { title: "Elegir hábitos · Kaizu" };

export default async function ElegirHabitosPage() {
  const [catalogo, habitos, resumen] = await Promise.all([
    getCatalogo(),
    getHabitos(true),
    getResumenHabitos(),
  ]);

  const yaElegidas = habitos.map((h) => h.template_id).filter((id): id is number => id !== null);

  return (
    <div className="flex flex-col gap-8">
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1>Elegir hábitos</h1>
          <p className="text-texto-suave mt-1 max-w-prose text-sm">
            Entre {resumen.minimo} y {resumen.maximo} hábitos. Fallar uno resta lo mismo tengas 3 o
            5, así que elegir más no te penaliza: elige los que de verdad quieres sostener.
          </p>
        </div>
        <div className="flex gap-2">
          <ButtonLink href="/catalogo" variante="secundario">
            Proponer y votar
          </ButtonLink>
          <ButtonLink href="/habitos/nuevo" variante="secundario">
            Crear el mío
          </ButtonLink>
          <ButtonLink href="/habitos">Ya está</ButtonLink>
        </div>
      </header>

      <CatalogPicker plantillas={catalogo} yaElegidas={yaElegidas} resumen={resumen} />
    </div>
  );
}
