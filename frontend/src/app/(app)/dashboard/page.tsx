import type { Metadata } from "next";

import { Calendario } from "@/components/Calendario";
import { Logo } from "@/components/Logo";
import { MenuCuenta } from "@/components/MenuCuenta";
import { NuevaTarea } from "@/components/NuevaTarea";
import { ResumenAnual } from "@/components/ResumenAnual";
import { Tarea } from "@/components/Tarea";
import { Alert } from "@/components/ui";
import { getBoleta, getDia, getHabitos, getUsuario } from "@/lib/dal";
import { cuandoEmpieza, fechaDia } from "@/lib/fechas";
import { construirHistorial } from "@/lib/historial";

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
 * GitHub; debajo, a la izquierda, la fecha y lo que toca hoy, y a la derecha el mes.
 * El resumen y el calendario leen el mismo historial, que sale de la boleta de 365 días
 * más el día de hoy en vivo.
 */
export default async function PanelPage({ searchParams }: PageProps<"/dashboard">) {
  const [usuario, dia, boleta, habitos, params] = await Promise.all([
    getUsuario(),
    getDia(),
    // El historial es lo único prescindible: si falla, el panel se pinta con hoy solo y
    // se pueden seguir marcando tareas, que es para lo que se abre.
    getBoleta(365).catch(() => null),
    getHabitos(),
    searchParams,
  ]);

  const { resumen: hoy, habitos: deHoy } = dia;
  const historial = construirHistorial(boleta?.serie ?? [], hoy);
  const pendientes = deHoy.filter((h) => h.log === null);
  const hechas = deHoy.filter((h) => h.log !== null);
  const activas = habitos.filter((h) => h.activo && !h.archivado);
  const porEmpezar = activas.filter((h) => h.activo_desde !== null && h.activo_desde > hoy.fecha);
  const sinEvidenciaLibre = !activas.some((h) => h.tipo_evidencia === "checkbox");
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

      <div className="grid items-start gap-5 lg:grid-cols-[minmax(16rem,20rem)_1fr]">
        <section aria-labelledby="titulo-hoy" className="cristal flex flex-col p-5 sm:p-6">
          <p className="text-texto-tenue text-xs font-semibold tracking-[0.14em] uppercase">
            {fechaDia(hoy.fecha, { weekday: "long" })}
          </p>
          <p className="mt-1 text-7xl leading-none font-bold tracking-tight">
            {Number(hoy.fecha.slice(8, 10))}
          </p>
          <p className="text-texto-suave mt-1 font-medium first-letter:uppercase">
            {fechaDia(hoy.fecha, { month: "long", year: "numeric" })}
          </p>

          <div className="border-borde mt-5 flex flex-col gap-4 border-t pt-5">
            <div className="flex items-baseline justify-between gap-3">
              <h2 id="titulo-hoy">Tareas de hoy</h2>
              {hoy.programados > 0 ? (
                <span className="text-texto-suave font-mono text-sm">
                  {hoy.cumplidos}/{hoy.programados}
                </span>
              ) : null}
            </div>

            {usuario.estado_cuenta === "bloqueada" ? (
              <Alert tipo="aviso">
                Te has quedado sin vida. Completa todas las tareas de hoy y al cerrarse el día la
                recuperas.
              </Alert>
            ) : null}

            {deHoy.length > 0 ? (
              <ul className="flex flex-col gap-3.5">
                {[...pendientes, ...hechas].map((habito) => (
                  <Tarea
                    key={habito.habit_id}
                    habito={habito}
                    puedeSubirEvidencia={usuario.consent_evidencia}
                  />
                ))}
              </ul>
            ) : (
              <p className="text-texto-suave text-sm">
                {activas.length === 0
                  ? "Aún no tienes tareas. Añade la primera: cuenta desde mañana, así nadie se apunta lo que ya ha hecho."
                  : porEmpezar.length > 0
                    ? "Hoy no toca nada todavía."
                    : "Hoy no toca ninguna tarea. Descansa."}
              </p>
            )}

            {porEmpezar.length > 0 ? (
              <p className="text-texto-tenue text-sm">
                {porEmpezar.map((h) => h.nombre).join(", ")}{" "}
                {porEmpezar.length === 1 ? "empieza" : "empiezan"} a contar{" "}
                {cuandoEmpieza(hoy.fecha, porEmpezar.map((h) => h.activo_desde!).sort()[0])}.
              </p>
            ) : null}

            <NuevaTarea
              abiertaDeInicio={activas.length === 0}
              sinEvidenciaLibre={sinEvidenciaLibre}
              puedeSubirEvidencia={usuario.consent_evidencia}
            />
          </div>
        </section>

        <Calendario historial={historial} hoy={hoy.fecha} />
      </div>
    </div>
  );
}
