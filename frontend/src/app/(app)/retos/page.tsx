import type { Metadata } from "next";

import { CancelarInvitacionReto, CrearReto, Marcador } from "@/components/Retos";
import { EmptyState } from "@/components/ui";
import { getHabitos, getRetos } from "@/lib/dal";

export const metadata: Metadata = { title: "Retos · Kaizu" };

export default async function RetosPage() {
  const [estado, habitos] = await Promise.all([getRetos(), getHabitos()]);
  const activos = habitos.filter((h) => h.activo);

  return (
    <div className="flex flex-col gap-6">
      <header>
        <h1>Retos</h1>
        <p className="text-texto-suave mt-1 max-w-prose text-sm">
          Un hábito y un plazo contra alguien. A diferencia del clan, se acaba: un compromiso con
          fecha de fin es más fácil de aceptar que uno indefinido.
        </p>
      </header>

      {estado.activo ? (
        <Marcador reto={estado.activo} />
      ) : (
        <>
          <CrearReto habitos={activos} />
          {estado.invitacion_abierta ? <CancelarInvitacionReto /> : null}
        </>
      )}

      {estado.historial.length > 0 ? (
        <section className="flex flex-col gap-3">
          <h2>Retos anteriores</h2>
          {estado.historial.map((reto) => (
            <Marcador key={reto.id} reto={reto} />
          ))}
        </section>
      ) : estado.activo ? null : (
        <EmptyState
          titulo="Todavía no has retado a nadie"
          descripcion="Crea un reto y comparte el enlace con quien quieras medirte."
        />
      )}
    </div>
  );
}
