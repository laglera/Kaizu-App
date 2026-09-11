import type { Metadata } from "next";

import { AceptarReto } from "@/components/Retos";
import { Card, EmptyState } from "@/components/ui";
import { ApiError, PREFIJO, apiFetch } from "@/lib/api";
import { getHabitos } from "@/lib/dal";
import { getAccessToken } from "@/lib/session";
import type { PreviewReto } from "@/lib/types";

export const metadata: Metadata = { title: "Un reto para ti · Kaizu" };

export default async function InvitacionRetoPage({
  params,
}: {
  params: Promise<{ codigo: string }>;
}) {
  const { codigo } = await params;

  let reto: PreviewReto;
  try {
    reto = await apiFetch<PreviewReto>(`${PREFIJO}/retos/invitacion/${codigo}`, {
      token: await getAccessToken(),
    });
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) {
      return (
        <EmptyState
          titulo="Este reto ya no vale"
          descripcion="O ha caducado, o alguien lo aceptó antes, o quien te retó lo canceló."
        />
      );
    }
    throw error;
  }

  const habitos = (await getHabitos()).filter((h) => h.activo);
  const nombre = reto.retador.display_name ?? reto.retador.username;

  return (
    <div className="flex flex-col gap-6">
      <header>
        <h1>{nombre} te reta</h1>
        <p className="text-texto-suave mt-1 max-w-prose text-sm">
          «{reto.titulo}» · {reto.dias} días
        </p>
      </header>

      <Card className="flex flex-col gap-4">
        <p className="text-sm">
          {nombre} competirá con «{reto.habito_del_retador}». Tú eliges el tuyo: gana quien más días
          cumpla. El plazo empieza mañana, para que los dos arranquéis el mismo día y desde cero.
        </p>
        <AceptarReto codigo={codigo} habitos={habitos} />
      </Card>
    </div>
  );
}
