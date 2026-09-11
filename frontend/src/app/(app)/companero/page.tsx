import type { Metadata } from "next";
import Link from "next/link";

import { HabitoDelCompanero, InvitarCompanero, TerminarPareja } from "@/components/Companero";
import { cuandoEmpieza } from "@/components/HoySinHabitos";
import { Card, EmptyState } from "@/components/ui";
import { getBuddy, getDiaDelCompanero } from "@/lib/dal";

export const metadata: Metadata = { title: "Compañero · Kaizu" };

export default async function CompaneroPage() {
  const [estado, dia] = await Promise.all([getBuddy(), getDiaDelCompanero()]);

  if (!estado.companero || !dia) {
    return (
      <div className="flex flex-col gap-6">
        <header>
          <h1>Tu compañero</h1>
          <p className="text-texto-suave mt-1 max-w-prose text-sm">
            Una persona, no un grupo. Hacer esto solo funciona menos que hacerlo con alguien
            mirando. Si lo que buscas es un grupo,{" "}
            <Link href="/clan" className="text-marca underline underline-offset-4">
              para eso está el clan
            </Link>
            .
          </p>
        </header>
        <InvitarCompanero hayPendiente={estado.invitacion_pendiente !== null} />
        <EmptyState
          titulo="Aún no tienes compañero"
          descripcion="En cuanto alguien acepte tu enlace, veréis el día del otro aquí mismo."
        />
      </div>
    );
  }

  const nombre = dia.companero.display_name ?? dia.companero.username;
  const cumplidos = dia.habitos.filter((h) => h.log !== null).length;
  const hp = Number(dia.hp_actual);

  return (
    <div className="flex flex-col gap-8">
      <header>
        <h1>El día de {nombre}</h1>
        <p className="text-texto-suave mt-1 max-w-prose text-sm">
          {/* Su día, no el nuestro: si vive en otro huso, su "hoy" empieza a otra hora. */}
          {new Date(dia.fecha).toLocaleDateString("es-ES", {
            weekday: "long",
            day: "numeric",
            month: "long",
          })}{" "}
          · nivel {dia.companero.nivel}, racha de {dia.companero.racha_actual} días
        </p>
      </header>

      <Card className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="text-texto-suave text-xs">Lleva hoy</p>
          <p className="mt-0.5 font-mono text-lg">
            {cumplidos} de {dia.habitos.length}
          </p>
        </div>
        <div className="min-w-40 flex-1">
          <div className="flex items-baseline justify-between text-sm">
            <span className="text-texto-suave">Su vida</span>
            <span className="font-mono">
              {hp}/{dia.hp_max}
            </span>
          </div>
          <div
            role="meter"
            aria-valuenow={hp}
            aria-valuemin={0}
            aria-valuemax={dia.hp_max}
            aria-label={`Puntos de vida de ${nombre}`}
            className="border-borde rounded-pastilla mt-1.5 h-2 overflow-hidden border"
          >
            <div
              className="bg-hp rounded-pastilla h-full"
              style={{ width: `${Math.max(0, Math.min(100, (hp / dia.hp_max) * 100))}%` }}
            />
          </div>
        </div>
      </Card>

      {dia.habitos.length === 0 ? (
        dia.habitos_activos === 0 ? (
          <EmptyState
            titulo="Todavía no ha elegido sus hábitos"
            descripcion="En cuanto los elija, verás aquí su día."
          />
        ) : dia.empiezan_el ? (
          <EmptyState
            titulo={`Sus hábitos empiezan ${cuandoEmpieza(dia.fecha, dia.empiezan_el)}`}
            descripcion="Un hábito cuenta desde el día siguiente a elegirlo. Hoy no se juega nada."
          />
        ) : (
          <EmptyState
            titulo="Hoy no le toca ningún hábito"
            descripcion="Sus hábitos activos no están programados para hoy."
          />
        )
      ) : (
        <ul className="flex flex-col gap-3">
          {dia.habitos.map((habito) => (
            <HabitoDelCompanero key={habito.habit_id} habito={habito} />
          ))}
        </ul>
      )}

      <TerminarPareja nombre={nombre} />
    </div>
  );
}
