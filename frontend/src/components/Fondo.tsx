import Image from "next/image";

import type { Escena } from "@/lib/escenas";

/**
 * La escena a pantalla completa, detrás de todo.
 *
 * Va `fixed` para que no se desplace con el contenido: el cristal de los paneles difumina
 * lo que tiene detrás, y si el fondo se moviera con el scroll los paneles cambiarían de
 * color al bajar.
 *
 * `preload` porque es lo más grande de la pantalla y lo primero que se ve; sin él, el
 * navegador lo pide tarde y la página aparece un instante sobre negro.
 *
 * Las escenas están a 2560 px, escaladas con Real-ESRGAN desde unos originales de
 * 735–960 px que en pantalla se veían borrosos (ADR-044). Así nunca se amplían: el
 * optimizador solo las reduce al ancho de cada dispositivo, que es lo que evita mandarle
 * un megabyte a un móvil. Calidad 85 y no la 75 por defecto, porque son pinturas con
 * textura fina y a 75 se empastaban los trazos.
 */
export function Fondo({ escena }: { escena: Escena }) {
  return (
    <div aria-hidden="true" className="fixed inset-0 -z-10 overflow-hidden bg-[#0e0f12]">
      <Image
        src={escena.src}
        alt=""
        fill
        preload
        quality={85}
        sizes="100vw"
        className="object-cover"
        style={{ objectPosition: escena.encuadre }}
      />
      <div className="absolute inset-0" style={{ backgroundColor: escena.velo }} />
      {/* Un degradado abajo: es donde más texto cae en móvil y donde las cuatro imágenes
          tienen más luz (agua, asfalto, campo). */}
      <div className="absolute inset-0 bg-gradient-to-b from-transparent via-transparent to-black/35" />
    </div>
  );
}
