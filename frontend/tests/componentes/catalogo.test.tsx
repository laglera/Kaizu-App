/**
 * El catálogo de hábitos predefinidos.
 *
 * Ya no hay huecos que contar: los hábitos activos no tienen tope. Lo que sigue
 * teniendo estado local es qué se ha añadido en esta visita, y eso tiene que sobrevivir
 * al `refresh()` que dispara la acción — sin marcar dos veces lo mismo ni volver a
 * ofrecer el botón de algo que ya está dentro.
 */

import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { HabitTemplate } from "@/lib/types";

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

beforeEach(() => acciones.anadirDesdePlantilla.mockClear());

describe("el catálogo de hábitos", () => {
  it("lo añadido se marca y deja de ofrecerse, también tras el refresco", async () => {
    const { rerender } = render(<CatalogPicker plantillas={plantillas} yaElegidas={[]} />);
    expect(screen.getAllByRole("button", { name: "Añadir" })).toHaveLength(3);

    await userEvent.click(screen.getAllByRole("button", { name: "Añadir" })[0]);
    await waitFor(() => expect(screen.getByText("Añadido")).toBeVisible());

    // Lo que hace `refresh()`: la misma página, con lo elegido ya al día en el servidor.
    rerender(<CatalogPicker plantillas={plantillas} yaElegidas={[1]} />);

    expect(screen.getAllByText("Añadido")).toHaveLength(1);
    expect(screen.getAllByRole("button", { name: "Añadir" })).toHaveLength(2);
  });

  it("se pueden añadir tantos como se quiera: ya no hay tope", async () => {
    render(<CatalogPicker plantillas={plantillas} yaElegidas={[]} />);

    for (const boton of screen.getAllByRole("button", { name: "Añadir" })) {
      expect(boton).toBeEnabled();
    }
  });
});
