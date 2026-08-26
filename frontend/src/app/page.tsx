import { connection } from "next/server";

import { StatusCard } from "@/components/StatusCard";
import { API_URL, api, type GameRules, type Health } from "@/lib/api";

/**
 * Pantalla de diagnóstico de la Fase 0.
 *
 * No es la portada del producto: comprueba de un vistazo que el frontend habla con el
 * backend y que el backend sirve las reglas de juego que vienen de la base de datos y la
 * configuración. Se sustituye por el dashboard real en la Fase 1.
 */
export default async function Home() {
  // Sin esto la página se prerenderiza en el build y congelaría el estado del backend
  // en el momento de compilar, que es exactamente lo contrario de un diagnóstico.
  await connection();

  const [health, rules] = await Promise.all([
    api.health().catch(() => null),
    api.gameRules().catch(() => null),
  ]);

  return (
    <main className="mx-auto flex w-full max-w-3xl flex-1 flex-col gap-10 px-6 py-16">
      <header>
        <h1 className="text-4xl font-semibold tracking-tight">Kaizu</h1>
        <p className="mt-2 text-base opacity-70">
          Hábitos con evidencia real, progresión y compañía. Fase 0: infraestructura en pie.
        </p>
      </header>

      <section className="grid gap-4 sm:grid-cols-2">
        <StatusCard
          label="Frontend"
          value="Next.js + TypeScript + Tailwind"
          detail="Renderizado en servidor"
          ok
        />
        <StatusCard
          label="Backend"
          value={health ? `${health.app} · ${health.env}` : "sin respuesta"}
          detail={health ? API_URL : `No responde en ${API_URL}`}
          ok={Boolean(health)}
        />
      </section>

      {rules ? <Rules rules={rules} /> : <Offline health={health} />}

      <footer className="mt-auto text-sm opacity-50">
        Las reglas se sirven desde el backend: recalibrar el balance no exige desplegar el frontend.
      </footer>
    </main>
  );
}

function Rules({ rules }: { rules: GameRules }) {
  const items = [
    ["HP máximo", `${rules.hp_max}`],
    ["Día fallado", `−${rules.damage_full_fail_day} HP`],
    ["Día cumplido", `+${rules.heal_full_success_day} HP`],
    ["XP por hábito", `${rules.xp_per_habit}`],
    ["Hábitos activos", `${rules.min_active_habits}–${rules.max_active_habits}`],
    ["Cooldown de cambio", `${rules.habit_change_cooldown_days} días`],
  ] as const;

  return (
    <section>
      <h2 className="text-sm font-medium tracking-wide uppercase opacity-60">
        Reglas servidas por la API
      </h2>
      <dl className="mt-4 grid gap-x-8 gap-y-3 sm:grid-cols-2">
        {items.map(([label, value]) => (
          <div
            key={label}
            className="flex justify-between border-b border-black/5 pb-2 dark:border-white/10"
          >
            <dt className="opacity-70">{label}</dt>
            <dd className="font-mono">{value}</dd>
          </div>
        ))}
      </dl>
      <p className="mt-4 text-sm opacity-60">
        Ligas: {rules.leagues.map((l) => `${l.name} (${l.from_level}–${l.to_level})`).join(" · ")}
      </p>
    </section>
  );
}

function Offline({ health }: { health: Health | null }) {
  return (
    <section className="rounded-xl border border-amber-500/40 bg-amber-500/5 p-5 text-sm">
      <p className="font-medium">La API no está sirviendo las reglas del juego.</p>
      <p className="mt-2 opacity-80">
        {health
          ? "El backend responde pero /api/v1/meta/game-rules ha fallado."
          : "Levanta la pila con `docker compose up` o arranca el backend con `make api`."}
      </p>
    </section>
  );
}
