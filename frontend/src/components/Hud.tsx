import Link from "next/link";

import { Card } from "@/components/ui";
import type { GameRules, ProgresoNivel, UserMe } from "@/lib/types";

/**
 * Barra de estado del juego, presente en todas las pantallas con sesión.
 *
 * Cuatro cifras y dos barras. La tentación es enseñar más —XP del día, hábitos
 * cumplidos, posición—, y es justo lo que convierte un HUD en un salpicadero que nadie
 * lee. Lo que está aquí es lo que cambia el comportamiento: cuánta vida queda, cuánto
 * falta para el siguiente nivel, cuántos días llevas y qué puedes gastar.
 *
 * Las barras llevan `role="meter"` con sus valores: para quien navega con lector de
 * pantalla, un `div` con un ancho en porcentaje no dice absolutamente nada.
 */
export function Hud({
  usuario,
  reglas,
  progreso,
}: {
  usuario: UserMe;
  reglas: GameRules | null;
  progreso: ProgresoNivel | null;
}) {
  const hp = Number(usuario.hp_actual);
  const hpMax = usuario.hp_max;
  const hpBajo = hp > 0 && hp <= (reglas?.hp_low_threshold ?? 30);
  const liga =
    progreso?.liga ??
    reglas?.leagues.find((l) => usuario.nivel >= l.from_level && usuario.nivel <= l.to_level)?.name;

  return (
    <Card className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center gap-x-8 gap-y-4">
        <Metrica etiqueta="Nivel" valor={String(usuario.nivel)} nota={liga} />

        <div className="min-w-40 flex-1">
          <div className="flex items-baseline justify-between text-sm">
            <span className="text-texto-suave">Vida</span>
            <span className={`font-mono ${hp === 0 ? "text-peligro" : ""}`}>
              {hp}/{hpMax}
            </span>
          </div>
          <Barra
            valor={hp}
            maximo={hpMax}
            etiqueta="Puntos de vida"
            className={hp === 0 ? "bg-peligro" : hpBajo ? "bg-racha" : "bg-hp"}
          />
        </div>

        <Metrica
          etiqueta="Racha"
          valor={`${usuario.racha_actual}`}
          nota={usuario.racha_actual === 1 ? "día" : "días"}
        />
        <Metrica
          etiqueta="Monedas"
          valor={usuario.coins.toLocaleString("es-ES")}
          nota={usuario.escudos_racha > 0 ? `${usuario.escudos_racha} escudo(s)` : undefined}
        />
      </div>

      {progreso && progreso.xp_para_siguiente > 0 ? (
        <div>
          <div className="flex items-baseline justify-between text-xs">
            <span className="text-texto-suave">
              Nivel {progreso.nivel} → {progreso.nivel + 1}
            </span>
            <span className="text-texto-suave font-mono">
              {progreso.xp_del_nivel}/{progreso.xp_para_siguiente} XP
            </span>
          </div>
          <Barra
            valor={progreso.xp_del_nivel}
            maximo={progreso.xp_para_siguiente}
            etiqueta="Progreso al siguiente nivel"
            className="bg-xp"
          />
        </div>
      ) : null}

      {hp === 0 ? (
        <p className="border-peligro/40 bg-peligro-suave text-peligro rounded-lg border px-3 py-2 text-sm">
          Tu cuenta está bloqueada.{" "}
          <Link href="/bloqueado" className="underline">
            Así se recupera
          </Link>
          .
        </p>
      ) : null}
    </Card>
  );
}

function Barra({
  valor,
  maximo,
  etiqueta,
  className,
}: {
  valor: number;
  maximo: number;
  etiqueta: string;
  className: string;
}) {
  const porcentaje = maximo > 0 ? Math.max(0, Math.min(100, (valor / maximo) * 100)) : 0;
  return (
    <div
      role="meter"
      aria-valuenow={valor}
      aria-valuemin={0}
      aria-valuemax={maximo}
      aria-label={etiqueta}
      className="border-borde mt-1.5 h-2 overflow-hidden rounded-full border"
    >
      <div
        className={`h-full rounded-full transition-[width] ${className}`}
        style={{ width: `${porcentaje}%` }}
      />
    </div>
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
