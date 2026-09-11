/**
 * Lo que dice «Hoy» cuando no hay nada que registrar.
 *
 * El caso que importa es el primer día: los hábitos recién elegidos cuentan desde
 * mañana, y la pantalla no puede despachar eso con un «hoy no toca, descansa».
 */

import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { HoySinHabitos } from "@/components/HoySinHabitos";
import { cuandoEmpieza } from "@/lib/fechas";
import type { Habit } from "@/lib/types";

function habito(parcial: Partial<Habit>): Habit {
  return {
    id: 1,
    template_id: null,
    nombre: "Leer",
    descripcion: null,
    criterio_exito: "20 páginas",
    tipo_evidencia: "texto",
    dificultad: "facil",
    frecuencia: "diario",
    dias_programados: [0, 1, 2, 3, 4, 5, 6],
    metrica_nombre: null,
    metrica_unidad: null,
    meta_metrica: null,
    verificacion_fuente: null,
    verificacion_deporte: null,
    verificacion_metrica: null,
    verificacion_minimo: null,
    activo: true,
    activo_desde: "2026-09-01",
    inactivo_desde: null,
    archivado: false,
    cooldown_hasta: null,
    creado_en: "2026-09-01T10:00:00Z",
    ...parcial,
  };
}

describe("«Hoy» sin hábitos que registrar", () => {
  it("a quien no ha elegido nada le lleva a elegir", () => {
    render(<HoySinHabitos hoy="2026-09-11" habitos={[]} />);

    expect(screen.getByRole("link", { name: "Elegir hábitos" })).toHaveAttribute(
      "href",
      "/habitos/elegir",
    );
  });

  it("a quien acaba de elegirlos le dice que empiezan mañana, no que descanse", () => {
    render(<HoySinHabitos hoy="2026-09-11" habitos={[habito({ activo_desde: "2026-09-12" })]} />);

    expect(screen.getByText("Tus hábitos empiezan mañana")).toBeInTheDocument();
    expect(screen.queryByText(/Descansa/)).not.toBeInTheDocument();
  });

  it("a quien tiene el día libre le dice que descanse", () => {
    render(<HoySinHabitos hoy="2026-09-11" habitos={[habito({ dias_programados: [0] })]} />);

    expect(screen.getByText(/Descansa/)).toBeInTheDocument();
  });

  it("no cuenta como por empezar un hábito archivado", () => {
    render(
      <HoySinHabitos
        hoy="2026-09-11"
        habitos={[habito({ activo: false, archivado: true, activo_desde: "2026-09-12" })]}
      />,
    );

    expect(screen.getByRole("link", { name: "Elegir hábitos" })).toBeInTheDocument();
  });
});

describe("cuándo empieza a contar", () => {
  it("dice «mañana» al día siguiente, también a fin de mes", () => {
    expect(cuandoEmpieza("2026-09-30", "2026-10-01")).toBe("mañana");
  });

  it("pone la fecha si es más adelante", () => {
    expect(cuandoEmpieza("2026-09-11", "2026-09-14")).toBe("el 14 de septiembre");
  });
});
