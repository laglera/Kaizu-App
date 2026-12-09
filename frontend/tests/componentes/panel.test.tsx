/**
 * Las piezas del panel con estado propio: las tareas de hoy, añadir una, la agenda y el
 * día elegido en el calendario (ADR-044, ADR-045).
 *
 * Las Server Actions se sustituyen por dobles. Lo que se prueba es la mitad de cliente:
 * qué se manda, qué se abre y qué se lee en pantalla.
 */

import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { HabitoDelDia, ResumenHoy, TareaAgendada } from "@/lib/types";

const acciones = vi.hoisted(() => ({
  completarHabito: vi.fn(async (..._args: unknown[]) => ({})),
  deshacerRegistro: vi.fn(async (..._args: unknown[]) => ({})),
  crearTarea: vi.fn(async (..._args: unknown[]): Promise<{ exito?: string; error?: string }> => ({
    exito: "«Leer» empieza a contar mañana",
  })),
  agendarTarea: vi.fn(async (..._args: unknown[]): Promise<{ exito?: string; error?: string }> => ({
    exito: "«Dentista» agendada",
  })),
  marcarTareaAgendada: vi.fn(async (..._args: unknown[]) => ({})),
  quitarTareaAgendada: vi.fn(async (..._args: unknown[]) => ({})),
}));

vi.mock("@/lib/actions/logs", () => acciones);
vi.mock("@/lib/actions/habits", () => acciones);
vi.mock("@/lib/actions/agenda", () => acciones);

const { Tarea } = await import("@/components/Tarea");
const { NuevaTarea } = await import("@/components/NuevaTarea");
const { PanelDia } = await import("@/components/PanelDia");

function tarea(cambios: Partial<HabitoDelDia> = {}): HabitoDelDia {
  return {
    habit_id: 7,
    nombre: "Leer 10 páginas",
    criterio_exito: "Contar en una nota qué has hecho",
    tipo_evidencia: "texto",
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
      },
    });
    render(<Tarea habito={hecha} puedeSubirEvidencia />);

    expect(screen.getByText("(hecha)")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Deshacer" }));

    await waitFor(() => expect(acciones.deshacerRegistro).toHaveBeenCalledWith(31));
  });

  it("si el servidor rechaza la nota, la nota sigue escrita para corregirla", async () => {
    acciones.completarHabito.mockResolvedValueOnce({ error: "Cuenta un poco más" });
    render(<Tarea habito={tarea()} puedeSubirEvidencia />);

    await userEvent.click(screen.getByRole("button", { name: "Completar «Leer 10 páginas»" }));
    await userEvent.type(screen.getByLabelText("¿Qué has hecho?"), "Dos capítulos");
    await userEvent.click(screen.getByRole("button", { name: "Hecha" }));

    expect(await screen.findByText("Cuenta un poco más")).toBeInTheDocument();
    expect(screen.getByLabelText("¿Qué has hecho?")).toHaveValue("Dos capítulos");
  });
});

describe("añadir una tarea", () => {
  it("está abierta de entrada cuando no hay ninguna", () => {
    render(<NuevaTarea fecha="2026-10-03" esHoy abiertaDeInicio puedeSubirEvidencia />);

    expect(screen.getByLabelText("Nueva tarea")).toBeVisible();
  });

  it("por defecto la agenda solo para ese día", async () => {
    render(<NuevaTarea fecha="2026-10-03" esHoy abiertaDeInicio puedeSubirEvidencia />);

    await userEvent.type(screen.getByLabelText("Nueva tarea"), "Dentista");
    await userEvent.click(screen.getByRole("button", { name: "Añadir" }));

    await waitFor(() => expect(acciones.agendarTarea).toHaveBeenCalled());
    expect(acciones.agendarTarea.mock.calls[0].slice(0, 2)).toEqual(["2026-10-03", true]);
    expect(acciones.crearTarea).not.toHaveBeenCalled();
  });

  it("hoy deja elegir que sea de cada día, con su forma de demostrarse", async () => {
    render(<NuevaTarea fecha="2026-10-03" esHoy abiertaDeInicio puedeSubirEvidencia />);

    await userEvent.type(screen.getByLabelText("Nueva tarea"), "Leer");
    await userEvent.selectOptions(screen.getByLabelText("Cuándo toca"), "texto");
    await userEvent.click(screen.getByRole("button", { name: "Añadir" }));

    await waitFor(() => expect(acciones.crearTarea).toHaveBeenCalled());
    const datos = acciones.crearTarea.mock.calls[0][1] as unknown as FormData;
    expect(datos.get("nombre")).toBe("Leer");
    expect(datos.get("tipo_evidencia")).toBe("texto");
    expect(await screen.findByText("«Leer» empieza a contar mañana")).toBeInTheDocument();
  });

  it("si el servidor la rechaza, lo escrito y lo elegido siguen ahí", async () => {
    acciones.crearTarea.mockResolvedValueOnce({ error: "Solo una sin evidencia" });
    render(<NuevaTarea fecha="2026-10-03" esHoy abiertaDeInicio puedeSubirEvidencia />);

    await userEvent.type(screen.getByLabelText("Nueva tarea"), "Meditar");
    await userEvent.selectOptions(screen.getByLabelText("Cuándo toca"), "checkbox");
    await userEvent.click(screen.getByRole("button", { name: "Añadir" }));

    expect(await screen.findByText("Solo una sin evidencia")).toBeInTheDocument();
    expect(screen.getByLabelText("Nueva tarea")).toHaveValue("Meditar");
    expect(screen.getByLabelText("Cuándo toca")).toHaveValue("checkbox");
  });

  it("añadida, el campo se vacía para la siguiente", async () => {
    render(<NuevaTarea fecha="2026-10-03" esHoy abiertaDeInicio puedeSubirEvidencia />);

    await userEvent.type(screen.getByLabelText("Nueva tarea"), "Dentista");
    await userEvent.click(screen.getByRole("button", { name: "Añadir" }));

    expect(await screen.findByText("«Dentista» agendada")).toBeInTheDocument();
    expect(screen.getByLabelText("Nueva tarea")).toHaveValue("");
  });

  it("otro día solo agenda: las de cada día empiezan mañana, no ese día", () => {
    render(<NuevaTarea fecha="2026-10-09" esHoy={false} abiertaDeInicio puedeSubirEvidencia />);

    const opciones = screen.getAllByRole("option").map((o) => o.textContent);
    expect(opciones).toEqual(["Solo el 9 de octubre"]);
  });

  it("no deja elegir foto ni vídeo sin consentimiento", () => {
    render(<NuevaTarea fecha="2026-10-03" esHoy abiertaDeInicio puedeSubirEvidencia={false} />);

    expect(screen.getByRole("option", { name: "Cada día · con una foto" })).toBeDisabled();
    expect(screen.getByRole("option", { name: "Cada día · con un vídeo" })).toBeDisabled();
  });
});

describe("el día elegido en el calendario", () => {
  const HOY: ResumenHoy = {
    fecha: "2026-10-03",
    programados: 1,
    cumplidos: 0,
    pendientes: 1,
    dia_completo: false,
  };
  const HISTORIAL = {
    "2026-10-01": { programados: 3, cumplidos: 3 },
    "2026-10-02": { programados: 3, cumplidos: 1 },
    "2026-10-03": { programados: 1, cumplidos: 0 },
  };
  const AGENDA: TareaAgendada[] = [
    { id: 1, fecha: "2026-10-03", texto: "Comprar pan", hecha: false },
    { id: 2, fecha: "2026-10-09", texto: "Llamar al dentista", hecha: false },
  ];

  function panel() {
    return render(
      <PanelDia
        resumen={<p>El año</p>}
        hoy={HOY}
        historial={HISTORIAL}
        deHoy={[tarea({ tipo_evidencia: "checkbox" })]}
        agenda={AGENDA}
        porEmpezar={null}
        sinTareas={false}
        puedeSubirEvidencia
      />,
    );
  }

  it("abre en hoy, con las de cada día y las agendadas juntas", () => {
    panel();

    expect(screen.getByRole("heading", { name: "Tareas de hoy" })).toBeInTheDocument();
    expect(screen.getByText("Leer 10 páginas")).toBeInTheDocument();
    expect(screen.getByText("Comprar pan")).toBeInTheDocument();
    expect(screen.getByText("0 de 2 hechas")).toBeInTheDocument();
    // El año va en la columna del calendario, que es la que recibe el resumen.
    expect(screen.getByText("El año")).toBeInTheDocument();
    expect(screen.queryByText("Llamar al dentista")).not.toBeInTheDocument();
  });

  it("al tocar un día futuro enseña lo que tiene agendado y deja agendar más", async () => {
    panel();

    await userEvent.click(
      screen.getByRole("button", { name: "9 de octubre: aún no ha llegado, 1 agendada" }),
    );

    expect(screen.getByRole("heading", { name: "Tareas del día" })).toBeInTheDocument();
    expect(screen.getByText("Llamar al dentista")).toBeInTheDocument();
    expect(screen.queryByText("Leer 10 páginas")).not.toBeInTheDocument();
    // Lo futuro no se tacha: no hay botón para hacerlo.
    expect(screen.queryByRole("button", { name: /Tachar «Llamar al dentista»/ })).toBeNull();
    expect(screen.getByRole("button", { name: "Agendar tarea" })).toBeInTheDocument();
  });

  it("un día pasado dice cómo fue y no deja agendar", async () => {
    panel();

    await userEvent.click(screen.getByRole("button", { name: "2 de octubre: 1 de 3 tareas" }));

    expect(screen.getByText("Ese día hiciste 1 de 3 tareas.")).toBeInTheDocument();
    expect(screen.getByText("No había nada agendado.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Agendar tarea|Añadir tarea/ })).toBeNull();
  });

  it("un día pasado sin nada lo dice una vez, no dos", async () => {
    panel();

    await userEvent.click(screen.getByRole("button", { name: "Mes anterior" }));
    await userEvent.click(screen.getByRole("button", { name: /^30 de septiembre/ }));

    expect(screen.getByText("Ese día no tenías ninguna tarea.")).toBeInTheDocument();
    expect(screen.queryByText("No había nada agendado.")).not.toBeInTheDocument();
  });

  it("vuelve a hoy desde el panel y desde el calendario", async () => {
    panel();

    await userEvent.click(screen.getByRole("button", { name: "Mes anterior" }));
    expect(screen.getByRole("heading", { name: "septiembre de 2026" })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Hoy" }));
    expect(screen.getByRole("heading", { name: "octubre de 2026" })).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: /^9 de octubre/ }));
    await userEvent.click(screen.getByRole("button", { name: "Volver a hoy" }));
    expect(screen.getByRole("heading", { name: "Tareas de hoy" })).toBeInTheDocument();
  });

  it("tacha una agendada de hoy y la puede quitar", async () => {
    panel();

    await userEvent.click(screen.getByRole("button", { name: "Tachar «Comprar pan»" }));
    await waitFor(() => expect(acciones.marcarTareaAgendada).toHaveBeenCalledWith(1, true));

    await userEvent.click(screen.getByRole("button", { name: "Quitar «Comprar pan»" }));
    await waitFor(() => expect(acciones.quitarTareaAgendada).toHaveBeenCalledWith(1));
  });

  it("no deja ir más allá de un trimestre hacia delante", async () => {
    panel();

    for (let i = 0; i < 3; i++) {
      await userEvent.click(screen.getByRole("button", { name: "Mes siguiente" }));
    }
    expect(screen.getByRole("button", { name: "Mes siguiente" })).toBeDisabled();
  });
});
