import type { Metadata } from "next";

import { MarcarTodo } from "@/components/Notificaciones";
import { Card, EmptyState } from "@/components/ui";
import { getNotificaciones } from "@/lib/dal";
import type { NotificationType } from "@/lib/types";

export const metadata: Metadata = { title: "Avisos · Kaizu" };

/** Un icono por tipo. Sin librería: son trece casos y un emoji los distingue mejor que
    trece SVG que hay que mantener. */
const ICONOS: Record<NotificationType, string> = {
  habito_pendiente: "⏳",
  dia_cerrado: "📕",
  nivel_subido: "⬆️",
  hp_bajo: "🩹",
  cuenta_bloqueada: "🔒",
  cuenta_desbloqueada: "🔓",
  racha_rota: "💔",
  escudo_usado: "🛡️",
  evidencia_rechazada: "⚠️",
  buddy_invitacion: "✉️",
  buddy_aceptado: "🤝",
  buddy_dia_completo: "✅",
  buddy_reaccion: "👏",
};

export default async function NotificacionesPage() {
  const avisos = await getNotificaciones();

  return (
    <div className="flex flex-col gap-6">
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Avisos</h1>
          <p className="text-texto-suave mt-1 text-sm">
            {avisos.no_leidas > 0
              ? `${avisos.no_leidas} sin leer`
              : "Estás al día. Las notificaciones al móvil llegan más adelante."}
          </p>
        </div>
        {avisos.no_leidas > 0 ? <MarcarTodo /> : null}
      </header>

      {avisos.items.length === 0 ? (
        <EmptyState
          titulo="Nada todavía"
          descripcion="Aquí aparecerán los cierres de día, las subidas de nivel y lo que haga tu compañero."
        />
      ) : (
        <ul className="flex flex-col gap-3">
          {avisos.items.map((aviso) => (
            <li key={aviso.id}>
              <Card className={aviso.leida ? "opacity-60" : ""}>
                <div className="flex gap-3">
                  <span aria-hidden="true" className="text-xl">
                    {ICONOS[aviso.tipo]}
                  </span>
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
          ))}
        </ul>
      )}
    </div>
  );
}
