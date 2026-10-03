/** Las escenas de fondo (ADR-044). */

import { describe, expect, it } from "vitest";

import { ESCENAS, escenaDistinta, escenaPorId } from "@/lib/escenas";

describe("las escenas", () => {
  it("salir nunca repite la que había, con cualquier azar", () => {
    for (const actual of ESCENAS) {
      for (const azar of [0, 0.34, 0.67, 0.999]) {
        expect(escenaDistinta(actual.id, () => azar).id).not.toBe(actual.id);
      }
    }
  });

  it("una cookie con un valor raro no es ninguna escena", () => {
    expect(escenaPorId("cielo")?.id).toBe("cielo");
    expect(escenaPorId("../../etc/passwd")).toBeUndefined();
    expect(escenaPorId(undefined)).toBeUndefined();
  });
});
