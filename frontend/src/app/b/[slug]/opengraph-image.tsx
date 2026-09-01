import { ImageResponse } from "next/og";

import { ApiError, PREFIJO, apiFetch } from "@/lib/api";
import type { TarjetaPublica } from "@/lib/types";

/**
 * La imagen que se ve en WhatsApp, Twitter o LinkedIn sin abrir el enlace.
 *
 * Es la tarea 6 entera: el enlace es el canal de crecimiento, pero lo que decide si
 * alguien pulsa es esta imagen, porque en un chat solo se ve esto.
 *
 * Se dibuja con `ImageResponse`, que no es un navegador: acepta un subconjunto de CSS
 * —flexbox sí, grid no— y todo elemento con más de un hijo necesita `display: flex`
 * explícito. De ahí que el marcado sea más plano y más literal de lo que sería en la
 * página; no es descuido, es el motor.
 *
 * Los colores van en hexadecimal y no en tokens de Tailwind por la misma razón: aquí no
 * hay hoja de estilos que resolver. Son los mismos valores que `globals.css`, en su
 * versión clara, porque una imagen incrustada en un chat no tiene modo oscuro.
 */
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";
export const alt = "Boleta de 30 días en Kaizu";

const FONDO = "#faf9f7";
const SUPERFICIE = "#ffffff";
const TEXTO = "#1c1c1a";
const SUAVE = "#62625f";
const MARCA = "#2f6f4e";
const BORDE = "#e4e4e2";

export default async function Imagen({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;

  let tarjeta: TarjetaPublica | null = null;
  try {
    tarjeta = await apiFetch<TarjetaPublica>(`${PREFIJO}/publico/boleta/${slug}`);
  } catch (error) {
    if (!(error instanceof ApiError && error.status === 404)) throw error;
  }

  if (!tarjeta) {
    return new ImageResponse(
      <div
        style={{
          width: "100%",
          height: "100%",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          background: FONDO,
          color: SUAVE,
          fontSize: 48,
        }}
      >
        Esta boleta ya no se comparte
      </div>,
      size,
    );
  }

  return new ImageResponse(
    <div
      style={{
        width: "100%",
        height: "100%",
        display: "flex",
        flexDirection: "column",
        justifyContent: "space-between",
        background: FONDO,
        color: TEXTO,
        padding: 72,
      }}
    >
      <div style={{ display: "flex", flexDirection: "column" }}>
        <div style={{ display: "flex", color: MARCA, fontSize: 32, fontWeight: 600 }}>Kaizu</div>
        <div style={{ display: "flex", fontSize: 64, marginTop: 16 }}>{tarjeta.nombre}</div>
        <div style={{ display: "flex", color: SUAVE, fontSize: 28, marginTop: 8 }}>
          30 días de hábitos con prueba
        </div>
      </div>

      <div style={{ display: "flex", alignItems: "flex-end", gap: 48 }}>
        <div
          style={{
            display: "flex",
            flexDirection: "column",
            background: SUPERFICIE,
            border: `2px solid ${BORDE}`,
            borderRadius: 24,
            padding: "32px 40px",
          }}
        >
          <div style={{ display: "flex", color: SUAVE, fontSize: 24 }}>Cumplidos</div>
          <div style={{ display: "flex", fontSize: 120, lineHeight: 1, color: MARCA }}>
            {tarjeta.cumplimiento}%
          </div>
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: 20, paddingBottom: 8 }}>
          <Dato termino="Días perfectos" valor={String(tarjeta.dias_perfectos)} />
          <Dato termino="Racha más larga" valor={`${tarjeta.racha_maxima} días`} />
          <Dato termino="Pruebas subidas" valor={String(tarjeta.evidencias)} />
        </div>
      </div>
    </div>,
    size,
  );
}

function Dato({ termino, valor }: { termino: string; valor: string }) {
  return (
    // La etiqueta lleva ancho fijo para que las tres cifras caigan en la misma columna:
    // con `gap` a secas, "Racha más larga" empuja su valor más a la derecha que los otros
    // dos y la lista se lee torcida.
    <div style={{ display: "flex", alignItems: "baseline" }}>
      <div style={{ display: "flex", width: 240, color: SUAVE, fontSize: 26 }}>{termino}</div>
      <div style={{ display: "flex", fontSize: 40 }}>{valor}</div>
    </div>
  );
}
