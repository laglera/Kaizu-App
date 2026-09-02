"use client";

import { useState, useTransition } from "react";

import { Alert, Badge, Button, Card, EmptyState } from "@/components/ui";
import {
  desconectarStrava,
  sincronizarStrava,
  urlDeAutorizacion,
} from "@/lib/actions/integraciones";
import { DEPORTES, type Integraciones } from "@/lib/types";

/**
 * La pantalla de conexiones.
 *
 * Enseña **todo lo importado**, no solo lo que acabó contando. Una actividad que no
 * generó registro se marca como tal: sin eso, "por qué mi carrera de ayer no cuenta" no
 * tiene respuesta y la verificación automática parece rota cuando en realidad está
 * haciendo lo que se le pidió.
 */
export function Conexiones({ datos }: { datos: Integraciones }) {
  const [mensaje, setMensaje] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pending, startTransition] = useTransition();

  function conectar() {
    setError(null);
    startTransition(async () => {
      const resultado = await urlDeAutorizacion();
      if (resultado.error) return setError(resultado.error);
      if (resultado.url) window.location.href = resultado.url;
    });
  }

  function ejecutar(accion: () => Promise<{ error?: string; mensaje?: string }>) {
    setError(null);
    setMensaje(null);
    startTransition(async () => {
      const resultado = await accion();
      if (resultado.error) setError(resultado.error);
      if (resultado.mensaje) setMensaje(resultado.mensaje);
    });
  }

  if (!datos.disponible && !datos.conexion) {
    return (
      <EmptyState
        titulo="Las conexiones no están configuradas"
        descripcion="Este servidor no tiene credenciales de Strava ni clave para cifrar los tokens, así que no hay nada que conectar todavía."
      />
    );
  }

  return (
    <div className="flex flex-col gap-6">
      {error ? <Alert tipo="error">{error}</Alert> : null}
      {mensaje ? <Alert tipo="exito">{mensaje}</Alert> : null}

      <Card>
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="flex items-center gap-2">
              <h2>Strava</h2>
              {datos.conexion ? (
                <Badge tono={datos.conexion.estado === "conectada" ? "marca" : "aviso"}>
                  {datos.conexion.estado === "conectada" ? "Conectado" : "Hay que reconectar"}
                </Badge>
              ) : null}
            </div>
            <p className="text-texto-suave mt-2 max-w-prose text-sm">
              {datos.conexion
                ? "Traemos tus actividades cada hora y damos por hechos los hábitos que hayas configurado. Solo guardamos deporte, duración y distancia: nunca el recorrido."
                : "Conéctalo y tus carreras darán por hecho tus hábitos de ejercicio sin foto. Solo guardamos deporte, duración y distancia: nunca el recorrido."}
            </p>
            {datos.conexion?.ultima_sync_en ? (
              <p className="text-texto-suave mt-2 text-xs">
                Última sincronización: {formatearInstante(datos.conexion.ultima_sync_en)}
              </p>
            ) : null}
          </div>

          <div className="flex shrink-0 gap-2">
            {datos.conexion ? (
              <>
                <Button disabled={pending} onClick={() => ejecutar(sincronizarStrava)}>
                  Sincronizar ahora
                </Button>
                <Button
                  variante="peligro"
                  disabled={pending}
                  onClick={() => ejecutar(desconectarStrava)}
                >
                  Desconectar
                </Button>
              </>
            ) : (
              <Button disabled={pending || !datos.disponible} onClick={conectar}>
                Conectar Strava
              </Button>
            )}
          </div>
        </div>
      </Card>

      <section>
        <h2>Lo que hemos traído</h2>
        <p className="text-texto-suave mt-1 max-w-prose text-sm">
          Las actividades de días ya cerrados se guardan pero no marcan nada: ese día ya contó.
        </p>

        {datos.actividades.length === 0 ? (
          <p className="text-texto-suave mt-3 text-sm">
            Aún no hay actividades. Aparecerán aquí en cuanto sincronicemos.
          </p>
        ) : (
          <ul className="mt-3 flex flex-col gap-2">
            {datos.actividades.map((actividad) => (
              <li
                key={actividad.id}
                className="bg-superficie border-borde rounded-caja flex flex-wrap items-center justify-between gap-3 border px-4 py-3 text-sm"
              >
                <div className="min-w-0">
                  <p className="truncate">{actividad.nombre}</p>
                  <p className="text-texto-suave text-xs">
                    {DEPORTES[actividad.deporte] ?? actividad.deporte} ·{" "}
                    {Math.round(Number(actividad.duracion_minutos))} min
                    {actividad.distancia_km ? ` · ${Number(actividad.distancia_km)} km` : ""} ·{" "}
                    {formatearFecha(actividad.fecha_local)}
                  </p>
                </div>
                {actividad.habit_log_id ? (
                  <Badge tono="marca">Ha marcado un hábito</Badge>
                ) : (
                  <Badge>No ha marcado nada</Badge>
                )}
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}

function formatearFecha(iso: string): string {
  return new Date(iso).toLocaleDateString("es-ES", { day: "numeric", month: "long" });
}

function formatearInstante(iso: string): string {
  return new Date(iso).toLocaleString("es-ES", {
    day: "numeric",
    month: "long",
    hour: "2-digit",
    minute: "2-digit",
  });
}
