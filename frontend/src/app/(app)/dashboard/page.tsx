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
 * Tres piezas, en el orden en que se miran (ADR-047): a la izquierda, el día elegido
 * —hoy, al entrar— con sus tareas, que es a lo que se viene; a la derecha el año entero,
 * como el resumen de GitHub, y debajo el mes, donde se elige otro día (ADR-045). En el
 * móvil van en ese mismo orden, una debajo de otra. El resumen y el calendario leen el mismo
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
  const historial = construirHistorial(boleta?.serie ?? [], hoy, agenda);
  const activas = habitos.filter((h) => h.activo && !h.archivado);
  const porEmpezar = activas.filter((h) => h.activo_desde !== null && h.activo_desde > hoy.fecha);
  const errorGoogle =
    typeof params.google_error === "string"
      ? (ERRORES_GOOGLE[params.google_error] ?? "No se ha podido confirmar con Google.")
      : null;

  return (
    <div className="flex flex-col gap-6 sm:gap-8">
      <header className="flex items-center justify-between gap-4">
        <div className="flex items-center gap-2.5">
          <Logo className="text-texto h-8 w-8" />
          <span aria-hidden="true" className="text-xl font-bold tracking-tight">
            kaizu
          </span>
        </div>
        <div className="flex items-center gap-3">
          <h1 className="text-texto-suave sr-only text-sm font-normal tracking-normal sm:not-sr-only">
            Hola, {usuario.display_name ?? usuario.username}
          </h1>
          <MenuCuenta usuario={usuario} />
        </div>
      </header>

      {errorGoogle ? <Alert tipo="error">{errorGoogle}</Alert> : null}

      <PanelDia
        resumen={<ResumenAnual historial={historial} hoy={hoy.fecha} />}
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
      />
    </div>
  );
}
