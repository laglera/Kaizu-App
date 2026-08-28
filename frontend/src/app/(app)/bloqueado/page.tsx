import type { Metadata } from "next";
import { redirect } from "next/navigation";

import { ButtonLink, Card } from "@/components/ui";
import { publicApi } from "@/lib/api";
import { getUsuario } from "@/lib/dal";

export const metadata: Metadata = { title: "Cuenta bloqueada · Kaizu" };

/**
 * La pantalla del bloqueo por HP 0.
 *
 * Tiene un trabajo y solo uno: dejar clarísimo que la salida está a 24 horas y que se
 * abre completando el día de hoy. El bloqueo debe costar algo, pero una pantalla que solo
 * dice "estás bloqueado" es la que hace que la app se desinstale (DECISIONS.md §2.1).
 */
export default async function BloqueadoPage() {
  const [usuario, reglas] = await Promise.all([
    getUsuario(),
    publicApi.gameRules().catch(() => null),
  ]);

  // Quien no está bloqueado no tiene nada que hacer aquí.
  if (usuario.estado_cuenta !== "bloqueada") redirect("/dashboard");

  return (
    <div className="flex flex-col gap-6">
      <header>
        <h1 className="text-2xl font-semibold tracking-tight">Tu cuenta está bloqueada</h1>
        <p className="text-texto-suave mt-1 text-sm">
          Te quedaste sin vida. Pasa, y tiene arreglo.
        </p>
      </header>

      <Card className="flex flex-col gap-4">
        <h2 className="font-medium">Cómo salir</h2>
        <ol className="flex flex-col gap-3 text-sm">
          <Paso numero={1}>
            Completa <strong>todos</strong> los hábitos que te tocan hoy, con su evidencia.
            Registrar hábitos sigue abierto: es justo lo que te desbloquea.
          </Paso>
          <Paso numero={2}>
            Al cerrarse el día recuperas {reglas?.hp_on_unblock ?? 30} puntos de vida y el acceso
            completo.
          </Paso>
        </ol>
        <ButtonLink href="/dashboard" className="self-start">
          Ir a los hábitos de hoy
        </ButtonLink>
      </Card>

      <Card>
        <h2 className="font-medium">Mientras tanto</h2>
        <p className="text-texto-suave mt-2 text-sm">
          Se quedan en pausa la tienda, el modo descanso y las invitaciones de compañero. Lo demás
          —tus hábitos, tu boleta, tus datos— sigue donde estaba.
        </p>
      </Card>

      <Card>
        <h2 className="font-medium">Y para que no vuelva a pasar</h2>
        <p className="text-texto-suave mt-2 text-sm">
          La regla es una sola: cumplir <strong>dos de cada tres</strong> hábitos no te resta vida.
          Por encima de eso subes. Si sabes que vienen días imposibles, programa un descanso con 24
          horas de antelación y esos días no cuentan.
        </p>
      </Card>
    </div>
  );
}

function Paso({ numero, children }: { numero: number; children: React.ReactNode }) {
  return (
    <li className="flex gap-3">
      <span className="bg-marca-suave text-marca-fuerte flex size-6 shrink-0 items-center justify-center rounded-full text-xs font-medium">
        {numero}
      </span>
      <span>{children}</span>
    </li>
  );
}
