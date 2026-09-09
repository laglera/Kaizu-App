import { ImageResponse } from "next/og";

import { ApiError, PREFIJO, apiFetch } from "@/lib/api";
import type { TarjetaPublica } from "@/lib/types";

/**
 * La imagen que se ve en WhatsApp, Twitter o LinkedIn sin abrir el enlace.
 *
 * Es la tarea 6 entera: el enlace es el canal de crecimiento, pero lo que decide si
 * alguien pulsa es esta imagen, porque en un chat solo se ve esto.
 *
 * **Se compone para verse a un tercio de su tamaño.** Es como llega a una conversación, y
 * de ahí salen las tres decisiones de esta composición:
 *
 * 1. **Dos cifras y no una.** La racha va igual de grande que el porcentaje, y primero:
 *    "19 días seguidos" cuesta más y se presume más que un 87%, que además es una
 *    fracción y se lee peor de reojo.
 * 2. **El ancho entero se usa.** Las dos tarjetas reparten la fila a partes iguales. Un
 *    tercio de la imagen vacío es un tercio de legibilidad regalado.
 * 3. **Todo dato menor que no aguante el reescalado se va al pie**, en una sola línea. En
 *    miniatura no se leerá; lo que tiene que leerse ya está arriba.
 *
 * Se dibuja con `ImageResponse`, que no es un navegador: acepta un subconjunto de CSS
 * —flexbox sí, grid no— y todo elemento con más de un hijo necesita `display: flex`
 * explícito. De ahí que el marcado sea más plano y más literal de lo que sería en la
 * página; no es descuido, es el motor.
 *
 * Los colores van en hexadecimal y no en tokens de Tailwind por la misma razón: aquí no
 * hay hoja de estilos que resolver. Son los mismos valores que `globals.css`, en su
 * versión clara, porque una imagen incrustada en un chat no tiene modo oscuro. **Copiados
 * a mano, así que se comprueban cuando se toque el tema**: habían divergido en silencio
 * de la paleta actual antes de este rediseño, que es exactamente lo que puede pasar.
 */
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";
export const alt = "Boleta de 30 días en Kaizu";

const FONDO = "#fbfbfa";
const SUPERFICIE = "#ffffff";
const TEXTO = "#1a1a19";
const SUAVE = "#62625f";
const MARCA = "#1b7f5a";
const RACHA = "#d75f19";
const BORDE = "#e4e4e2";

const MARCO = {
  width: "100%",
  height: "100%",
  display: "flex",
  flexDirection: "column" as const,
  background: FONDO,
  color: TEXTO,
  padding: 56,
};

/** Lo que Kaizu es, en una línea, para quien no ha oído hablar de esto nunca. */
const LEMA = "Los hábitos no se marcan: se demuestran. Cada día, con una prueba.";

/**
 * Recorta el nombre para que no empuje la composición.
 *
 * `ImageResponse` no reajusta nada por su cuenta: un nombre largo no se parte ni se
 * encoge, se sale de la imagen y se lleva por delante el resto. Se corta por palabras
 * cuando se puede, porque un nombre partido a mitad de sílaba se lee como un error.
 */
export function recortarNombre(nombre: string, maximo = 26): string {
  const limpio = nombre.trim();
  if (limpio.length <= maximo) return limpio;
  const corte = limpio.slice(0, maximo);
  const espacio = corte.lastIndexOf(" ");
  return `${(espacio > maximo / 2 ? corte.slice(0, espacio) : corte).trimEnd()}…`;
}

/** "1 día" y no "1 días". La cifra se enseña grande: la falta de concordancia se ve. */
export function plural(cantidad: number, singular: string, plural: string): string {
  return cantidad === 1 ? singular : plural;
}

/**
 * La línea de datos menores, ya montada como una sola cadena.
 *
 * Se compone aquí y no en el marcado porque en Satori cada string suelto dentro de un
 * contenedor flex es un item independiente: los separadores acabarían con la separación
 * que decida el motor y no con la que se escribió.
 */
export function pie(tarjeta: TarjetaPublica): string {
  return [
    `${tarjeta.dias_perfectos} ${plural(tarjeta.dias_perfectos, "día perfecto", "días perfectos")}`,
    `${tarjeta.evidencias} ${plural(tarjeta.evidencias, "prueba subida", "pruebas subidas")}`,
    `Nivel ${tarjeta.nivel}`,
  ].join("  ·  ");
}

export default async function Imagen({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;

  let tarjeta: TarjetaPublica | null = null;
  try {
    tarjeta = await apiFetch<TarjetaPublica>(`${PREFIJO}/publico/boleta/${slug}`);
  } catch (error) {
    if (!(error instanceof ApiError && error.status === 404)) throw error;
  }

  // El enlace retirado es la variante con más tráfico frío de todo Kaizu: la ve quien
  // llegó por el enlace de un amigo, sin saber qué es esto. Un fondo vacío con una frase
  // en gris desaprovecha la única vez que esa persona va a mirar hacia aquí, así que
  // lleva marca y lema, igual que la boleta viva.
  if (!tarjeta) {
    return new ImageResponse(
      <div style={{ ...MARCO, justifyContent: "center", alignItems: "flex-start", gap: 24 }}>
        <div style={{ display: "flex", color: MARCA, fontSize: 40, fontWeight: 600 }}>Kaizu</div>
        <div style={{ display: "flex", fontSize: 72, lineHeight: 1.1 }}>
          Esta boleta ya no se comparte
        </div>
        <div style={{ display: "flex", color: SUAVE, fontSize: 32 }}>{LEMA}</div>
      </div>,
      size,
    );
  }

  const nombre = recortarNombre(tarjeta.nombre);

  return new ImageResponse(
    <div style={{ ...MARCO, justifyContent: "space-between" }}>
      <div style={{ display: "flex", flexDirection: "column" }}>
        <div style={{ display: "flex", color: MARCA, fontSize: 34, fontWeight: 600 }}>Kaizu</div>
        <div style={{ display: "flex", fontSize: 64, marginTop: 12, lineHeight: 1.1 }}>
          {nombre}
        </div>
        <div style={{ display: "flex", color: SUAVE, fontSize: 30, marginTop: 6 }}>
          Sus últimos 30 días
        </div>
      </div>

      {/* Las dos tarjetas reparten la fila a partes iguales: es lo que cierra el
            hueco de la derecha, y lo que hace que las dos cifras pesen lo mismo. */}
      <div style={{ display: "flex", gap: 28 }}>
        <Cifra
          etiqueta="Racha más larga"
          valor={String(tarjeta.racha_maxima)}
          unidad={plural(tarjeta.racha_maxima, "día", "días")}
          color={RACHA}
        />
        <Cifra
          etiqueta="Hábitos cumplidos"
          valor={String(tarjeta.cumplimiento)}
          unidad="%"
          color={MARCA}
        />
      </div>

      <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
        <div style={{ display: "flex", color: SUAVE, fontSize: 30 }}>{pie(tarjeta)}</div>
        <div style={{ display: "flex", fontSize: 32 }}>{LEMA}</div>
      </div>
    </div>,
    size,
  );
}

/**
 * Una cifra grande con su etiqueta encima y su unidad al lado.
 *
 * La unidad va aparte y en cuerpo pequeño para que el número quede lo más grande posible
 * sin que "días" o "%" tengan que encogerlo: a un tercio de tamaño, lo que se distingue
 * es el número.
 */
function Cifra({
  etiqueta,
  valor,
  unidad,
  color,
}: {
  etiqueta: string;
  valor: string;
  unidad: string;
  color: string;
}) {
  return (
    <div
      style={{
        display: "flex",
        flexDirection: "column",
        flexGrow: 1,
        flexBasis: 0,
        background: SUPERFICIE,
        border: `2px solid ${BORDE}`,
        borderRadius: 24,
        padding: "26px 36px",
      }}
    >
      <div style={{ display: "flex", color: SUAVE, fontSize: 28 }}>{etiqueta}</div>
      <div style={{ display: "flex", alignItems: "baseline", marginTop: 4 }}>
        <div style={{ display: "flex", fontSize: 120, lineHeight: 1, color }}>{valor}</div>
        <div style={{ display: "flex", fontSize: 44, color, marginLeft: 10 }}>{unidad}</div>
      </div>
    </div>
  );
}
