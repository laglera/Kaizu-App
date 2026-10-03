/**
 * Las piezas del panel con estado propio: las tareas de hoy, añadir una y el calendario
 * (ADR-044).
 *
 * Las Server Actions se sustituyen por dobles. Lo que se prueba es la mitad de cliente:
 * qué se manda, qué se abre y qué se lee en pantalla.
 */

import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { HabitoDelDia } from "@/lib/types";

const acciones = vi.hoisted(() => ({
  completarHabito: vi.fn(async (..._args: unknown[]) => ({})),
  deshacerRegistro: vi.fn(async (..._args: unknown[]) => ({})),
  crearTarea: vi.fn(async (..._args: unknown[]) => ({ exito: "«Leer» empieza a contar mañana" })),
}));

vi.mock("@/lib/actions/logs", () => acciones);
vi.mock("@/lib/actions/habits", () => acciones);

const { Tarea } = await import("@/components/Tarea");
const { NuevaTarea } = await import("@/components/NuevaTarea");
const { Calendario } = await import("@/components/Calendario");

function tarea(cambios: Partial<HabitoDelDia> = {}): HabitoDelDia {
  return {
    habit_id: 7,
    nombre: "Leer 10 páginas",
    criterio_exito: "Contar en una nota qué has hecho",
    tipo_evidencia: "texto",
    dificultad: "medio",
    metrica_nombre: null,
    metrica_unidad: null,
    log: null,
    ...cambios,
  };
}

beforeEach(() => {
  for (const doble of Object.values(acciones)) doble.mockClear();
});

describe("una tarea de hoy", () => {
  it("se marca con un toque si no pide evidencia", async () => {
    render(<Tarea habito={tarea({ tipo_evidencia: "checkbox" })} puedeSubirEvidencia />);

    await userEvent.click(
      screen.getByRole("button", { name: "Marcar «Leer 10 páginas» como hecha" }),
    );

    await waitFor(() => expect(acciones.completarHabito).toHaveBeenCalled());
    expect(acciones.completarHabito.mock.calls[0][0]).toBe(7);
  });

  it("pide la nota antes de darse por hecha, y no manda nada hasta entonces", async () => {
    render(<Tarea habito={tarea()} puedeSubirEvidencia />);

    await userEvent.click(screen.getByRole("button", { name: "Completar «Leer 10 páginas»" }));
    expect(acciones.completarHabito).not.toHaveBeenCalled();

    await userEvent.type(screen.getByLabelText("¿Qué has hecho?"), "Dos capítulos de Dune");
    await userEvent.click(screen.getByRole("button", { name: "Hecha" }));

    await waitFor(() => expect(acciones.completarHabito).toHaveBeenCalled());
    const datos = acciones.completarHabito.mock.calls[0][2] as unknown as FormData;
    expect(datos.get("texto")).toBe("Dos capítulos de Dune");
  });

  it("sin consentimiento no ofrece subir una foto y dice dónde darlo", async () => {
    render(<Tarea habito={tarea({ tipo_evidencia: "foto" })} puedeSubirEvidencia={false} />);

    await userEvent.click(screen.getByRole("button", { name: "Completar «Leer 10 páginas»" }));

    expect(screen.queryByLabelText("Tu foto")).not.toBeInTheDocument();
    expect(screen.getByText(/desde el menú de tu cuenta/)).toBeInTheDocument();
  });

  it("hecha, se lee tachada y se puede deshacer", async () => {
    const hecha = tarea({
      log: {
        id: 31,
        habit_id: 7,
        fecha_local: "2026-10-03",
        registrado_en: "2026-10-03T08:00:00Z",
        tipo_evidencia: "texto",
        estado: "aprobado",
        motivo_revision: "ninguna",
        evidencia_texto: "Dos capítulos",
        evidencia_url: null,
        evidencia_purgada: false,
        valor_metrica: null,
        nota: null,
        xp_otorgado: 10,
      },
    });
    render(<Tarea habito={hecha} puedeSubirEvidencia />);

    expect(screen.getByText("(hecha)")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Deshacer" }));

    await waitFor(() => expect(acciones.deshacerRegistro).toHaveBeenCalledWith(31));
  });
});

describe("añadir una tarea", () => {
  it("está abierta de entrada cuando no hay ninguna", () => {
    render(<NuevaTarea abiertaDeInicio sinEvidenciaLibre puedeSubirEvidencia />);

    expect(screen.getByLabelText("Nueva tarea")).toBeVisible();
  });

  it("propone «Solo marcarla» si queda hueco, y una nota si no", () => {
    const { rerender } = render(
      <NuevaTarea abiertaDeInicio sinEvidenciaLibre puedeSubirEvidencia />,
    );
    expect(screen.getByLabelText("Cómo se demuestra")).toHaveValue("checkbox");

    rerender(
      <NuevaTarea key="otra" abiertaDeInicio sinEvidenciaLibre={false} puedeSubirEvidencia />,
    );
    expect(screen.getByLabelText("Cómo se demuestra")).toHaveValue("texto");
  });

  it("no deja elegir foto ni vídeo sin consentimiento", () => {
    render(<NuevaTarea abiertaDeInicio sinEvidenciaLibre puedeSubirEvidencia={false} />);

    expect(screen.getByRole("option", { name: "Con una foto" })).toBeDisabled();
    expect(screen.getByRole("option", { name: "Con un vídeo" })).toBeDisabled();
  });

  it("manda el nombre y el tipo, y dice cuándo empieza", async () => {
    render(<NuevaTarea abiertaDeInicio={false} sinEvidenciaLibre puedeSubirEvidencia />);

    await userEvent.click(screen.getByRole("button", { name: "Añadir tarea" }));
    await userEvent.type(screen.getByLabelText("Nueva tarea"), "Leer");
    await userEvent.click(screen.getByRole("button", { name: "Añadir" }));

    await waitFor(() => expect(acciones.crearTarea).toHaveBeenCalled());
    const datos = acciones.crearTarea.mock.calls[0][1] as unknown as FormData;
    expect(datos.get("nombre")).toBe("Leer");
    expect(datos.get("tipo_evidencia")).toBe("checkbox");
    expect(await screen.findByText("«Leer» empieza a contar mañana")).toBeInTheDocument();
  });
});

describe("el calendario", () => {
  const HISTORIAL = {
    "2026-10-01": { programados: 3, cumplidos: 3 },
    "2026-10-02": { programados: 3, cumplidos: 1 },
    "2026-10-03": { programados: 3, cumplidos: 0 },
  };

  it("abre en el mes de hoy y lo describe debajo", () => {
    render(<Calendario historial={HISTORIAL} hoy="2026-10-03" />);

    expect(screen.getByRole("heading", { name: "octubre de 2026" })).toBeInTheDocument();
    expect(screen.getByText(/0 de 3 tareas, de momento/)).toBeInTheDocument();
  });

  it("dice cómo fue un día al tocarlo", async () => {
    render(<Calendario historial={HISTORIAL} hoy="2026-10-03" />);

    await userEvent.click(screen.getByRole("button", { name: "1 de octubre: día completo" }));
    expect(screen.getByRole("button", { name: "1 de octubre: día completo" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );

    await userEvent.click(screen.getByRole("button", { name: "2 de octubre: 1 de 3 tareas" }));
    expect(screen.getByText(/viernes, 2 de octubre/)).toBeInTheDocument();
  });

  it("cambia de mes y vuelve a hoy", async () => {
    render(<Calendario historial={HISTORIAL} hoy="2026-10-03" />);

    await userEvent.click(screen.getByRole("button", { name: "Mes anterior" }));
    expect(screen.getByRole("heading", { name: "septiembre de 2026" })).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "Hoy" }));
    expect(screen.getByRole("heading", { name: "octubre de 2026" })).toBeInTheDocument();
  });

  it("no deja ir más allá de un trimestre hacia delante", async () => {
    render(<Calendario historial={HISTORIAL} hoy="2026-10-03" />);

    for (let i = 0; i < 3; i++) {
      await userEvent.click(screen.getByRole("button", { name: "Mes siguiente" }));
    }
    expect(screen.getByRole("button", { name: "Mes siguiente" })).toBeDisabled();
  });
});
