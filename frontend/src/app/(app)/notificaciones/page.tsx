import type { Metadata } from "next";
import {
  ArrowFatUpIcon,
  CheckCircleIcon,
  EnvelopeIcon,
  HandsClappingIcon,
  CrownSimpleIcon,
  GavelIcon,
  HandshakeIcon,
  HeartBreakIcon,
  HeartbeatIcon,
  HourglassIcon,
  LockIcon,
  LockOpenIcon,
  MoonStarsIcon,
  SignOutIcon,
  ShieldCheckIcon,
  MedalIcon,
  SwordIcon,
  TrophyIcon,
  UsersThreeIcon,
  WarningIcon,
} from "@phosphor-icons/react/dist/ssr";
import type { Icon } from "@phosphor-icons/react/dist/lib/types";

import { ActivarAvisos } from "@/components/Avisos";
import { InstalarApp } from "@/components/Instalar";
import { MarcarTodo } from "@/components/Notificaciones";
import { Card, EmptyState } from "@/components/ui";
import { getClavePush, getNotificaciones } from "@/lib/dal";
import type { NotificationType } from "@/lib/types";

export const metadata: Metadata = { title: "Avisos · Kaizu" };

/**
 * Un icono por tipo de aviso.
 *
 * De una familia sola (Phosphor) y con un peso único: una docena larga de glifos
 * dibujados a mano o de emojis sueltos dan una docena de estilos, que es lo que hace que
 * una lista parezca montada a trozos. El color sale de los mismos tokens semánticos que
 * usa el HUD, así que un aviso de vida baja es del color de la barra de vida sin que
 * haya que aprenderse nada nuevo.
 */
const ICONOS: Record<NotificationType, { glifo: Icon; color: string }> = {
  habito_pendiente: { glifo: HourglassIcon, color: "text-texto-suave" },
  dia_cerrado: { glifo: MoonStarsIcon, color: "text-texto-suave" },
  nivel_subido: { glifo: ArrowFatUpIcon, color: "text-marca" },
  hp_bajo: { glifo: HeartbeatIcon, color: "text-hp" },
  cuenta_bloqueada: { glifo: LockIcon, color: "text-peligro" },
  cuenta_desbloqueada: { glifo: LockOpenIcon, color: "text-marca" },
  racha_rota: { glifo: HeartBreakIcon, color: "text-racha" },
  escudo_usado: { glifo: ShieldCheckIcon, color: "text-marca" },
  evidencia_rechazada: { glifo: WarningIcon, color: "text-peligro" },
  buddy_invitacion: { glifo: EnvelopeIcon, color: "text-texto-suave" },
  buddy_aceptado: { glifo: HandshakeIcon, color: "text-marca" },
  buddy_dia_completo: { glifo: CheckCircleIcon, color: "text-marca" },
  buddy_reaccion: { glifo: HandsClappingIcon, color: "text-texto-suave" },
  clan_miembro_nuevo: { glifo: UsersThreeIcon, color: "text-marca" },
  clan_miembro_salio: { glifo: SignOutIcon, color: "text-texto-suave" },
  clan_expulsado: { glifo: SignOutIcon, color: "text-peligro" },
  clan_disuelto: { glifo: UsersThreeIcon, color: "text-texto-suave" },
  clan_liderazgo: { glifo: CrownSimpleIcon, color: "text-marca" },
  jurado_pendiente: { glifo: GavelIcon, color: "text-texto-suave" },
  jurado_validada: { glifo: CheckCircleIcon, color: "text-marca" },
  temporada_cerrada: { glifo: TrophyIcon, color: "text-marca" },
  reto_aceptado: { glifo: SwordIcon, color: "text-marca" },
  reto_terminado: { glifo: SwordIcon, color: "text-texto-suave" },
  logro_desbloqueado: { glifo: MedalIcon, color: "text-marca" },
};

export default async function NotificacionesPage() {
  const [avisos, push] = await Promise.all([getNotificaciones(), getClavePush()]);

  return (
    <div className="flex flex-col gap-6">
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1>Avisos</h1>
          <p className="text-texto-suave mt-1 max-w-prose text-sm">
            {avisos.no_leidas > 0 ? `${avisos.no_leidas} sin leer` : "Estás al día."}
          </p>
        </div>
        {avisos.no_leidas > 0 ? <MarcarTodo /> : null}
      </header>

      {/* La instalación va antes que el botón de avisos y no en el perfil: en iPhone es
          el requisito para que ese botón exista, y quien llega aquí buscando avisos es
          exactamente quien necesita leerlo. Se esconde solo si ya está instalada. */}
      <InstalarApp />

      {push.activo ? <ActivarAvisos clavePublica={push.clave_publica} /> : null}

      {avisos.items.length === 0 ? (
        <EmptyState
          titulo="Nada todavía"
          descripcion="Aquí aparecerán los cierres de día, las subidas de nivel y lo que haga tu compañero."
        />
      ) : (
        <ul className="flex flex-col gap-3">
          {avisos.items.map((aviso) => {
            const { glifo: Glifo, color } = ICONOS[aviso.tipo];
            return (
              <li key={aviso.id}>
                <Card className={aviso.leida ? "opacity-60" : ""}>
                  <div className="flex gap-3">
                    <Glifo aria-hidden="true" size={20} className={`mt-0.5 shrink-0 ${color}`} />
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-baseline justify-between gap-2">
                        <p className="font-medium">{aviso.titulo}</p>
                        <time dateTime={aviso.creada_en} className="text-texto-suave text-xs">
                          {new Date(aviso.creada_en).toLocaleString("es-ES", {
                            day: "numeric",
                            month: "short",
                            hour: "2-digit",
                            minute: "2-digit",
                          })}
                        </time>
                      </div>
                      <p className="text-texto-suave mt-1 text-sm">{aviso.cuerpo}</p>
                    </div>
                  </div>
                </Card>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
