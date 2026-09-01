import type { Metadata } from "next";

import { EvidenciaParaVotar } from "@/components/Jurado";
import { EmptyState } from "@/components/ui";
import { getColaJurado } from "@/lib/dal";

export const metadata: Metadata = { title: "Jurado · Kaizu" };

export default async function JuradoPage() {
  const cola = await getColaJurado();

  return (
    <div className="flex flex-col gap-6">
      <header>
        <h1>Jurado</h1>
        <p className="text-texto-suave mt-1 max-w-prose text-sm">
          La evidencia de tu clan que espera tu voto. Dos personas deciden; si nadie mira en 48
          horas, se da por buena. Nadie sabrá qué votaste tú.
        </p>
      </header>

      {!cola.activo ? (
        <EmptyState
          titulo="Tu clan no valida por pares"
          descripcion="La evidencia se da por buena al subirla. Quien lidera el clan puede encender el jurado desde la pantalla del clan."
        />
      ) : cola.items.length === 0 ? (
        <EmptyState
          titulo="Nada que juzgar ahora mismo"
          descripcion="Cuando alguien de tu clan suba una evidencia, aparecerá aquí."
        />
      ) : (
        <ul className="flex flex-col gap-4">
          {cola.items.map((item) => (
            <EvidenciaParaVotar key={item.habit_log_id} item={item} />
          ))}
        </ul>
      )}
    </div>
  );
}
