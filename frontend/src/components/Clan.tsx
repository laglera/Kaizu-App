"use client";

import { HandsClappingIcon } from "@phosphor-icons/react";
import { useActionState, useState, useTransition } from "react";

import { SubmitButton } from "@/components/forms/SubmitButton";
import { Badge, Button, Card, Field, Input, Textarea } from "@/components/ui";
import {
  alternarAplausoDeClan,
  crearClan,
  disolverClan,
  expulsarMiembro,
  rotarEnlace,
  salirDelClan,
  type EstadoClanAccion,
} from "@/lib/actions/clan";
import { cuandoEmpieza } from "@/lib/fechas";
import type { Clan, DiaDeMiembro, HabitoDelDia, MiembroClan } from "@/lib/types";

/** Enlace de invitación: se muestra una vez y se copia. */
function EnlaceCompartible({ enlace }: { enlace: string }) {
  const [copiado, setCopiado] = useState(false);

  return (
    <div className="flex flex-col gap-2">
      <code className="border-borde bg-superficie-hundida rounded-control overflow-x-auto border px-3 py-2 text-xs">
        {enlace}
      </code>
      <div className="flex items-center gap-3">
        <Button
          variante="secundario"
          onClick={async () => {
            try {
              await navigator.clipboard.writeText(enlace);
              setCopiado(true);
            } catch {
              // Sin permiso de portapapeles el enlace sigue visible y seleccionable a mano.
              setCopiado(false);
            }
          }}
        >
          {copiado ? "Copiado" : "Copiar enlace"}
        </Button>
        <p className="text-texto-suave text-xs">
          Quien lo abra entra en el clan mientras quede sitio.
        </p>
      </div>
    </div>
  );
}

/**
 * Fundar un clan.
 *
 * Devuelve el enlace en el mismo sitio donde se creó porque el código en claro solo
 * existe en esa respuesta: en la base de datos queda su SHA-256. Si se pierde, el líder
 * genera otro desde la pantalla del clan.
 */
export function FundarClan() {
  const [estado, accion, pendiente] = useActionState<EstadoClanAccion, FormData>(crearClan, {});

  if (estado.enlace) {
    return (
      <Card className="flex flex-col gap-4">
        <div>
          <h2>Clan fundado</h2>
          <p className="text-texto-suave mt-1 text-sm">
            Ya eres su primer miembro. Comparte el enlace con quien quieras dentro.
          </p>
        </div>
        <EnlaceCompartible enlace={estado.enlace} />
      </Card>
    );
  }

  return (
    <Card>
      <h2>Funda tu clan</h2>
      <p className="text-texto-suave mt-1 text-sm">
        De tres a seis personas que ven la evidencia de las demás. No hay buscador: se entra solo
        por el enlace que tú repartes.
      </p>
      <form action={accion} className="mt-4 flex flex-col gap-4">
        {estado.error ? <p className="text-peligro text-sm">{estado.error}</p> : null}
        <Field label="Nombre del clan" id="nombre">
          <Input id="nombre" name="nombre" required minLength={3} maxLength={40} />
        </Field>
        <Field label="Descripción (opcional)" id="descripcion">
          <Textarea id="descripcion" name="descripcion" rows={2} maxLength={280} />
        </Field>
        <SubmitButton pending={pendiente}>Fundar el clan</SubmitButton>
      </form>
    </Card>
  );
}

/** El panel del líder: enlace nuevo y disolver. */
export function GobiernoDelClan({ clan }: { clan: Clan }) {
  const [enlace, setEnlace] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [confirmando, setConfirmando] = useState(false);
  const [pendiente, startTransition] = useTransition();

  return (
    <Card className="flex flex-col gap-4">
      <div>
        <h2>Invitar</h2>
        <p className="text-texto-suave mt-1 text-sm">
          {clan.num_miembros >= clan.max_miembros
            ? `El clan está lleno: ${clan.max_miembros} de ${clan.max_miembros}.`
            : `Quedan ${clan.max_miembros - clan.num_miembros} sitios.`}{" "}
          Generar un enlace nuevo invalida el anterior, que es la forma de retirar uno que se te
          haya escapado.
        </p>
      </div>

      {enlace ? <EnlaceCompartible enlace={enlace} /> : null}

      <div className="flex flex-wrap items-center gap-3">
        <Button
          variante={enlace ? "secundario" : "primario"}
          disabled={pendiente}
          onClick={() =>
            startTransition(async () => {
              const resultado = await rotarEnlace();
              setError(resultado.error ?? null);
              setEnlace(resultado.enlace ?? null);
            })
          }
        >
          {enlace ? "Generar otro" : "Crear enlace de invitación"}
        </Button>

        {confirmando ? (
          <>
            <p className="text-sm">¿Disolver el clan? Todos sus miembros saldrán.</p>
            <Button
              variante="peligro"
              disabled={pendiente}
              onClick={() => startTransition(() => disolverClan().then(() => undefined))}
            >
              Sí, disolver
            </Button>
            <Button variante="fantasma" onClick={() => setConfirmando(false)}>
              No
            </Button>
          </>
        ) : (
          <Button variante="fantasma" onClick={() => setConfirmando(true)}>
            Disolver el clan
          </Button>
        )}
      </div>

      {error ? <p className="text-peligro text-sm">{error}</p> : null}
    </Card>
  );
}

/** La lista de miembros. El líder puede expulsar; nadie más ve ese botón. */
export function Miembros({ clan, yoId }: { clan: Clan; yoId: number }) {
  return (
    <ul className="flex flex-col gap-2">
      {clan.miembros.map((miembro) => (
        <FilaMiembro
          key={miembro.usuario.id}
          miembro={miembro}
          puedoExpulsar={clan.soy_lider && miembro.usuario.id !== yoId}
          soyYo={miembro.usuario.id === yoId}
        />
      ))}
    </ul>
  );
}

function FilaMiembro({
  miembro,
  puedoExpulsar,
  soyYo,
}: {
  miembro: MiembroClan;
  puedoExpulsar: boolean;
  soyYo: boolean;
}) {
  const [confirmando, setConfirmando] = useState(false);
  const [pendiente, startTransition] = useTransition();
  const nombre = miembro.usuario.display_name ?? miembro.usuario.username;

  return (
    <li className="bg-superficie border-borde rounded-caja flex flex-wrap items-center gap-3 border px-4 py-3">
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-2">
          <span className="font-medium">{nombre}</span>
          {miembro.rol === "lider" ? <Badge tono="marca">Lidera</Badge> : null}
          {soyYo ? <Badge>Tú</Badge> : null}
          {/* El distintivo de quien paga (Fase 5). Va aquí y no en el HUD ni en la
              clasificación de la liga: se le enseña a las cinco personas que te conocen,
              no a una tabla de rivales donde parecería un rango. */}
          {miembro.usuario.premium ? <Badge>Premium</Badge> : null}
        </div>
        <p className="text-texto-suave mt-0.5 text-xs">
          Nivel {miembro.usuario.nivel} · racha de {miembro.usuario.racha_actual} días
        </p>
      </div>

      {puedoExpulsar ? (
        confirmando ? (
          <div className="flex items-center gap-2">
            <Button
              variante="peligro"
              disabled={pendiente}
              onClick={() =>
                startTransition(() => expulsarMiembro(miembro.usuario.id).then(() => undefined))
              }
            >
              Expulsar a {nombre}
            </Button>
            <Button variante="fantasma" onClick={() => setConfirmando(false)}>
              No
            </Button>
          </div>
        ) : (
          <Button variante="fantasma" onClick={() => setConfirmando(true)}>
            Expulsar
          </Button>
        )
      ) : null}
    </li>
  );
}

export function SalirDelClan({ soyLider }: { soyLider: boolean }) {
  const [confirmando, setConfirmando] = useState(false);
  const [pendiente, startTransition] = useTransition();

  if (!confirmando) {
    return (
      <Button variante="fantasma" onClick={() => setConfirmando(true)}>
        Salir del clan
      </Button>
    );
  }

  return (
    <div className="flex flex-wrap items-center gap-3">
      <p className="text-sm">
        ¿Seguro? Dejarás de ver sus días y ellos el tuyo, al instante.
        {soyLider ? " El mando pasará a quien lleve más tiempo dentro." : ""}
      </p>
      <Button
        variante="peligro"
        disabled={pendiente}
        onClick={() => startTransition(() => salirDelClan().then(() => undefined))}
      >
        Sí, salir
      </Button>
      <Button variante="fantasma" onClick={() => setConfirmando(false)}>
        No
      </Button>
    </div>
  );
}

/** El día de un miembro: su marcador y sus hábitos con evidencia. */
export function DiaDeMiembroDelClan({ miembro, soyYo }: { miembro: DiaDeMiembro; soyYo: boolean }) {
  const nombre = miembro.usuario.display_name ?? miembro.usuario.username;
  const cumplidos = miembro.habitos.filter((h) => h.log !== null).length;
  const hp = Number(miembro.hp_actual);

  return (
    <section className="bg-superficie border-borde rounded-caja border p-5">
      <header className="flex flex-wrap items-baseline justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <h3>{soyYo ? "Tú" : nombre}</h3>
          <span className="text-texto-suave text-xs">
            nivel {miembro.nivel} · racha de {miembro.racha_actual}
          </span>
        </div>
        <p className="font-mono text-sm">
          {cumplidos}/{miembro.habitos.length}
        </p>
      </header>

      <div
        role="meter"
        aria-valuenow={hp}
        aria-valuemin={0}
        aria-valuemax={miembro.hp_max}
        aria-label={`Puntos de vida de ${nombre}`}
        className="border-borde rounded-pastilla mt-3 h-1.5 overflow-hidden border"
      >
        <div
          className="bg-hp rounded-pastilla h-full"
          style={{ width: `${Math.max(0, Math.min(100, (hp / miembro.hp_max) * 100))}%` }}
        />
      </div>

      {miembro.habitos.length === 0 ? (
        <p className="text-texto-suave mt-4 text-sm">{diaVacio(miembro, soyYo)}</p>
      ) : (
        <ul className="mt-4 flex flex-col gap-3">
          {miembro.habitos.map((habito) => (
            <HabitoDeMiembro key={habito.habit_id} habito={habito} propio={soyYo} />
          ))}
        </ul>
      )}
    </section>
  );
}

function HabitoDeMiembro({ habito, propio }: { habito: HabitoDelDia; propio: boolean }) {
  const log = habito.log;

  return (
    <li className="border-borde border-t pt-3 first:border-0 first:pt-0">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="font-medium">{habito.nombre}</p>
          <p className="text-texto-suave mt-0.5 text-sm">{habito.criterio_exito}</p>
        </div>
        {log ? (
          propio ? (
            <Badge tono="marca">Hecho</Badge>
          ) : (
            <AplausoDeClan log={log} />
          )
        ) : (
          <Badge>Pendiente</Badge>
        )}
      </div>
      {log ? <EvidenciaDelClan log={log} /> : null}
    </li>
  );
}

function AplausoDeClan({ log }: { log: NonNullable<HabitoDelDia["log"]> }) {
  const [pendiente, startTransition] = useTransition();
  return (
    <Button
      variante={log.he_aplaudido ? "primario" : "secundario"}
      disabled={pendiente}
      aria-pressed={log.he_aplaudido}
      onClick={() =>
        startTransition(() => alternarAplausoDeClan(log.id, log.he_aplaudido).then(() => undefined))
      }
    >
      <HandsClappingIcon
        aria-hidden="true"
        size={18}
        weight={log.he_aplaudido ? "fill" : "regular"}
      />
      <span>{log.aplausos}</span>
      <span className="sr-only">
        {log.he_aplaudido ? "Quitar tu aplauso" : "Aplaudir esta evidencia"}
      </span>
    </Button>
  );
}

function EvidenciaDelClan({ log }: { log: NonNullable<HabitoDelDia["log"]> }) {
  // Un hábito marcado sin prueba se dice, no se disimula: en el clan cambia lo que
  // significa ver el día de otro como cumplido (ADR-028).
  if (log.tipo_evidencia === "checkbox") {
    return (
      <p className="border-hp/40 bg-aviso-suave rounded-caja mt-3 border px-3 py-2 text-xs">
        Marcado sin prueba.
      </p>
    );
  }
  if (log.evidencia_texto) {
    return (
      <blockquote className="border-borde mt-3 border-l-2 pl-3 text-sm">
        {log.evidencia_texto}
      </blockquote>
    );
  }
  if (log.evidencia_purgada) {
    return <p className="text-texto-suave mt-3 text-xs">La imagen ya cumplió su retención.</p>;
  }
  if (!log.evidencia_url) return null;
  if (log.tipo_evidencia === "video") {
    return (
      <video
        controls
        src={log.evidencia_url}
        className="border-borde rounded-caja mt-3 max-h-56 w-full border"
      />
    );
  }
  return (
    // eslint-disable-next-line @next/next/no-img-element -- URL firmada de vida corta.
    <img
      src={log.evidencia_url}
      alt="Evidencia de alguien de tu clan"
      className="border-borde rounded-caja mt-3 max-h-56 w-full border object-contain"
    />
  );
}

/**
 * Por qué no hay nada que ver en el día de alguien. No es lo mismo no haber elegido
 * hábitos que haberlos elegido hoy —cuentan desde mañana— o tener el día libre, y el
 * primer día de quien acaba de entrar en el clan es justo cuando más se mira.
 */
function diaVacio(miembro: DiaDeMiembro, soyYo: boolean): string {
  if (miembro.habitos_activos === 0) {
    return soyYo ? "Todavía no has elegido tus hábitos." : "Todavía no ha elegido sus hábitos.";
  }
  if (miembro.empiezan_el) {
    const cuando = cuandoEmpieza(miembro.fecha, miembro.empiezan_el);
    return soyYo ? `Tus hábitos empiezan ${cuando}.` : `Sus hábitos empiezan ${cuando}.`;
  }
  return soyYo ? "Hoy no te toca ningún hábito." : "Hoy no le toca ningún hábito.";
}
