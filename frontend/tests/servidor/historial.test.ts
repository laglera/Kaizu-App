/**
 * El historial que pintan el resumen anual y el calendario (ADR-044).
 *
 * Se prueba en una zona al oeste de Greenwich por lo mismo que `fechas.test.ts`: contar
 * días con `Date` en la hora local es la forma más corta de correr una semana entera un
 * día y no enterarse.
 */

import { afterAll, beforeAll, describe, expect, it } from "vitest";

import {
  construirHistorial,
  diaDeLaSemana,
  diasCompletos,
  nivel,
  rejillaDelMes,
  semanasHasta,
  sumarDias,
} from "@/lib/historial";
import type { ResumenHoy } from "@/lib/types";

let zonaOriginal: string | undefined;

beforeAll(() => {
  zonaOriginal = process.env.TZ;
  process.env.TZ = "America/Mexico_City";
});

afterAll(() => {
  process.env.TZ = zonaOriginal;
});

const HOY: ResumenHoy = {
  fecha: "2026-10-03",
  programados: 3,
  cumplidos: 1,
  pendientes: 2,
  dia_completo: false,
};

describe("el historial", () => {
  it("junta los días cerrados con el de hoy, que aún no lo está", () => {
    const historial = construirHistorial(
      [{ fecha: "2026-10-02", programados: 3, cumplidos: 3 }],
      HOY,
    );

    expect(historial).toEqual({
      "2026-10-02": { programados: 3, cumplidos: 3 },
      "2026-10-03": { programados: 3, cumplidos: 1 },
    });
    expect(diasCompletos(historial)).toBe(1);
  });

  it("cuenta también las agendadas, como el panel de hoy", () => {
    const historial = construirHistorial(
      [{ fecha: "2026-10-02", programados: 3, cumplidos: 3 }],
      HOY,
      [
        { id: 1, fecha: "2026-10-01", texto: "Dentista", hecha: true },
        { id: 2, fecha: "2026-10-02", texto: "Recados", hecha: false },
        { id: 3, fecha: "2026-10-03", texto: "Comprar pan", hecha: true },
      ],
    );

    expect(historial).toEqual({
      // Un día sin tareas de cada día también cuenta si tenía algo agendado.
      "2026-10-01": { programados: 1, cumplidos: 1 },
      "2026-10-02": { programados: 4, cumplidos: 3 },
      "2026-10-03": { programados: 4, cumplidos: 2 },
    });
  });

  it("lo agendado para días que no han llegado no cuenta todavía", () => {
    const historial = construirHistorial([], HOY, [
      { id: 1, fecha: "2026-10-09", texto: "Llamar al dentista", hecha: false },
    ]);

    expect(historial["2026-10-09"]).toBeUndefined();
  });
});

describe("el nivel de un día", () => {
  it("no tiene nivel si ese día no tocaba nada", () => {
    expect(nivel(undefined)).toBeNull();
    expect(nivel({ programados: 0, cumplidos: 0 })).toBeNull();
  });

  it("sube con la proporción hecha y llega a 4 solo con todo", () => {
    expect(nivel({ programados: 3, cumplidos: 0 })).toBe(0);
    expect(nivel({ programados: 4, cumplidos: 1 })).toBe(1);
    expect(nivel({ programados: 3, cumplidos: 1 })).toBe(2);
    expect(nivel({ programados: 3, cumplidos: 2 })).toBe(3);
    expect(nivel({ programados: 3, cumplidos: 3 })).toBe(4);
  });
});

describe("las semanas del resumen anual", () => {
  it("empiezan en lunes y la última contiene hoy", () => {
    const semanas = semanasHasta("2026-10-03");

    expect(semanas).toHaveLength(53);
    for (const semana of semanas) {
      expect(semana).toHaveLength(7);
      expect(diaDeLaSemana(semana[0])).toBe(0);
    }
    // El 3 de octubre de 2026 es sábado: la última columna va del lunes 28 al domingo 4.
    expect(semanas.at(-1)).toEqual([
      "2026-09-28",
      "2026-09-29",
      "2026-09-30",
      "2026-10-01",
      "2026-10-02",
      "2026-10-03",
      "2026-10-04",
    ]);
  });

  it("son consecutivas, sin días repetidos ni saltados", () => {
    const dias = semanasHasta("2026-03-29").flat();

    for (let i = 1; i < dias.length; i++) expect(dias[i]).toBe(sumarDias(dias[i - 1], 1));
  });
});

describe("la rejilla de un mes", () => {
  it("deja huecos hasta el día de la semana en que empieza", () => {
    // Octubre de 2026 empieza en jueves: tres huecos (lunes, martes, miércoles).
    const rejilla = rejillaDelMes(2026, 9);

    expect(rejilla.slice(0, 4)).toEqual([null, null, null, "2026-10-01"]);
    expect(rejilla.at(-1)).toBe("2026-10-31");
    expect(rejilla.filter(Boolean)).toHaveLength(31);
  });

  it("sabe cuántos días tiene febrero", () => {
    expect(rejillaDelMes(2028, 1).filter(Boolean)).toHaveLength(29);
    expect(rejillaDelMes(2026, 1).filter(Boolean)).toHaveLength(28);
  });

  it("no deja huecos si el mes empieza en lunes", () => {
    expect(rejillaDelMes(2026, 5)[0]).toBe("2026-06-01");
  });
});
