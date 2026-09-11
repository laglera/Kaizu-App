/**
 * Los días de calendario de la API, en texto.
 *
 * Se prueba en una zona al oeste de Greenwich porque es donde fallaba: leída como
 * medianoche UTC y formateada en la hora local, una fecha de día es el día anterior.
 */

import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { cuandoEmpieza, fechaDia } from "@/lib/fechas";

let zonaOriginal: string | undefined;

beforeAll(() => {
  zonaOriginal = process.env.TZ;
  process.env.TZ = "America/Mexico_City";
});

afterAll(() => {
  process.env.TZ = zonaOriginal;
});

describe("un día de calendario", () => {
  it("es el mismo día también en Ciudad de México", () => {
    expect(new Date("2026-09-12").getDate()).toBe(11); // lo que pasaba sin fijar la zona
    expect(fechaDia("2026-09-12")).toBe("12 de septiembre");
  });

  it("acepta las opciones de formato de siempre", () => {
    expect(fechaDia("2026-09-12", { weekday: "long", day: "numeric", month: "long" })).toBe(
      "sábado, 12 de septiembre",
    );
  });

  it("dice «mañana» también en el cambio de mes", () => {
    expect(cuandoEmpieza("2026-09-30", "2026-10-01")).toBe("mañana");
  });
});
