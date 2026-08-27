import { Card } from "@/components/ui";
import type { GameRules, UserMe } from "@/lib/types";

/**
 * Barra de estado del juego.
 *
 * En Fase 1 los valores no se mueven —nadie gana XP ni pierde HP hasta que el loop
 * diario llegue en Fase 2—, pero el HUD se construye ya porque es la pieza que tiene que
 * estar siempre presente en la interfaz, y montarla después obligaría a rehacer el
 * espacio de todas las pantallas.
 */
export function Hud({ usuario, reglas }: { usuario: UserMe; reglas: GameRules | null }) {
  const hp = Number(usuario.hp_actual);
  const hpMax = usuario.hp_max;
  const liga = reglas?.leagues.find(
    (l) => usuario.nivel >= l.from_level && usuario.nivel <= l.to_level,
  );

  return (
    <Card className="flex flex-wrap items-center gap-x-8 gap-y-4">
      <Metrica etiqueta="Nivel" valor={String(usuario.nivel)} nota={liga?.name} />

      <div className="min-w-40 flex-1">
        <div className="flex items-baseline justify-between text-sm">
          <span className="text-texto-suave">Vida</span>
          <span className="font-mono">
            {hp}/{hpMax}
          </span>
        </div>
        <div
          role="meter"
          aria-valuenow={hp}
          aria-valuemin={0}
          aria-valuemax={hpMax}
          aria-label="Puntos de vida"
          className="border-borde mt-1.5 h-2 overflow-hidden rounded-full border"
        >
          <div
            className="bg-hp h-full rounded-full transition-[width]"
            style={{ width: `${Math.max(0, Math.min(100, (hp / hpMax) * 100))}%` }}
          />
        </div>
      </div>

      <Metrica etiqueta="Racha" valor={`${usuario.racha_actual} días`} />
      <Metrica etiqueta="XP" valor={usuario.xp_total.toLocaleString("es-ES")} />
      <Metrica etiqueta="Monedas" valor={usuario.coins.toLocaleString("es-ES")} />
    </Card>
  );
}

function Metrica({ etiqueta, valor, nota }: { etiqueta: string; valor: string; nota?: string }) {
  return (
    <div>
      <p className="text-texto-suave text-xs tracking-wide uppercase">{etiqueta}</p>
      <p className="mt-0.5 font-mono text-lg">{valor}</p>
      {nota ? <p className="text-texto-suave text-xs">{nota}</p> : null}
    </div>
  );
}
