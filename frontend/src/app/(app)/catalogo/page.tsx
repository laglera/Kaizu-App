import type { Metadata } from "next";

import { Propuestas } from "@/components/Propuestas";
import { ButtonLink } from "@/components/ui";
import { getPropuestas, getUsuario } from "@/lib/dal";

export const metadata: Metadata = { title: "Catálogo de la comunidad · Kaizu" };

export default async function CatalogoComunidadPage() {
  const [propuestas, usuario] = await Promise.all([getPropuestas(), getUsuario()]);

  return (
    <div className="flex flex-col gap-8">
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1>El catálogo lo hacemos entre todos</h1>
          <p className="text-texto-suave mt-1 max-w-prose text-sm">
            Propón el hábito que echas de menos y vota los de los demás. Todo lo que entra tiene que
            poder demostrarse: es lo que separa esta aplicación de una lista de buenas intenciones.
          </p>
        </div>
        <ButtonLink href="/habitos/elegir" variante="secundario">
          Ver el catálogo
        </ButtonLink>
      </header>

      <Propuestas datos={propuestas} usuario={usuario} />
    </div>
  );
}
