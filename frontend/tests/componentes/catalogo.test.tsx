/**
 * El catálogo de hábitos predefinidos.
 *
 * Lo que se prueba es la cuenta de huecos: la acción de añadir refresca la página, así
 * que el componente recibe el resumen nuevo mientras conserva su estado local, y esa
 * mezcla es donde un hábito acababa contando dos veces.
 */

import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { ActiveHabitsSummary, HabitTemplate } from "@/lib/types";

const acciones = vi.hoisted(() => ({
  anadirDesdePlantilla: vi.fn(async () => ({ exito: "Hábito añadido" })),
}));

vi.mock("@/lib/actions/habits", () => acciones);

const { CatalogPicker } = await import("@/components/CatalogPicker");

function plantilla(id: number, nombre: string): HabitTemplate {
  return {
    id,
    slug: `p-${id}`,
    nombre,
    descripcion: "",
    categoria: "salud",
    criterio_exito: "Hecho",
    tipo_evidencia: "texto",
    dificultad: "facil",
    metrica_nombre: null,
    metrica_unidad: null,
    meta_metrica: null,
  };
}

const plantillas = [plantilla(1, "Uno"), plantilla(2, "Dos"), plantilla(3, "Tres")];

function resumen(activos: number): ActiveHabitsSummary {
  return {
    activos,
    minimo: 3,
    maximo: 5,
    puede_activar_mas: activos < 5,
    cumple_minimo: activos >= 3,
    sin_evidencia: 0,
    max_sin_evidencia: 1,
  };
}

beforeEach(() => acciones.anadirDesdePlantilla.mockClear());

describe("el catálogo de hábitos", () => {
  it("no cuenta dos veces lo añadido cuando la página vuelve refrescada", async () => {
    const { rerender } = render(
      <CatalogPicker plantillas={plantillas} yaElegidas={[]} resumen={resumen(0)} />,
    );
    expect(screen.getByText("Puedes añadir 5 hábitos más.")).toBeInTheDocument();

    await userEvent.click(screen.getAllByRole("button", { name: "Añadir" })[0]);
    await waitFor(() => expect(screen.getByText("Puedes añadir 4 hábitos más.")).toBeVisible());

    // Lo que hace `refresh()`: la misma página, con el resumen del servidor ya al día.
    rerender(<CatalogPicker plantillas={plantillas} yaElegidas={[1]} resumen={resumen(1)} />);

    expect(screen.getByText("Puedes añadir 4 hábitos más.")).toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: "Añadir" })[0]).toBeEnabled();
  });

  it("cierra el catálogo solo cuando de verdad no queda hueco", () => {
    render(<CatalogPicker plantillas={plantillas} yaElegidas={[]} resumen={resumen(5)} />);

    expect(screen.getByText("Has llegado al máximo de hábitos activos.")).toBeInTheDocument();
    for (const boton of screen.getAllByRole("button", { name: "Añadir" })) {
      expect(boton).toBeDisabled();
    }
  });
});
