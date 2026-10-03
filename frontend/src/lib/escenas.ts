/**
 * Los cuatro fondos de Kaizu (ADR-044).
 *
 * Cada escena es una imagen y un velo de color encima. El velo no es decoración: es lo
 * que hace que el texto blanco del cristal se lea sobre un cielo claro o sobre un campo
 * amarillo. Por eso cada uno tiene su opacidad, medida a ojo contra la zona más clara de
 * su imagen, y no una común para las cuatro.
 */

export type Escena = {
  id: "cielo" | "asfalto" | "santorini" | "verano";
  src: string;
  /** Color del velo, con su opacidad. */
  velo: string;
  /** El encuadre al recortar en pantallas estrechas: lo que no puede quedarse fuera. */
  encuadre: string;
};

export const ESCENAS: readonly Escena[] = [
  {
    id: "cielo",
    src: "/escenas/cielo.jpg",
    velo: "rgb(8 52 128 / 0.42)",
    encuadre: "50% 40%",
  },
  {
    id: "asfalto",
    src: "/escenas/asfalto.jpg",
    velo: "rgb(24 24 26 / 0.38)",
    encuadre: "60% 60%",
  },
  {
    id: "santorini",
    src: "/escenas/santorini.jpg",
    velo: "rgb(110 18 52 / 0.5)",
    encuadre: "65% 55%",
  },
  {
    id: "verano",
    src: "/escenas/verano.jpg",
    velo: "rgb(120 92 0 / 0.46)",
    encuadre: "55% 60%",
  },
];

/**
 * Una escena al azar.
 *
 * Se elige en el servidor y en cada visita. Hacerlo en el cliente pintaría primero una y
 * luego otra, y fijarla por usuario obligaría a guardar algo que no aporta nada: lo que
 * se busca es que entrar no sea siempre la misma postal.
 */
export function escenaAlAzar(aleatorio: () => number = Math.random): Escena {
  return ESCENAS[Math.floor(aleatorio() * ESCENAS.length)] ?? ESCENAS[0];
}
