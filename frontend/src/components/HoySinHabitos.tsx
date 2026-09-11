import { ButtonLink, EmptyState } from "@/components/ui";
import { cuandoEmpieza } from "@/lib/fechas";
import type { Habit } from "@/lib/types";

/**
 * Lo que enseña «Hoy» cuando no hay ningún hábito que cuente hoy.
 *
 * Hay tres motivos y cada uno pide un mensaje distinto: no haber elegido nada, haber
 * elegido hoy —un hábito recién activado cuenta desde el día siguiente— y tener días
 * libres configurados. Decirle «hoy no toca, descansa» a quien acaba de elegir sus
 * hábitos convierte la primera visita en una pantalla que parece rota.
 */
export function HoySinHabitos({
  hoy,
  habitos,
}: {
  /** El día local del usuario, en ISO: `2026-09-11`. */
  hoy: string;
  habitos: Habit[];
}) {
  const activos = habitos.filter((h) => h.activo && !h.archivado);

  if (activos.length === 0) {
    return (
      <EmptyState
        titulo="Hoy no toca ningún hábito"
        descripcion="Elige entre 3 y 5 hábitos para empezar. Pueden ser del catálogo o tuyos."
      >
        <ButtonLink href="/habitos/elegir">Elegir hábitos</ButtonLink>
      </EmptyState>
    );
  }

  const primero = primeroPorEmpezar(hoy, activos);
  if (primero !== null) {
    return (
      <EmptyState
        titulo={`Tus hábitos empiezan ${cuandoEmpieza(hoy, primero)}`}
        descripcion="Un hábito cuenta desde el día siguiente a elegirlo: así nadie se apunta a lo que ya ha hecho. Hoy no te juegas nada."
      >
        <ButtonLink href="/habitos" variante="secundario">
          Ver mis hábitos
        </ButtonLink>
      </EmptyState>
    );
  }

  return (
    <EmptyState
      titulo="Hoy no toca ningún hábito"
      descripcion="Ninguno de tus hábitos activos está programado para hoy. Descansa."
    />
  );
}

/** La fecha más cercana en la que empieza a contar un hábito activo que aún no cuenta. */
export function primeroPorEmpezar(hoy: string, habitos: Habit[]): string | null {
  const fechas = habitos
    .filter((h) => h.activo && !h.archivado && h.activo_desde !== null && h.activo_desde > hoy)
    .map((h) => h.activo_desde as string)
    .sort();
  return fechas[0] ?? null;
}
