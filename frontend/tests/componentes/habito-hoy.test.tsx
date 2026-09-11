/**
 * Un hábito ya registrado en «Hoy».
 *
 * La API manda las cifras como decimales en texto («35.00»), y lo que se lee en la
 * pantalla tiene que ser lo que la persona escribió, con la coma de aquí.
 */

import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import type { HabitoDelDia } from "@/lib/types";

vi.mock("@/lib/actions/logs", () => ({
  completarHabito: vi.fn(),
  deshacerRegistro: vi.fn(),
}));

const { HabitoHoy } = await import("@/components/HabitoHoy");

function registrado(valor: string): HabitoDelDia {
  return {
    habit_id: 1,
    nombre: "Beber agua",
    criterio_exito: "2 litros",
    tipo_evidencia: "texto",
    dificultad: "facil",
    metrica_nombre: "Agua",
    metrica_unidad: "litros",
    log: {
      id: 9,
      habit_id: 1,
      fecha_local: "2026-09-11",
      registrado_en: "2026-09-11T18:00:00Z",
      tipo_evidencia: "texto",
      estado: "aprobado",
      motivo_revision: "ninguna",
      evidencia_texto: "Dos botellas grandes a lo largo del día",
      evidencia_url: null,
      evidencia_purgada: false,
      valor_metrica: valor,
      nota: null,
      xp_otorgado: 10,
      aplausos: 0,
      he_aplaudido: false,
    },
  };
}

describe("la métrica de un hábito registrado", () => {
  it("se lee sin los ceros que añade la API", () => {
    render(<HabitoHoy habito={registrado("35.00")} puedeSubirEvidencia />);

    expect(screen.getByText("Agua: 35 litros")).toBeInTheDocument();
  });

  it("lleva la coma decimal de aquí", () => {
    render(<HabitoHoy habito={registrado("2.50")} puedeSubirEvidencia />);

    expect(screen.getByText("Agua: 2,5 litros")).toBeInTheDocument();
  });
});
