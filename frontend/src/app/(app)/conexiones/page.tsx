import type { Metadata } from "next";

import { Conexiones } from "@/components/Conexiones";
import { getIntegraciones } from "@/lib/dal";

export const metadata: Metadata = { title: "Conexiones · Kaizu" };

export default async function ConexionesPage() {
  const integraciones = await getIntegraciones();

  return (
    <div className="flex flex-col gap-6">
      <header>
        <h1>Conexiones</h1>
        <p className="text-texto-suave mt-1 max-w-prose text-sm">
          Kaizu puede dar por hechos tus hábitos de ejercicio con la actividad que ya registras en
          otro sitio. La evidencia la pone un tercero, así que es más difícil de falsear que una
          foto, no menos.
        </p>
      </header>

      <Conexiones datos={integraciones} />
    </div>
  );
}
