import type { Metadata } from "next";

import { EntrarEnClan } from "@/components/Invitacion";
import { Card, EmptyState } from "@/components/ui";
import { ApiError, PREFIJO, apiFetch } from "@/lib/api";
import { getAccessToken } from "@/lib/session";
import type { PreviewClan } from "@/lib/types";

export const metadata: Metadata = { title: "Invitación a un clan · Kaizu" };

/**
 * La pantalla que abre el enlace de un clan.
 *
 * Pide sesión —el proxy ya redirige a /entrar si no la hay— por lo mismo que la del
 * compañero: responder a una petición anónima convertiría cualquier enlace filtrado en
 * una ficha pública del grupo.
 */
export default async function InvitacionClanPage({
  params,
}: {
  params: Promise<{ codigo: string }>;
}) {
  const { codigo } = await params;

  let clan: PreviewClan;
  try {
    clan = await apiFetch<PreviewClan>(`${PREFIJO}/clanes/invitacion/${codigo}`, {
      token: await getAccessToken(),
    });
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) {
      return (
        <EmptyState
          titulo="Este enlace ya no vale"
          descripcion="O el clan se disolvió, o quien lo lidera generó un enlace nuevo. Pídele el actual."
        />
      );
    }
    throw error;
  }

  return (
    <div className="flex flex-col gap-6">
      <header>
        <h1>Te invitan a {clan.nombre}</h1>
        <p className="text-texto-suave mt-1 max-w-prose text-sm">
          {clan.num_miembros} de {clan.max_miembros} miembros
          {clan.descripcion ? ` · ${clan.descripcion}` : ""}
        </p>
      </header>

      <Card className="flex flex-col gap-4">
        <p className="text-sm">
          Dentro veréis los hábitos de cada día de los demás y su evidencia, y podréis aplaudiros.
          Ellos verán la tuya. Puedes salir cuando quieras, sin pedir permiso a nadie.
        </p>
        {clan.lleno ? (
          <p className="text-peligro text-sm">
            Ahora mismo está lleno. Si alguien sale, el mismo enlace volverá a funcionar.
          </p>
        ) : (
          <EntrarEnClan codigo={codigo} nombre={clan.nombre} />
        )}
      </Card>
    </div>
  );
}
