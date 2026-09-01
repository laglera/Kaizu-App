import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import { ApiError, PREFIJO, apiFetch } from "@/lib/api";
import type { TarjetaPublica } from "@/lib/types";

/**
 * La boleta compartida: la única pantalla de Kaizu que se ve sin cuenta.
 *
 * Vive fuera del grupo `(app)` a propósito, sin navegación ni HUD: quien llega aquí desde
 * un enlace no tiene sesión, y enseñarle una barra con "Hoy" y "Hábitos" que no puede
 * abrir es prometerle una aplicación que todavía no es suya.
 */
async function cargar(slug: string): Promise<TarjetaPublica | null> {
  try {
    return await apiFetch<TarjetaPublica>(`${PREFIJO}/publico/boleta/${slug}`);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) return null;
    throw error;
  }
}

export async function generateMetadata({
  params,
}: {
  params: Promise<{ slug: string }>;
}): Promise<Metadata> {
  const { slug } = await params;
  const tarjeta = await cargar(slug);
  if (!tarjeta) return { title: "Boleta no disponible · Kaizu" };

  // Lo que se lee en WhatsApp o en Twitter antes de abrir nada. La imagen la genera
  // `opengraph-image.tsx`, que Next enlaza aquí solo.
  const titulo = `${tarjeta.nombre} · ${tarjeta.cumplimiento}% en 30 días`;
  return {
    title: `${titulo} · Kaizu`,
    description: `${tarjeta.dias_perfectos} días perfectos, racha de ${tarjeta.racha_maxima}. Hábitos con evidencia.`,
    openGraph: { title: titulo, type: "website" },
    twitter: { card: "summary_large_image", title: titulo },
  };
}

export default async function BoletaPublicaPage({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  const tarjeta = await cargar(slug);
  if (!tarjeta) notFound();

  const fecha = (iso: string) =>
    new Date(iso).toLocaleDateString("es-ES", { day: "numeric", month: "short" });

  return (
    <main className="mx-auto flex w-full max-w-lg flex-col gap-6 px-6 py-12">
      <header>
        <p className="text-marca text-sm font-semibold tracking-tight">Kaizu</p>
        <h1 className="mt-2">{tarjeta.nombre}</h1>
        <p className="text-texto-suave mt-1 text-sm">
          Del {fecha(tarjeta.desde)} al {fecha(tarjeta.hasta)}
        </p>
      </header>

      <div className="bg-superficie border-borde rounded-caja border p-6">
        <p className="text-texto-suave text-sm">Hábitos cumplidos</p>
        <p className="mt-1 font-mono text-5xl">{tarjeta.cumplimiento}%</p>

        <dl className="mt-6 grid grid-cols-2 gap-4 text-sm">
          <Dato termino="Días perfectos" valor={tarjeta.dias_perfectos} />
          <Dato termino="Racha más larga" valor={`${tarjeta.racha_maxima} días`} />
          <Dato termino="Nivel" valor={tarjeta.nivel} />
          <Dato termino="Pruebas subidas" valor={tarjeta.evidencias} />
        </dl>
      </div>

      <p className="text-texto-suave text-sm">
        En Kaizu los hábitos no se marcan, se demuestran: cada día hay que subir una prueba de lo
        que has hecho.{" "}
        <Link href="/crear-cuenta" className="text-marca underline underline-offset-4">
          Crear una cuenta
        </Link>
      </p>
    </main>
  );
}

function Dato({ termino, valor }: { termino: string; valor: string | number }) {
  return (
    <div>
      <dt className="text-texto-suave text-xs">{termino}</dt>
      <dd className="mt-0.5 font-mono text-xl">{valor}</dd>
    </div>
  );
}
