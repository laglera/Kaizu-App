import type { Metadata } from "next";

import { Badge, ButtonLink, Card, EmptyState } from "@/components/ui";
import { getClasificacion, getTemporadaAnterior } from "@/lib/dal";
import { DIVISIONES, type Clasificacion, type Puesto } from "@/lib/types";

export const metadata: Metadata = { title: "Liga · Kaizu" };

export default async function LigaPage() {
  const [tabla, anterior] = await Promise.all([getClasificacion(), getTemporadaAnterior()]);

  const dias = (iso: string) =>
    new Date(iso).toLocaleDateString("es-ES", { day: "numeric", month: "long" });

  return (
    <div className="flex flex-col gap-6">
      <header>
        <h1>{DIVISIONES[tabla.division]}</h1>
        <p className="text-texto-suave mt-1 max-w-prose text-sm">
          Temporada {tabla.temporada} · del {dias(tabla.inicio)} al {dias(tabla.fin)}. Cuenta el XP
          de esta semana, no el total. No se gana nada más que el sitio en la tabla.
        </p>
      </header>

      {anterior?.movimiento && anterior.movimiento !== "sigue" ? (
        <Card>
          <p className="text-sm">
            La temporada {anterior.temporada} acabaste {anterior.posicion}º en{" "}
            {DIVISIONES[anterior.division]} y{" "}
            {anterior.movimiento === "sube" ? "subiste" : "bajaste"} de división.
          </p>
        </Card>
      ) : null}

      <div>
        <ButtonLink href="/retos" variante="secundario">
          Retar a alguien cara a cara
        </ButtonLink>
      </div>

      {tabla.puestos.length === 0 ? (
        <EmptyState
          titulo="Todavía no hay nadie compitiendo"
          descripcion="En cuanto alguien de tu división registre un hábito, la tabla se llenará."
        />
      ) : (
        <TablaDivision tabla={tabla} />
      )}
    </div>
  );
}

/**
 * La tabla, con las dos líneas de corte dibujadas.
 *
 * Sin ellas, la clasificación es una lista de nombres: lo que la convierte en una
 * competición es ver exactamente dónde está la frontera y a cuánto se está de ella.
 */
function TablaDivision({ tabla }: { tabla: Clasificacion }) {
  const total = tabla.puestos.length;
  const primeroQueBaja = tabla.bajan > 0 ? total - tabla.bajan + 1 : null;

  return (
    <ol className="flex flex-col gap-1">
      {tabla.puestos.map((puesto) => (
        <li key={puesto.usuario.id} className="flex flex-col gap-1">
          {tabla.suben > 0 && puesto.posicion === tabla.suben + 1 ? (
            <Corte texto={`Suben ${tabla.suben}`} />
          ) : null}
          {primeroQueBaja !== null && puesto.posicion === primeroQueBaja ? (
            <Corte texto={`Bajan ${tabla.bajan}`} tono="peligro" />
          ) : null}
          <Fila puesto={puesto} />
        </li>
      ))}
    </ol>
  );
}

function Corte({ texto, tono = "marca" }: { texto: string; tono?: "marca" | "peligro" }) {
  return (
    <div className="my-1 flex items-center gap-3">
      <span className={`text-xs ${tono === "peligro" ? "text-peligro" : "text-marca"}`}>
        {texto}
      </span>
      <span
        aria-hidden="true"
        className={`h-px flex-1 ${tono === "peligro" ? "bg-peligro/40" : "bg-marca/40"}`}
      />
    </div>
  );
}

function Fila({ puesto }: { puesto: Puesto }) {
  const nombre = puesto.usuario.display_name ?? puesto.usuario.username;

  return (
    <div
      className={`rounded-caja flex items-center gap-3 border px-4 py-2.5 ${
        puesto.soy_yo ? "border-marca bg-marca-suave" : "border-borde bg-superficie"
      }`}
    >
      <span className="text-texto-suave w-6 text-right font-mono text-sm">{puesto.posicion}</span>
      <span className="min-w-0 flex-1 truncate font-medium">{nombre}</span>
      {puesto.soy_yo ? <Badge tono="marca">Tú</Badge> : null}
      <span className="font-mono text-sm">{puesto.xp} XP</span>
    </div>
  );
}
