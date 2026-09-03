"use client";

import { useState, useTransition } from "react";

import { Alert, Badge, Button, Card } from "@/components/ui";
import { abrirCheckout, abrirPortal, cambiarRenovacion, cambiarTema } from "@/lib/actions/premium";
import {
  TEMAS,
  type Factura,
  type PlanPremium,
  type Precio,
  type Premium,
  type TemaInterfaz,
} from "@/lib/types";

/**
 * La pantalla de premium.
 *
 * Enseña las dos listas, la de lo que incluye y la de lo que no, y la segunda con el mismo
 * peso visual que la primera. No es humildad: la promesa de que pagar no compra ventaja de
 * juego es lo único que sostiene que la liga signifique algo, y una promesa que hay que
 * buscar en los términos del servicio no la ha leído nadie.
 */
export function Premium({
  datos,
  facturas,
  pago,
}: {
  datos: Premium;
  facturas: Factura[];
  pago?: string;
}) {
  const [error, setError] = useState<string | null>(null);
  const [mensaje, setMensaje] = useState<string | null>(null);
  const [pending, startTransition] = useTransition();

  function elegirTema(tema: TemaInterfaz) {
    setError(null);
    startTransition(async () => {
      const resultado = await cambiarTema(tema);
      if (resultado.error) setError(resultado.error);
    });
  }

  function renovar(quiere: boolean) {
    setError(null);
    setMensaje(null);
    startTransition(async () => {
      const resultado = await cambiarRenovacion(quiere);
      if (resultado.error) setError(resultado.error);
      if (resultado.mensaje) setMensaje(resultado.mensaje);
    });
  }

  /** Las dos acciones que terminan en Stripe: darse de alta y gestionar lo que ya hay. */
  function irA(accion: () => Promise<{ error?: string; url?: string }>) {
    setError(null);
    startTransition(async () => {
      const resultado = await accion();
      if (resultado.error) return setError(resultado.error);
      if (resultado.url) window.location.href = resultado.url;
    });
  }

  return (
    <div className="flex flex-col gap-6">
      {error ? <Alert tipo="error">{error}</Alert> : null}
      {mensaje ? <Alert tipo="exito">{mensaje}</Alert> : null}
      {pago === "ok" && !datos.premium ? (
        <Alert tipo="info">
          Estamos confirmando tu pago con la pasarela. Suele tardar unos segundos: recarga esta
          página en un momento y aparecerá aquí.
        </Alert>
      ) : null}
      {pago === "cancelado" ? (
        <Alert tipo="info">No se ha cobrado nada. Puedes volver cuando quieras.</Alert>
      ) : null}

      <EstadoSuscripcion datos={datos} pending={pending} irA={irA} />

      {datos.premium && datos.disponible ? (
        <Gestion datos={datos} facturas={facturas} pending={pending} irA={irA} renovar={renovar} />
      ) : null}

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

function EstadoSuscripcion({
  datos,
  pending,
  irA,
}: {
  datos: Premium;
  pending: boolean;
  irA: (accion: () => Promise<{ error?: string; url?: string }>) => void;
}) {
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

        {datos.disponible ? (
          <div className="mt-4 flex flex-wrap gap-2">
            {(["mensual", "anual"] as PlanPremium[]).map((plan) => (
              <Button
                key={plan}
                variante={plan === "anual" ? "primario" : "secundario"}
                disabled={pending}
                onClick={() => irA(() => abrirCheckout(plan))}
              >
                {plan === "anual" ? "Anual" : "Mensual"}
                {precioDe(datos.precios, plan) ? ` · ${precioDe(datos.precios, plan)}` : ""}
              </Button>
            ))}
          </div>
        ) : (
          <p className="text-texto-suave mt-4 text-sm">
            Este servidor no tiene la pasarela de pago configurada, así que de momento no hay nada
            que contratar.
          </p>
        )}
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

      {datos.disponible ? (
        <Button
          variante="secundario"
          className="mt-4"
          disabled={pending}
          onClick={() => irA(abrirPortal)}
        >
          Gestionar la suscripción
        </Button>
      ) : null}
    </Card>
  );
}

/**
 * La gestión de la suscripción: renovación, plan, tarjeta y facturas.
 *
 * La cancelación vive aquí y no detrás de un enlace al portal de Stripe porque darse de
 * baja tiene que costar lo mismo que darse de alta. Lo que sí va al portal es cambiar de
 * plan y la tarjeta: llevan prorrateos e impuestos detrás, y equivocarse en eso cuesta
 * dinero de otra gente.
 */
function Gestion({
  datos,
  facturas,
  pending,
  irA,
  renovar,
}: {
  datos: Premium;
  facturas: Factura[];
  pending: boolean;
  irA: (accion: () => Promise<{ error?: string; url?: string }>) => void;
  renovar: (quiere: boolean) => void;
}) {
  const cancelada = datos.suscripcion?.cancelar_al_final ?? false;

  return (
    <section>
      <h2>Tu suscripción</h2>

      <Card className="mt-3">
        <p className="font-medium">Renovación automática</p>
        <p className="text-texto-suave mt-1 max-w-prose text-sm">
          {cancelada
            ? "Está apagada. Al terminar el periodo que ya has pagado, tu cuenta vuelve a ser gratuita y no pierdes ningún dato."
            : "Está encendida. Puedes apagarla ahora mismo y seguir usando premium hasta el final del periodo que ya has pagado."}
        </p>
        <Button
          variante={cancelada ? "primario" : "peligro"}
          className="mt-3"
          disabled={pending}
          onClick={() => renovar(cancelada)}
        >
          {cancelada ? "Volver a renovar" : "Cancelar la renovación"}
        </Button>
      </Card>

      <Card className="mt-3">
        <p className="font-medium">Plan, tarjeta y datos de facturación</p>
        <p className="text-texto-suave mt-1 max-w-prose text-sm">
          Se gestionan en el portal de Stripe. Lo aloja el proveedor del pago a propósito: ningún
          dato de tu tarjeta pasa nunca por Kaizu.
        </p>
        <Button
          variante="secundario"
          className="mt-3"
          disabled={pending}
          onClick={() => irA(abrirPortal)}
        >
          Abrir el portal de pago
        </Button>
      </Card>

      <Card className="mt-3">
        <p className="font-medium">Lo que te hemos cobrado</p>
        {facturas.length === 0 ? (
          <p className="text-texto-suave mt-1 text-sm">
            Todavía no hay ninguna factura. Aparecerán aquí después del primer cobro.
          </p>
        ) : (
          <ul className="mt-3 flex flex-col gap-2">
            {facturas.map((factura) => (
              <li
                key={factura.id}
                className="border-borde flex flex-wrap items-center justify-between gap-3 border-b pb-2 text-sm last:border-0 last:pb-0"
              >
                <span>{formatearFecha(factura.fecha)}</span>
                <span className="flex items-center gap-3">
                  <span className="tabular-nums">
                    {formatearImporte(factura.importe_centimos, factura.moneda)}
                  </span>
                  {factura.pagada ? <Badge tono="marca">Pagada</Badge> : <Badge>Pendiente</Badge>}
                  {factura.url ? (
                    <a className="text-marca underline" href={factura.url}>
                      Ver
                    </a>
                  ) : null}
                </span>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </section>
  );
}

/**
 * El precio, formateado. Puede no estar: si Stripe no contesta, la pantalla enseña la
 * oferta sin la cifra y el botón sigue llevando a Checkout, donde el precio aparece de
 * todas formas. Romper la página entera por no poder pintar "3 €" sería peor.
 */
function precioDe(precios: Precio[], plan: PlanPremium): string | null {
  const precio = precios.find((p) => p.plan === plan);
  if (!precio) return null;
  return formatearImporte(precio.importe_centimos, precio.moneda);
}

function formatearImporte(centimos: number, moneda: string): string {
  return new Intl.NumberFormat("es-ES", { style: "currency", currency: moneda }).format(
    centimos / 100,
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
