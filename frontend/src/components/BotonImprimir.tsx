"use client";

import { Button } from "@/components/ui";

/**
 * "Guardar como PDF" es el diálogo de impresión del navegador.
 *
 * No hay generador de PDF en el servidor y es deliberado (ADR-025): el navegador ya
 * imprime a PDF con las tipografías y los colores reales de la aplicación, y montar un
 * Chrome sin cabeza en el backend para reproducir peor lo que el navegador hace bien
 * costaría una dependencia enorme y un renderizado que hay que mantener en paralelo.
 */
export function BotonImprimir() {
  return (
    <Button onClick={() => window.print()} className="no-imprimir">
      Guardar como PDF
    </Button>
  );
}
