"use client";

import { useState, useTransition } from "react";

import { Alert, Badge, Card } from "@/components/ui";
import { cambiarTema } from "@/lib/actions/premium";
import { TEMAS, type Premium, type TemaInterfaz } from "@/lib/types";

/**
 * La pantalla de premium.
 *
 * Enseña las dos listas, la de lo que incluye y la de lo que no, y la segunda con el mismo
 * peso visual que la primera. No es humildad: la promesa de que pagar no compra ventaja de
 * juego es lo único que sostiene que la liga signifique algo, y una promesa que hay que
 * buscar en los términos del servicio no la ha leído nadie.
 */
export function Premium({ datos }: { datos: Premium }) {
  const [error, setError] = useState<string | null>(null);
  const [pending, startTransition] = useTransition();

  function elegirTema(tema: TemaInterfaz) {
    setError(null);
    startTransition(async () => {
      const resultado = await cambiarTema(tema);
      if (resultado.error) setError(resultado.error);
    });
  }

  return (
    <div className="flex flex-col gap-6">
      {error ? <Alert tipo="error">{error}</Alert> : null}

      <EstadoSuscripcion datos={datos} />

      <section>
        <h2>Lo que incluye</h2>
        <ul className="mt-3 flex flex-col gap-3">
          {datos.beneficios.map((beneficio) => (
            <li key={beneficio.codigo}>
              <Card>
                <p className="font-medium">{beneficio.titulo}</p>
                <p className="text-texto-suave mt-1 max-w-prose text-sm">{beneficio.descripcion}</p>
              </Card>
            </li>
          ))}
        </ul>
      </section>

      {datos.premium ? (
        <section>
          <h2>El color de la aplicación</h2>
          <p className="text-texto-suave mt-1 max-w-prose text-sm">
            Cambia el color de marca. El naranja de la racha y el rojo del HP no se tocan: el HUD
            tiene que leerse igual en cualquier pantalla.
          </p>
          <div className="mt-3 flex flex-wrap gap-2">
            {datos.temas.map((tema) => (
              <button
                key={tema}
                type="button"
                disabled={pending}
                aria-pressed={tema === datos.tema}
                onClick={() => elegirTema(tema)}
                className={`rounded-pastilla flex items-center gap-2 border px-3 py-1.5 text-sm transition-colors disabled:opacity-50 ${
                  tema === datos.tema
                    ? "border-marca bg-marca-suave text-marca-fuerte font-medium"
                    : "border-borde text-texto-suave hover:text-texto"
                }`}
              >
                <span
                  aria-hidden="true"
                  data-tema={tema}
                  className="bg-marca border-borde size-3.5 rounded-full border"
                />
                {TEMAS[tema]}
              </button>
            ))}
          </div>
        </section>
      ) : null}

      <section>
        <h2>Lo que no incluye, y por qué</h2>
        <p className="text-texto-suave mt-1 max-w-prose text-sm">
          Premium no compra ventaja de juego. Ni XP, ni HP, ni racha, ni puesto en la liga. Estas
          son las cosas que nos han pedido y que no vamos a vender:
        </p>
        <dl className="mt-3 flex flex-col gap-3">
          {datos.no_incluido.map((rechazado) => (
            <div
              key={rechazado.titulo}
              className="border-borde rounded-caja border border-dashed px-4 py-3"
            >
              <dt className="text-sm font-medium">{rechazado.titulo}</dt>
              <dd className="text-texto-suave mt-1 max-w-prose text-sm">{rechazado.motivo}</dd>
            </div>
          ))}
        </dl>
      </section>
    </div>
  );
}

function EstadoSuscripcion({ datos }: { datos: Premium }) {
  const suscripcion = datos.suscripcion;

  if (!datos.premium) {
    return (
      <Card>
        <h2>Todavía no eres premium</h2>
        <p className="text-texto-suave mt-2 max-w-prose text-sm">
          {suscripcion && suscripcion.periodo_fin
            ? `Tu suscripción terminó el ${formatearFecha(suscripcion.periodo_fin)}. Tus datos siguen enteros: la analítica larga vuelve en cuanto vuelvas.`
            : "El juego entero —hábitos, evidencia, clan, liga, retos e insignias— es gratis y va a seguir siéndolo. Premium es lo de abajo."}
        </p>
      </Card>
    );
  }

  return (
    <Card>
      <div className="flex flex-wrap items-center gap-2">
        <h2>Eres premium</h2>
        <Badge tono="marca">{suscripcion?.plan === "anual" ? "Anual" : "Mensual"}</Badge>
        {suscripcion?.estado === "impagada" ? <Badge tono="aviso">Cobro pendiente</Badge> : null}
      </div>
      <p className="text-texto-suave mt-2 max-w-prose text-sm">{textoDelPeriodo(datos)}</p>
    </Card>
  );
}

function textoDelPeriodo(datos: Premium): string {
  const suscripcion = datos.suscripcion;
  if (!suscripcion?.periodo_fin) return "Gracias por sostener esto.";
  const fecha = formatearFecha(suscripcion.periodo_fin);

  if (suscripcion.estado === "impagada") {
    return `No hemos podido cobrar la renovación. Lo volveremos a intentar durante unos días y mientras tanto no pierdes nada: sigues siendo premium hasta el ${fecha}.`;
  }
  if (suscripcion.cancelar_al_final) {
    return `Has cancelado la renovación. Sigues siendo premium hasta el ${fecha}, y lo que has pagado no se pierde.`;
  }
  return `Se renueva el ${fecha}. Gracias por sostener esto.`;
}

function formatearFecha(iso: string): string {
  return new Date(iso).toLocaleDateString("es-ES", {
    day: "numeric",
    month: "long",
    year: "numeric",
  });
}
