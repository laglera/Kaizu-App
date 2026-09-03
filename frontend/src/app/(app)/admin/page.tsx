import type { Metadata } from "next";
import { redirect } from "next/navigation";

import { Conversion } from "@/components/Conversion";
import { DecidirEvidencia } from "@/components/Moderacion";
import { PropuestasAdmin } from "@/components/PropuestasAdmin";
import { Badge, Card, EmptyState } from "@/components/ui";
import { getColaModeracion, getConversion, getPropuestas, getUsuario } from "@/lib/dal";
import { MOTIVOS_REPORTE, MOTIVOS_REVISION } from "@/lib/types";

export const metadata: Metadata = { title: "Moderación · Kaizu" };

/**
 * Panel de moderación mínimo (DECISIONS.md §6.3).
 *
 * Lo justo para cerrar el camino entre "alguien ha subido algo que no debería" y que deje
 * de estar visible. El permiso se concede desde la base de datos, no desde aquí ni desde
 * ningún endpoint: `python -m app.db.grant_admin <email>`.
 */
export default async function AdminPage() {
  const usuario = await getUsuario();
  // La autorización de verdad la hace el backend en cada endpoint; esto evita enseñar una
  // pantalla vacía y un 403 a quien llega por la URL.
  if (!usuario.es_admin) redirect("/dashboard");

  const [cola, propuestas, conversion] = await Promise.all([
    getColaModeracion(),
    getPropuestas(),
    getConversion(),
  ]);

  return (
    <div className="flex flex-col gap-6">
      <header>
        <h1>Moderación</h1>
        <p className="text-texto-suave mt-1 max-w-prose text-sm">
          {cola.pendientes === 0
            ? "No hay nada pendiente."
            : `${cola.pendientes} pendientes, lo más antiguo primero.`}
        </p>
      </header>

      {cola.items.length === 0 ? (
        <EmptyState
          titulo="Cola vacía"
          descripcion="Aquí llega la evidencia reportada y la que el sistema marca por huella repetida."
        />
      ) : (
        <ul className="flex flex-col gap-4">
          {cola.items.map((item) => (
            <li key={item.log_id}>
              <Card className="flex flex-col gap-4">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <p className="font-medium">{item.habito}</p>
                      <Badge tono="aviso">{MOTIVOS_REVISION[item.motivo_revision]}</Badge>
                    </div>
                    <p className="text-texto-suave mt-1 text-sm">
                      @{item.usuario} · {item.fecha_local}
                    </p>
                  </div>
                </div>

                {/* El criterio de éxito es lo que hace la decisión posible: una foto de una
                    taza demuestra "desayunar sin pantallas" y no demuestra "correr 5 km". */}
                <p className="border-borde border-l-2 pl-3 text-sm">
                  <span className="text-texto-suave">Criterio: </span>
                  {item.criterio_exito}
                </p>

                {/* Lo que dijo el verificador, cuando dijo algo. Se enseña como una
                    opinión con su motivo y no como un veredicto: la decisión es de quien
                    lee esta pantalla, y una etiqueta sin explicación empuja a aceptarla
                    sin mirar la foto. */}
                {item.ia_veredicto === "dudosa" && item.ia_motivo ? (
                  <p className="border-hp/40 bg-aviso-suave rounded-caja border px-3 py-2 text-sm">
                    <span className="text-texto-suave">El verificador dice: </span>
                    {item.ia_motivo}
                  </p>
                ) : null}

                {item.evidencia_texto ? (
                  <blockquote className="border-borde border-l-2 pl-3 text-sm">
                    {item.evidencia_texto}
                  </blockquote>
                ) : null}

                {item.evidencia_url ? (
                  item.tipo_evidencia === "video" ? (
                    <video
                      controls
                      src={item.evidencia_url}
                      className="border-borde rounded-caja max-h-72 w-full border"
                    />
                  ) : (
                    // eslint-disable-next-line @next/next/no-img-element -- URL firmada.
                    <img
                      src={item.evidencia_url}
                      alt={`Evidencia de @${item.usuario}`}
                      className="border-borde rounded-caja max-h-72 w-full border object-contain"
                    />
                  )
                ) : null}

                {item.reportes.length > 0 ? (
                  <div>
                    <p className="text-texto-suave text-xs">Reportes</p>
                    <ul className="mt-1 flex flex-col gap-1 text-sm">
                      {item.reportes.map((reporte) => (
                        <li key={reporte.id}>
                          {MOTIVOS_REPORTE[reporte.motivo]}
                          {reporte.comentario ? `: ${reporte.comentario}` : ""}
                        </li>
                      ))}
                    </ul>
                  </div>
                ) : null}

                <DecidirEvidencia logId={item.log_id} usuario={item.usuario} />
              </Card>
            </li>
          ))}
        </ul>
      )}

      {/* Segunda cola y con otro criterio: esta decide si un hábito entra en el catálogo,
          no si un contenido puede seguir visible. Va debajo a propósito — la de arriba es
          la que tiene consecuencias legales y no puede quedar sepultada. */}
      <section className="mt-4">
        <h2>Propuestas de la comunidad</h2>
        <p className="text-texto-suave mt-1 max-w-prose text-sm">
          Ordenadas por votos. Los votos dicen qué mirar antes; entrar al catálogo lo decides tú.
        </p>
        <PropuestasAdmin propuestas={propuestas.abiertas} />
      </section>

      {/* Tercera sección y la única que no es una cola: aquí no hay nada que decidir hoy.
          Va la última a propósito — las dos de arriba tienen a alguien esperando. */}
      <section className="mt-4">
        <h2>Conversión a premium</h2>
        <p className="text-texto-suave mt-1 max-w-prose text-sm">
          Calculado contra la base de datos, no contra la analítica: estas cifras tienen que existir
          aunque PostHog esté apagado.
        </p>
        <div className="mt-3">
          <Conversion datos={conversion} />
        </div>
      </section>
    </div>
  );
}
