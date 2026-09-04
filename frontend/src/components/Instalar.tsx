"use client";

import { useEffect, useState } from "react";

import { Button, Card } from "@/components/ui";

/**
 * El evento con el que Chrome ofrece instalar la aplicación. No está en las definiciones
 * del DOM porque no es un estándar: Safari no lo implementa y Firefox tampoco.
 */
interface EventoDeInstalacion extends Event {
  prompt: () => Promise<void>;
  userChoice: Promise<{ outcome: "accepted" | "dismissed" }>;
}

type Situacion = "cargando" | "instalada" | "con-boton" | "a-mano";

/**
 * Instalar Kaizu en la pantalla de inicio (Fase 6).
 *
 * No es un adorno de PWA. **En iPhone las notificaciones push solo existen si la
 * aplicación está instalada**: sin esto, el botón de activar avisos del bloque de al lado
 * dice "este navegador no admite avisos" y no hay forma de saber que la solución es añadir
 * la app a la pantalla de inicio ([ADR-033](../../../ARCHITECTURE.md)).
 *
 * Tres situaciones, y las tres se enseñan distinto:
 *
 * - **Ya instalada**: no se enseña nada. Ofrecer instalar dentro de la propia aplicación
 *   instalada es la señal más clara de que el producto no sabe dónde está.
 * - **Con botón**: Chrome y Edge avisan con `beforeinstallprompt` y dejan abrir el diálogo
 *   del sistema. Solo se puede abrir desde un gesto de la persona, así que el evento se
 *   guarda y se usa al pulsar.
 * - **A mano**: Safari no tiene ese evento y no lo va a tener. Quedan las instrucciones,
 *   que es lo que hay, y por eso están escritas con el nombre exacto de cada opción del
 *   menú en vez de un "búscalo en tu navegador".
 */
export function InstalarApp() {
  const [situacion, setSituacion] = useState<Situacion>("cargando");
  const [evento, setEvento] = useState<EventoDeInstalacion | null>(null);
  const [esIOS, setEsIOS] = useState(false);

  useEffect(() => {
    let montado = true;

    // La detección se resuelve fuera del cuerpo del efecto, como en `Avisos.tsx` y por el
    // mismo motivo: leer `matchMedia` y el agente de usuario en el propio efecto encadena
    // un render extra nada más montar, y el linter de React lo rechaza con razón. En el
    // servidor no hay ninguna de las dos cosas, así que esto no puede ser el estado
    // inicial: el HTML tiene que salir igual del servidor que del primer render.
    void Promise.resolve().then(() => {
      if (!montado) return;
      setEsIOS(detectarIOS());
      setSituacion(estaInstalada() ? "instalada" : "a-mano");
    });

    // El evento puede haberse disparado antes de que este componente exista —Chrome lo
    // lanza al terminar de cargar la página—, y en ese caso no hay forma de recuperarlo.
    // Por eso el estado de partida son las instrucciones y el botón es la mejora: al
    // revés, quien llegue tarde se quedaría sin ninguna de las dos cosas.
    const alPoderInstalar = (e: Event) => {
      e.preventDefault();
      setEvento(e as EventoDeInstalacion);
      setSituacion("con-boton");
    };
    const alInstalar = () => setSituacion("instalada");

    window.addEventListener("beforeinstallprompt", alPoderInstalar);
    window.addEventListener("appinstalled", alInstalar);
    return () => {
      montado = false;
      window.removeEventListener("beforeinstallprompt", alPoderInstalar);
      window.removeEventListener("appinstalled", alInstalar);
    };
  }, []);

  if (situacion === "cargando" || situacion === "instalada") return null;

  return (
    <Card className="flex flex-col gap-3">
      <div>
        <h2>Kaizu en la pantalla de inicio</h2>
        <p className="text-texto-suave mt-1 text-sm">
          Se abre como una app, a pantalla completa y sin barra de direcciones.{" "}
          {esIOS ? (
            <strong className="font-medium">
              En iPhone y iPad es además la única forma de recibir los avisos: Safari no los entrega
              desde una pestaña.
            </strong>
          ) : (
            "No ocupa casi nada: es esta misma web, no una descarga."
          )}
        </p>
      </div>

      {situacion === "con-boton" && evento ? (
        <div>
          <Button
            onClick={async () => {
              await evento.prompt();
              const { outcome } = await evento.userChoice;
              // El evento no se puede reutilizar: el navegador lo vuelve a lanzar si la
              // persona cambia de idea más adelante.
              setEvento(null);
              setSituacion(outcome === "accepted" ? "instalada" : "a-mano");
            }}
          >
            Añadir a la pantalla de inicio
          </Button>
        </div>
      ) : (
        <ol className="text-texto-suave list-decimal space-y-1 pl-5 text-sm">
          {esIOS ? (
            <>
              <li>
                Abre el menú <strong className="text-texto font-medium">Compartir</strong> (el
                cuadrado con la flecha hacia arriba).
              </li>
              <li>
                Elige{" "}
                <strong className="text-texto font-medium">Añadir a pantalla de inicio</strong>.
              </li>
              <li>Confirma con Añadir. Kaizu aparece con el resto de tus apps.</li>
            </>
          ) : (
            <>
              <li>Abre el menú del navegador.</li>
              <li>
                Elige <strong className="text-texto font-medium">Instalar aplicación</strong> o{" "}
                <strong className="text-texto font-medium">Añadir a la pantalla de inicio</strong>,
                según el navegador.
              </li>
              <li>Confirma. Kaizu aparece con el resto de tus apps.</li>
            </>
          )}
        </ol>
      )}
    </Card>
  );
}

/**
 * Si ya se está ejecutando instalada.
 *
 * `display-mode: standalone` es lo que responde cualquier navegador moderno.
 * `navigator.standalone` es la propiedad que Safari lleva desde antes de que existiera esa
 * consulta y sigue siendo la única fiable en iOS; no está en las definiciones del DOM.
 */
function estaInstalada(): boolean {
  if (window.matchMedia("(display-mode: standalone)").matches) return true;
  return (navigator as Navigator & { standalone?: boolean }).standalone === true;
}

/**
 * iPhone o iPad, que son los que no tienen botón y sí dependen de instalar para el push.
 *
 * El iPad se declara como Mac desde iPadOS 13, así que el agente de usuario no basta: se
 * distingue por tener pantalla táctil, que ningún Mac tiene.
 */
function detectarIOS(): boolean {
  const agente = navigator.userAgent;
  if (/iphone|ipad|ipod/i.test(agente)) return true;
  return agente.includes("Macintosh") && "ontouchend" in document;
}
