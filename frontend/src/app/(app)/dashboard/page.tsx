import type { Metadata } from "next";

import { Logo } from "@/components/Logo";
import { MenuCuenta } from "@/components/MenuCuenta";
import { PanelDia } from "@/components/PanelDia";
import { ResumenAnual } from "@/components/ResumenAnual";
import { Alert } from "@/components/ui";
import { getAgenda, getBoleta, getDia, getHabitos, getUsuario } from "@/lib/dal";
import { MESES_ADELANTE, MESES_ATRAS, construirHistorial, sumarDias } from "@/lib/historial";

export const metadata: Metadata = { title: "Hoy · Kaizu" };

/** Lo que puede salir mal al volver de Google desde el menú de la cuenta. */
const ERRORES_GOOGLE: Record<string, string> = {
  cancelado: "No has terminado de confirmar con Google, así que la cuenta sigue intacta.",
  sesion_caducada: "La sesión caducó mientras estabas en Google. Vuelve a intentarlo.",
};

/**
 * El panel: la única pantalla con sesión (ADR-044).
 *
 * Tres piezas, en el orden en que se miran: arriba el año entero, como el resumen de
 * GitHub; debajo, a la izquierda, el día elegido —hoy, al entrar— con sus tareas, y a la
 * derecha el mes, donde se elige (ADR-045). El resumen y el calendario leen el mismo
 * historial, que sale de la boleta de 365 días más el día de hoy en vivo.
 */
export default async function PanelPage({ searchParams }: PageProps<"/dashboard">) {
  // El tramo de agenda es el que el calendario deja recorrer, con margen por los meses
  // largos. Se pide desde el día de hoy del servidor y no del backend porque se necesita
  // antes de tener `/dia`; un día de diferencia en los bordes no cambia nada que se vea.
  const hoyAprox = new Date().toISOString().slice(0, 10);
  const [usuario, dia, boleta, habitos, agenda, params] = await Promise.all([
    getUsuario(),
    getDia(),
    // El historial es lo único prescindible: si falla, el panel se pinta con hoy solo y
    // se pueden seguir marcando tareas, que es para lo que se abre.
    getBoleta(365).catch(() => null),
    getHabitos(),
    // Como el historial, prescindible: sin ella el panel sigue sirviendo para hoy.
    getAgenda(
      sumarDias(hoyAprox, -31 * (MESES_ATRAS + 1)),
      sumarDias(hoyAprox, 31 * (MESES_ADELANTE + 1)),
    ).catch(() => []),
    searchParams,
  ]);

  const { resumen: hoy, habitos: deHoy } = dia;
  const historial = construirHistorial(boleta?.serie ?? [], hoy);
  const activas = habitos.filter((h) => h.activo && !h.archivado);
  const porEmpezar = activas.filter((h) => h.activo_desde !== null && h.activo_desde > hoy.fecha);
  const errorGoogle =
    typeof params.google_error === "string"
      ? (ERRORES_GOOGLE[params.google_error] ?? "No se ha podido confirmar con Google.")
      : null;

  return (
    <div className="flex flex-col gap-5">
      <header className="flex items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <Logo className="h-9 w-9 drop-shadow-[0_2px_6px_rgb(0_0_0/0.25)]" />
          <h1 className="text-xl">Hola, {usuario.display_name ?? usuario.username}</h1>
        </div>
        <MenuCuenta usuario={usuario} />
      </header>

      {errorGoogle ? <Alert tipo="error">{errorGoogle}</Alert> : null}

      <ResumenAnual historial={historial} hoy={hoy.fecha} usuario={usuario} />

      <PanelDia
        hoy={hoy}
        historial={historial}
        deHoy={deHoy}
        agenda={agenda}
        porEmpezar={
          porEmpezar.length > 0
            ? {
                nombres: porEmpezar.map((h) => h.nombre),
                desde: porEmpezar.map((h) => h.activo_desde!).sort()[0],
              }
            : null
        }
        sinTareas={activas.length === 0}
        puedeSubirEvidencia={usuario.consent_evidencia}
        bloqueada={usuario.estado_cuenta === "bloqueada"}
      />
    </div>
  );
}
