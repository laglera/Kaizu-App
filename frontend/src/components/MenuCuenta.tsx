"use client";

import { DownloadSimpleIcon, SignOutIcon } from "@phosphor-icons/react";
import { useActionState, useState, useTransition } from "react";

import { BorrarCuenta } from "@/components/forms/BorrarCuenta";
import { Alert } from "@/components/ui";
import { reenviarVerificacion, salir, type EstadoFormulario } from "@/lib/actions/auth";
import { cambiarConsentimientoEvidencia } from "@/lib/actions/profile";
import type { UserMe } from "@/lib/types";

/**
 * Lo poco de la cuenta que sobrevive a quitar el perfil (ADR-044).
 *
 * No es una pantalla, y es a propósito: el panel es la única. Pero hay cuatro cosas que
 * no se pueden quitar sin dejar a alguien atrapado —salir, llevarse sus datos, borrar la
 * cuenta y dar o retirar el consentimiento de evidencia— y caben en un desplegable.
 *
 * Es un `<details>` y no un menú hecho a mano: abre y cierra con teclado, el lector de
 * pantalla lo anuncia como desplegable, y funciona antes de que cargue el JavaScript.
 *
 * El desplegable es la única pieza con sombra (ADR-047): va encima de las tarjetas, y sin
 * ella su borde se confundía con el de la de debajo.
 */
export function MenuCuenta({ usuario }: { usuario: UserMe }) {
  const nombre = usuario.display_name ?? usuario.username;
  return (
    <details className="group relative">
      <summary className="border-borde-fuerte bg-superficie hover:bg-superficie-hundida flex min-h-11 cursor-pointer list-none items-center gap-2 rounded-full border py-1 pr-4 pl-1 text-sm font-medium transition-colors [&::-webkit-details-marker]:hidden">
        <span
          aria-hidden="true"
          className="bg-marca text-marca-contraste flex h-8 w-8 items-center justify-center rounded-full text-sm font-semibold"
        >
          {nombre.slice(0, 1).toUpperCase()}
        </span>
        <span>Cuenta</span>
      </summary>

      <div className="tarjeta absolute right-0 z-20 mt-2 flex w-[min(20rem,calc(100vw-2rem))] flex-col gap-4 p-5 shadow-[0_18px_40px_-12px_rgb(23_24_28/0.18)]">
        <div>
          <p className="font-semibold break-words">{nombre}</p>
          <p className="text-texto-tenue text-sm break-all">{usuario.email}</p>
        </div>

        {!usuario.email_verificado ? <ReenviarConfirmacion /> : null}

        <Consentimiento consiente={usuario.consent_evidencia} />

        <a
          href="/api/export/datos.json"
          className="hover:text-texto text-texto-suave flex items-center gap-2 text-sm font-medium"
        >
          <DownloadSimpleIcon weight="bold" aria-hidden="true" />
          Descargar mis datos
        </a>

        <details className="border-borde border-t pt-4">
          <summary className="text-texto-suave hover:text-texto cursor-pointer text-sm font-medium">
            Borrar mi cuenta
          </summary>
          <div className="mt-3">
            <BorrarCuenta tienePassword={usuario.tiene_password} />
          </div>
        </details>

        {/* Un formulario y no un enlace: revoca el refresh en el servidor, y eso no puede
            viajar en un GET que dispare un prefetch. */}
        <form action={salir} className="border-borde border-t pt-4">
          <button
            type="submit"
            className="hover:text-texto text-texto-suave flex items-center gap-2 text-sm font-medium"
          >
            <SignOutIcon weight="bold" aria-hidden="true" />
            Salir
          </button>
        </form>
      </div>
    </details>
  );
}

function ReenviarConfirmacion() {
  const [estado, accion, pendiente] = useActionState<EstadoFormulario, FormData>(
    () => reenviarVerificacion(),
    {},
  );
  return (
    <form action={accion} className="flex flex-col gap-2">
      <p className="text-texto-suave text-sm">Tu correo aún no está confirmado.</p>
      {estado.error ? <Alert tipo="error">{estado.error}</Alert> : null}
      {estado.exito ? <Alert tipo="exito">{estado.exito}</Alert> : null}
      <button
        type="submit"
        disabled={pendiente}
        className="self-start text-sm font-medium underline underline-offset-4 disabled:opacity-50"
      >
        {pendiente ? "Enviando…" : "Reenviar el enlace"}
      </button>
    </form>
  );
}

function Consentimiento({ consiente }: { consiente: boolean }) {
  const [pendiente, startTransition] = useTransition();
  const [error, setError] = useState<string | null>(null);

  return (
    <div className="flex flex-col gap-1.5">
      <label className="flex items-start gap-2.5 text-sm">
        <input
          type="checkbox"
          checked={consiente}
          disabled={pendiente}
          onChange={(evento) => {
            const valor = evento.target.checked;
            startTransition(async () => {
              const resultado = await cambiarConsentimientoEvidencia(valor);
              setError(resultado.error ?? null);
            });
          }}
          className="accent-marca mt-0.5 h-4 w-4"
        />
        <span className="text-texto-suave">
          Kaizu puede guardar mis fotos y vídeos de evidencia. Pueden revelar datos de salud; si lo
          retiro, no podré subir más.
        </span>
      </label>
      {error ? <p className="text-peligro text-sm">{error}</p> : null}
    </div>
  );
}
