import type { Metadata } from "next";
import Link from "next/link";

import { HabitoHoy } from "@/components/HabitoHoy";
import { Hud } from "@/components/Hud";
import { Alert, ButtonLink, Card, EmptyState } from "@/components/ui";
import { publicApi } from "@/lib/api";
import { getDia, getProgreso, getResumenHabitos, getUsuario } from "@/lib/dal";

export const metadata: Metadata = { title: "Hoy · Kaizu" };

export default async function DashboardPage() {
  const [usuario, dia, progreso, resumen, reglas] = await Promise.all([
    getUsuario(),
    getDia(),
    getProgreso(),
    getResumenHabitos(),
    publicApi.gameRules().catch(() => null),
  ]);

  const { resumen: hoy, habitos } = dia;
  const pendientes = habitos.filter((h) => h.log === null);
  const hechos = habitos.filter((h) => h.log !== null);

  return (
    <div className="flex flex-col gap-8">
      <header>
        <h1 className="text-2xl font-semibold tracking-tight">
          Hola, {usuario.display_name ?? usuario.username}
        </h1>
        <p className="text-texto-suave mt-1 text-sm">
          {new Date(hoy.fecha).toLocaleDateString("es-ES", {
            weekday: "long",
            day: "numeric",
            month: "long",
          })}
        </p>
      </header>

      <Hud usuario={usuario} reglas={reglas} progreso={progreso} />

      {!usuario.email_verificado ? (
        <Alert tipo="aviso">
          Tu correo aún no está confirmado. Reenvía el enlace desde tu perfil.
        </Alert>
      ) : null}

      {!usuario.consent_evidencia ? (
        <Alert tipo="aviso">
          No has dado el consentimiento para subir fotos y vídeos, así que solo puedes registrar
          hábitos de texto.{" "}
          <Link href="/perfil" className="underline">
            Darlo desde el perfil
          </Link>
          .
        </Alert>
      ) : null}

      {!resumen.cumple_minimo ? (
        <Alert tipo="aviso">
          Tienes {resumen.activos} de los {resumen.minimo} hábitos que recomendamos. Fallar uno pesa
          lo mismo tengas 3 o 5, así que elegir más solo suma.
        </Alert>
      ) : null}

      <ResumenDelDia hoy={hoy} />

      <section>
        <h2 className="font-medium">
          {pendientes.length > 0 ? "Te queda por hacer" : "Todo hecho"}
        </h2>

        {habitos.length === 0 ? (
          <div className="mt-4">
            <EmptyState
              titulo="Hoy no toca ningún hábito"
              descripcion={
                resumen.activos === 0
                  ? "Elige entre 3 y 5 hábitos para empezar. Pueden ser del catálogo o tuyos."
                  : "Ninguno de tus hábitos activos está programado para hoy. Descansa."
              }
            >
              {resumen.activos === 0 ? (
                <ButtonLink href="/habitos/elegir">Elegir hábitos</ButtonLink>
              ) : null}
            </EmptyState>
          </div>
        ) : (
          <ul className="mt-4 flex flex-col gap-3">
            {pendientes.map((habito) => (
              <HabitoHoy
                key={habito.habit_id}
                habito={habito}
                puedeSubirEvidencia={usuario.consent_evidencia}
              />
            ))}
          </ul>
        )}
      </section>

      {hechos.length > 0 ? (
        <section>
          <h2 className="font-medium">Ya registrado</h2>
          <ul className="mt-4 flex flex-col gap-3">
            {hechos.map((habito) => (
              <HabitoHoy
                key={habito.habit_id}
                habito={habito}
                puedeSubirEvidencia={usuario.consent_evidencia}
              />
            ))}
          </ul>
        </section>
      ) : null}
    </div>
  );
}

/**
 * Los dos deltas del día.
 *
 * Enseñar solo el previsto convierte el panel en un marcador de lo perdido. Enseñar
 * también el de completar el día lo convierte en la razón para levantarse del sofá, que
 * es exactamente para lo que sirve esta pantalla.
 */
function ResumenDelDia({ hoy }: { hoy: Awaited<ReturnType<typeof getDia>>["resumen"] }) {
  if (hoy.programados === 0) return null;

  const previsto = Number(hoy.delta_hp_previsto);
  const completo = Number(hoy.delta_hp_si_completo);

  return (
    <Card className="flex flex-wrap items-center justify-between gap-4">
      <div>
        <p className="text-texto-suave text-xs tracking-wide uppercase">Hoy llevas</p>
        <p className="mt-0.5 font-mono text-lg">
          {hoy.cumplidos} de {hoy.programados}
        </p>
      </div>
      <div>
        <p className="text-texto-suave text-xs tracking-wide uppercase">Si el día acabara ahora</p>
        <p className={`mt-0.5 font-mono text-lg ${previsto < 0 ? "text-peligro" : "text-marca"}`}>
          {previsto > 0 ? "+" : ""}
          {previsto} vida
        </p>
      </div>
      {!hoy.dia_completo ? (
        <div>
          <p className="text-texto-suave text-xs tracking-wide uppercase">Completándolo</p>
          <p className="text-marca mt-0.5 font-mono text-lg">+{completo} vida</p>
        </div>
      ) : (
        <p className="text-marca-fuerte text-sm">
          Día completo. El bonus y las monedas llegan al cerrarse la jornada.
        </p>
      )}
    </Card>
  );
}
