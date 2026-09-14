/**
 * La boleta imprimible, que es también el PDF.
 *
 * Se enlaza desde la boleta y desde la analítica, y saca las semanas del mes, que es la
 * única ventana que tiene la analítica.
 */

import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const dal = vi.hoisted(() => ({
  getUsuario: vi.fn(),
  getBoleta: vi.fn(async () => ({
    desde: "2026-08-12",
    hasta: "2026-09-10",
    dias_perfectos: 0,
    cumplimiento: 0,
    racha_maxima: 0,
    xp_ganado: 0,
    nivel: 1,
    liga: "Bronce",
    por_habito: [],
  })),
  getAnalitica: vi.fn(async () => ({ dias: 30, semanas: [] })),
}));

vi.mock("@/lib/dal", () => dal);

const { default: BoletaImprimiblePage } = await import("@/app/(app)/boleta/imprimir/page");

beforeEach(() => dal.getAnalitica.mockClear());

describe("la boleta imprimible", () => {
  it("saca las semanas del mes", async () => {
    dal.getUsuario.mockResolvedValue({ username: "ana", display_name: null });

    render(await BoletaImprimiblePage());

    expect(dal.getAnalitica).toHaveBeenCalledWith();
    expect(screen.getByText("Los últimos 30 días, semana a semana")).toBeInTheDocument();
  });
});
