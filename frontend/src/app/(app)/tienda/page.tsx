import type { Metadata } from "next";

import { CancelarDescanso, ComprarArticulo, PedirDescanso } from "@/components/Cuenta";
import { Alert, Card, EmptyState } from "@/components/ui";
import { getDescanso, getTienda, getUsuario } from "@/lib/dal";

export const metadata: Metadata = { title: "Tienda y descanso · Kaizu" };

/**
 * Lo que el usuario gestiona sobre su propio juego: gastar monedas y programar descansos.
 *
 * Las dos cosas comparten pantalla porque las dos son "válvulas": una compra protección
 * para un fallo puntual, la otra planifica una ausencia. Separarlas en dos pantallas haría
 * que la segunda no la encontrase nadie hasta después de necesitarla.
 */
export default async function TiendaPage() {
  const [usuario, articulos, descanso] = await Promise.all([
    getUsuario(),
    getTienda(),
    getDescanso(),
  ]);

  // `null` significa 403: la cuenta está bloqueada por HP 0.
  if (articulos === null || descanso === null) {
    return (
      <div className="flex flex-col gap-6">
        <h1 className="text-2xl font-semibold tracking-tight">Tienda y descanso</h1>
        <Alert tipo="aviso">
          Con la cuenta bloqueada esto queda en pausa. Completa el día de hoy y vuelve.
        </Alert>
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-8">
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Tienda y descanso</h1>
          <p className="text-texto-suave mt-1 text-sm">
            Las monedas se ganan jugando y no se compran con dinero. Nunca se podrán comprar.
          </p>
        </div>
        <div className="text-right">
          <p className="text-texto-suave text-xs tracking-wide uppercase">Tienes</p>
          <p className="mt-0.5 font-mono text-lg">{usuario.coins.toLocaleString("es-ES")}</p>
        </div>
      </header>

      <section>
        <h2 className="font-medium">Tienda</h2>
        <ul className="mt-3 flex flex-col gap-3">
          {articulos.map((articulo) => (
            <li key={articulo.codigo}>
              <Card className="flex flex-wrap items-start justify-between gap-4">
                <div className="min-w-0">
                  <p className="font-medium">{articulo.nombre}</p>
                  <p className="text-texto-suave mt-1 text-sm">{articulo.descripcion}</p>
                  <p className="text-texto-suave mt-2 text-xs">
                    Tienes {articulo.en_posesion} de {articulo.maximo}
                  </p>
                </div>
                <ComprarArticulo articulo={articulo} />
              </Card>
            </li>
          ))}
        </ul>
      </section>

      <section>
        <h2 className="font-medium">Modo descanso</h2>
        <p className="text-texto-suave mt-1 text-sm">
          Días con la vida y la racha congeladas. Te quedan {descanso.disponibles} de{" "}
          {descanso.total_anual} al año, y se piden con un día de antelación: es lo que hace que sea
          planificar un viaje y no deshacer un día perdido.
        </p>

        <div className="mt-3">
          <PedirDescanso primerDia={descanso.primer_dia_solicitable} />
        </div>

        {descanso.periodos.length === 0 ? (
          <div className="mt-4">
            <EmptyState
              titulo="No tienes descansos programados"
              descripcion="Cuando sepas que vienen días imposibles, prográmalos y no contarán."
            />
          </div>
        ) : (
          <ul className="mt-4 flex flex-col gap-2">
            {descanso.periodos.map((periodo) => (
              <li key={periodo.id}>
                <Card className="flex flex-wrap items-center justify-between gap-3">
                  <p className="text-sm">
                    Del {formatear(periodo.desde)} al {formatear(periodo.hasta)} · {periodo.dias}{" "}
                    {periodo.dias === 1 ? "día" : "días"}
                  </p>
                  <CancelarSiProcede periodo={periodo} />
                </Card>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}

function formatear(iso: string) {
  return new Date(iso).toLocaleDateString("es-ES", { day: "numeric", month: "long" });
}

/** Un descanso que ya empezó no se cancela: esos días están gastados. */
function CancelarSiProcede({
  periodo,
}: {
  periodo: { id: number; desde: string; cancelado: boolean };
}) {
  const yaEmpezo = periodo.desde <= new Date().toISOString().slice(0, 10);
  if (periodo.cancelado) return <span className="text-texto-suave text-xs">Cancelado</span>;
  if (yaEmpezo) return <span className="text-texto-suave text-xs">En curso o pasado</span>;
  return <CancelarDescanso periodoId={periodo.id} />;
}
