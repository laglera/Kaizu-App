import type { Metadata } from "next";

import { Hud } from "@/components/Hud";
import { Alert, Badge, ButtonLink, Card, EmptyState } from "@/components/ui";
import { publicApi } from "@/lib/api";
import { getHabitos, getResumenHabitos, getUsuario } from "@/lib/dal";
import { DIAS, type Habit } from "@/lib/types";

export const metadata: Metadata = { title: "Panel · Kaizu" };

export default async function DashboardPage() {
  const [usuario, habitos, resumen, reglas] = await Promise.all([
    getUsuario(),
    getHabitos(),
    getResumenHabitos(),
    publicApi.gameRules().catch(() => null),
  ]);

  const activos = habitos.filter((h) => h.activo);
  const hoy = (new Date().getDay() + 6) % 7; // JS empieza en domingo; aquí el lunes es 0.
  const paraHoy = activos.filter((h) => h.dias_programados.includes(hoy));

  return (
    <div className="flex flex-col gap-8">
      <header>
        <h1 className="text-2xl font-semibold tracking-tight">
          Hola, {usuario.display_name ?? usuario.username}
        </h1>
        <p className="text-texto-suave mt-1 text-sm">
          Aquí verás tu día. El registro de evidencia y el marcador llegan en la próxima fase.
        </p>
      </header>

      <Hud usuario={usuario} reglas={reglas} />

      {!usuario.email_verificado ? (
        <Alert tipo="aviso">
          Tu correo aún no está confirmado. Puedes seguir usando Kaizu, pero para subir evidencia
          hará falta confirmarlo. Reenvía el enlace desde tu perfil.
        </Alert>
      ) : null}

      {!resumen.cumple_minimo ? (
        <Alert tipo="aviso">
          Tienes {resumen.activos} de los {resumen.minimo} hábitos que recomendamos para empezar.
          Cuantos más elijas, más completo será tu día — y fallar uno pesa lo mismo tengas 3 o 5.
        </Alert>
      ) : null}

      <section>
        <div className="flex items-baseline justify-between">
          <h2 className="font-medium">Hoy toca</h2>
          <span className="text-texto-suave text-sm">
            {paraHoy.length} de {activos.length} hábitos activos
          </span>
        </div>

        {paraHoy.length === 0 ? (
          <div className="mt-4">
            <EmptyState
              titulo={activos.length === 0 ? "Todavía no tienes hábitos" : "Hoy no toca ninguno"}
              descripcion={
                activos.length === 0
                  ? "Elige entre 3 y 5 hábitos para empezar. Pueden ser del catálogo o tuyos."
                  : "Ninguno de tus hábitos activos está programado para hoy. Descansa."
              }
            >
              {activos.length === 0 ? (
                <ButtonLink href="/habitos/elegir">Elegir hábitos</ButtonLink>
              ) : null}
            </EmptyState>
          </div>
        ) : (
          <ul className="mt-4 flex flex-col gap-3">
            {paraHoy.map((habit) => (
              <HabitoDeHoy key={habit.id} habit={habit} />
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}

function HabitoDeHoy({ habit }: { habit: Habit }) {
  const todosLosDias = habit.dias_programados.length === 7;
  // Un hábito recién añadido está en la lista pero todavía no cuenta: los cambios entran
  // en vigor mañana (DECISIONS.md §2.4). Decirlo aquí evita que el usuario crea que ya
  // está sumando y se lleve la sorpresa en el primer cierre de día.
  const empiezaManana =
    habit.activo_desde !== null && habit.activo_desde > new Date().toISOString().slice(0, 10);

  return (
    <li>
      <Card className="flex items-center justify-between gap-4">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <p className="font-medium">{habit.nombre}</p>
            {empiezaManana ? <Badge tono="aviso">Empieza mañana</Badge> : null}
          </div>
          <p className="text-texto-suave mt-0.5 text-sm">{habit.criterio_exito}</p>
        </div>
        <span className="text-texto-suave shrink-0 text-xs">
          {todosLosDias ? "Todos los días" : habit.dias_programados.map((d) => DIAS[d]).join(" · ")}
        </span>
      </Card>
    </li>
  );
}
