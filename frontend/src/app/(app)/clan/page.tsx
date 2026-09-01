import type { Metadata } from "next";

import {
  DiaDeMiembroDelClan,
  FundarClan,
  GobiernoDelClan,
  Miembros,
  SalirDelClan,
} from "@/components/Clan";
import { InterruptorJurado } from "@/components/Jurado";
import { Tablon } from "@/components/Tablon";
import { ButtonLink, Card, EmptyState } from "@/components/ui";
import { getClan, getColaJurado, getDiaDelClan, getTablon, getUsuario } from "@/lib/dal";

export const metadata: Metadata = { title: "Clan · Kaizu" };

export default async function ClanPage() {
  const [{ clan }, usuario] = await Promise.all([getClan(), getUsuario()]);

  if (!clan) {
    return (
      <div className="flex flex-col gap-6">
        <header>
          <h1>Tu clan</h1>
          <p className="text-texto-suave mt-1 max-w-prose text-sm">
            De tres a seis personas que ven lo que hacen las demás. El compañero es una persona que
            te conoce; el clan es un grupo que te mira. Se entra solo por enlace.
          </p>
        </header>
        <FundarClan />
        <EmptyState
          titulo="Aún no estás en ningún clan"
          descripcion="Funda el tuyo y reparte el enlace, o pídele el suyo a quien ya tenga uno."
        />
      </div>
    );
  }

  // El día y la cola del jurado se piden solo cuando hay clan: sin él, `/clanes/dia`
  // responde 404 a propósito.
  const [dia, jurado, tablon] = await Promise.all([getDiaDelClan(), getColaJurado(), getTablon()]);

  return (
    <div className="flex flex-col gap-8">
      <header>
        <h1>{clan.nombre}</h1>
        <p className="text-texto-suave mt-1 max-w-prose text-sm">
          {clan.descripcion ? `${clan.descripcion} · ` : ""}
          {clan.num_miembros} de {clan.max_miembros} miembros
        </p>
      </header>

      <section className="flex flex-col gap-3">
        <h2>Quién está dentro</h2>
        <Miembros clan={clan} yoId={usuario.id} />
      </section>

      {/* El jurado no está en la navegación principal: se entra desde aquí, que es donde
          tiene contexto, y solo aparece cuando de verdad hay algo que votar. */}
      {jurado.activo && jurado.pendientes > 0 ? (
        <Card className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <p className="font-medium">
              {jurado.pendientes === 1
                ? "Una evidencia espera tu voto"
                : `${jurado.pendientes} evidencias esperan tu voto`}
            </p>
            <p className="text-texto-suave mt-0.5 text-sm">
              Si nadie vota en 48 horas, se dan por buenas.
            </p>
          </div>
          <ButtonLink href="/jurado">Ir al jurado</ButtonLink>
        </Card>
      ) : null}

      {clan.soy_lider ? <GobiernoDelClan clan={clan} /> : null}
      {clan.soy_lider ? <InterruptorJurado activo={clan.jurado_activo} /> : null}

      {tablon ? <Tablon mensajes={tablon.mensajes} /> : null}

      <section className="flex flex-col gap-3">
        <h2>El día de cada uno</h2>
        {dia && dia.miembros.length > 0 ? (
          <div className="flex flex-col gap-4">
            {dia.miembros.map((miembro) => (
              <DiaDeMiembroDelClan
                key={miembro.usuario.id}
                miembro={miembro}
                soyYo={miembro.usuario.id === usuario.id}
              />
            ))}
          </div>
        ) : (
          <Card>
            <p className="text-texto-suave text-sm">Hoy no hay nada que mirar todavía.</p>
          </Card>
        )}
      </section>

      <div className="flex flex-wrap items-center gap-4">
        <SalirDelClan soyLider={clan.soy_lider} />
        <ButtonLink href="/retos" variante="fantasma">
          Retar a alguien
        </ButtonLink>
      </div>
    </div>
  );
}
