import type { Metadata } from "next";

import { AceptarInvitacion } from "@/components/Invitacion";
import { Card, EmptyState } from "@/components/ui";
import { ApiError, PREFIJO, apiFetch } from "@/lib/api";
import { getAccessToken } from "@/lib/session";
import type { InvitacionPreview } from "@/lib/types";

export const metadata: Metadata = { title: "Invitación · Kaizu" };

/**
 * La pantalla que abre el enlace compartido.
 *
 * Pide sesión —el proxy ya redirige a /entrar si no la hay— porque para emparejarse hay
 * que tener cuenta, y porque devolver el nombre de una persona a una petición anónima
 * convertiría cualquier enlace filtrado en una consulta de perfiles.
 */
export default async function InvitacionPage({ params }: { params: Promise<{ codigo: string }> }) {
  const { codigo } = await params;

  let invitacion: InvitacionPreview;
  try {
    invitacion = await apiFetch<InvitacionPreview>(`${PREFIJO}/buddy/invitacion/${codigo}`, {
      token: await getAccessToken(),
    });
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) {
      return (
        <EmptyState
          titulo="Esta invitación ya no vale"
          descripcion="O ha caducado, o la persona que te invitó generó otra. Pídele un enlace nuevo."
        />
      );
    }
    throw error;
  }

  const nombre = invitacion.solicitante.display_name ?? invitacion.solicitante.username;

  return (
    <div className="flex flex-col gap-6">
      <header>
        <h1 className="text-2xl font-semibold tracking-tight">{nombre} te invita</h1>
        <p className="text-texto-suave mt-1 text-sm">
          @{invitacion.solicitante.username} · nivel {invitacion.solicitante.nivel}
        </p>
      </header>

      <Card className="flex flex-col gap-4">
        <p className="text-sm">
          Si aceptáis, cada uno verá los hábitos del otro, si los ha cumplido y la evidencia que ha
          subido. Podréis aplaudiros, y cualquiera de los dos puede deshacer la pareja cuando
          quiera.
        </p>
        <p className="text-texto-suave text-sm">
          Lo que <strong>no</strong> se comparte: tu correo, tu fecha de nacimiento ni tu histórico.
          Solo el día en curso.
        </p>
        <AceptarInvitacion codigo={codigo} nombre={nombre} />
      </Card>
    </div>
  );
}
