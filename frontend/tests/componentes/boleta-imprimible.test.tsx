/**
 * La boleta imprimible, que es también el PDF.
 *
 * Se enlaza desde la boleta y desde la analítica para cualquiera, así que tiene que
 * abrirse para cualquiera: sin premium, con las semanas de los 30 días libres.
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
  getAnalitica: vi.fn(async (dias: number) => ({ dias, semanas: [] })),
}));

vi.mock("@/lib/dal", () => dal);

const { default: BoletaImprimiblePage } = await import("@/app/(app)/boleta/imprimir/page");

beforeEach(() => dal.getAnalitica.mockClear());

describe("la boleta imprimible", () => {
  it("sin premium pide los 30 días libres, no los 90 que el backend le negaría", async () => {
    dal.getUsuario.mockResolvedValue({ username: "ana", display_name: null, premium: false });

    render(await BoletaImprimiblePage());

    expect(dal.getAnalitica).toHaveBeenCalledWith(30);
    expect(screen.getByText("Los últimos 30 días, semana a semana")).toBeInTheDocument();
  });

  it("con premium sigue sacando 90 días", async () => {
    dal.getUsuario.mockResolvedValue({ username: "ana", display_name: null, premium: true });

    render(await BoletaImprimiblePage());

    expect(dal.getAnalitica).toHaveBeenCalledWith(90);
    expect(screen.getByText("Los últimos 90 días, semana a semana")).toBeInTheDocument();
  });
});
