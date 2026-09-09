/**
 * La imagen que se ve en WhatsApp, Twitter o LinkedIn sin abrir el enlace.
 *
 * Se prueba aquí y no en `componentes` porque no es un componente: es una función de
 * servidor que llama a la API y devuelve un PNG.
 *
 * Lo que se comprueba es lo que falla en silencio. Que la imagen se genere: un error
 * dentro de `ImageResponse` no rompe la página de la boleta, así que nadie se entera de
 * que el enlace se comparte sin imagen. Y las decisiones de texto que se ven grandes —el
 * plural de la cifra, el recorte del nombre—, porque el sitio donde se notan es un chat
 * ajeno y ahí ya no hay vuelta atrás.
 *
 * Lo que **no** se comprueba es la composición. Un test no sabe si la imagen se lee a un
 * tercio de su tamaño; eso se mira sobre el render real y se anota en el propio fichero.
 */

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError } from "@/lib/api";

const TARJETA = {
  nombre: "Alejandro",
  desde: "2026-08-10",
  hasta: "2026-09-08",
  dias_con_datos: 30,
  dias_perfectos: 24,
  cumplimiento: 87,
  habitos_cumplidos: 78,
  evidencias: 96,
  nivel: 7,
  racha_actual: 12,
  racha_maxima: 19,
};

const respuesta: { tarjeta: typeof TARJETA | null } = { tarjeta: TARJETA };

vi.mock("@/lib/api", async () => {
  const real = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return {
    ...real,
    apiFetch: vi.fn(async () => {
      if (respuesta.tarjeta === null) {
        throw new real.ApiError("No existe", 404, "not_found");
      }
      return respuesta.tarjeta;
    }),
  };
});

async function pintar(tarjeta: typeof TARJETA | null) {
  respuesta.tarjeta = tarjeta;
  const modulo = await import("@/app/b/[slug]/opengraph-image");
  return modulo.default({ params: Promise.resolve({ slug: "abc123" }) });
}

/** Los ocho primeros bytes de todo PNG. Que el cuerpo pese no demuestra que sea una imagen. */
const FIRMA_PNG = Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]);

beforeEach(() => {
  respuesta.tarjeta = TARJETA;
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("la imagen", () => {
  it("se genera y es un PNG", async () => {
    const imagen = await pintar(TARJETA);
    const bytes = Buffer.from(await imagen.arrayBuffer());
    expect(bytes.subarray(0, 8)).toEqual(FIRMA_PNG);
    expect(bytes.length).toBeGreaterThan(1000);
  });

  it("se genera también cuando el enlace ya no existe", async () => {
    // Es la variante con más tráfico frío de todo Kaizu: la ve quien llegó por el enlace
    // de un amigo. Un 404 de la API no puede traducirse en un error al generar la imagen.
    const imagen = await pintar(null);
    expect(Buffer.from(await imagen.arrayBuffer()).subarray(0, 8)).toEqual(FIRMA_PNG);
  });

  it("no se traga un error que no sea un 404", async () => {
    // Un 500 de la API es un fallo de verdad y tiene que subir: enseñar la imagen de
    // "boleta retirada" cuando la API está caída convierte una avería en un enlace roto
    // para siempre en la caché de WhatsApp.
    const { apiFetch } = await import("@/lib/api");
    vi.mocked(apiFetch).mockRejectedValueOnce(new ApiError("Vaya", 500, "error"));
    await expect(pintar(TARJETA)).rejects.toThrow(ApiError);
  });

  it("aguanta una boleta a cero sin cifras raras", async () => {
    const imagen = await pintar({
      ...TARJETA,
      racha_maxima: 0,
      cumplimiento: 0,
      dias_perfectos: 0,
      evidencias: 0,
    });
    expect(Buffer.from(await imagen.arrayBuffer()).subarray(0, 8)).toEqual(FIRMA_PNG);
  });
});

describe("el texto que se ve grande", () => {
  it("concuerda el plural con la cifra", async () => {
    const { plural } = await import("@/app/b/[slug]/opengraph-image");
    expect(plural(1, "día", "días")).toBe("día");
    expect(plural(19, "día", "días")).toBe("días");
    // Cero es plural en español: "0 días", no "0 día".
    expect(plural(0, "día", "días")).toBe("días");
  });

  it("monta el pie con cada dato en su número", async () => {
    const { pie } = await import("@/app/b/[slug]/opengraph-image");
    expect(pie({ ...TARJETA, dias_perfectos: 1, evidencias: 1, nivel: 3 })).toBe(
      "1 día perfecto  ·  1 prueba subida  ·  Nivel 3",
    );
    expect(pie(TARJETA)).toBe("24 días perfectos  ·  96 pruebas subidas  ·  Nivel 7");
  });
});

describe("el recorte del nombre", () => {
  it("deja intacto el que cabe", async () => {
    const { recortarNombre } = await import("@/app/b/[slug]/opengraph-image");
    expect(recortarNombre("Alejandro")).toBe("Alejandro");
  });

  it("corta por palabras el que no cabe", async () => {
    // `ImageResponse` no encoge ni parte nada: un nombre largo se sale de la imagen y se
    // lleva por delante el resto de la composición.
    const { recortarNombre } = await import("@/app/b/[slug]/opengraph-image");
    expect(recortarNombre("María del Carmen Fernández-Villaverde")).toBe("María del Carmen…");
  });

  it("corta a mitad de palabra solo cuando no hay dónde partir", async () => {
    const { recortarNombre } = await import("@/app/b/[slug]/opengraph-image");
    expect(recortarNombre("Supercalifragilisticoespialidoso", 12)).toBe("Supercalifra…");
  });

  it("no deja un espacio colgando delante de los puntos", async () => {
    const { recortarNombre } = await import("@/app/b/[slug]/opengraph-image");
    expect(recortarNombre("Alejandro de la Fuente", 18)).toBe("Alejandro de la…");
  });
});
