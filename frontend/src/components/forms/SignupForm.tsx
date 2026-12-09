"use client";

import Link from "next/link";
import { useActionState } from "react";

import { BotonGoogle } from "@/components/forms/BotonGoogle";
import { SubmitButton } from "@/components/forms/SubmitButton";
import { Alert, Card, Field, Input } from "@/components/ui";
import { crearCuenta, type EstadoFormulario } from "@/lib/actions/auth";
import { conDestino } from "@/lib/destino";
import { enviarSinVaciar } from "@/lib/sin-vaciar";

export function SignupForm({
  minLength,
  edadMinima,
  google = false,
  volverA,
}: {
  minLength: number;
  edadMinima: number;
  /** A dónde ir después del alta: la invitación que trajo aquí a esta persona. */
  volverA?: string;
  /** Pinta el alta con Google. Falso si este servidor no tiene credenciales. */
  google?: boolean;
}) {
  const [estado, accion, pending] = useActionState<EstadoFormulario, FormData>(crearCuenta, {});

  // La zona horaria se detecta en el navegador —el servidor no puede saberla— y se
  // añade al enviar, no con un campo oculto pintado en el render: durante el render en
  // servidor `Intl` devolvería la zona de la máquina, y ese valor y el del navegador no
  // coincidirían al hidratar. Sin zona horaria el juego no tiene concepto de "día"
  // (DECISIONS.md §4.1).
  function enviar(datos: FormData) {
    datos.set("timezone", Intl.DateTimeFormat().resolvedOptions().timeZone || "Europe/Madrid");
    return accion(datos);
  }

  return (
    <Card>
      <h1>Crear cuenta</h1>

      {/* Arriba, al revés que en la pantalla de entrar: aquí es el camino corto, y quien
          no lo quiera tiene el formulario entero justo debajo. */}
      {google ? (
        <div className="mt-5 flex flex-col gap-4">
          <BotonGoogle etiqueta="Crear cuenta con Google" />
          <div className="text-texto-suave flex items-center gap-3 text-xs">
            <span className="bg-borde h-px flex-1" />o<span className="bg-borde h-px flex-1" />
          </div>
        </div>
      ) : null}

      <form onSubmit={enviarSinVaciar(enviar)} className="mt-5 flex flex-col gap-4">
        {estado.error ? <Alert tipo="error">{estado.error}</Alert> : null}
        <input type="hidden" name="volver_a" value={volverA ?? ""} />

        <Field label="Correo" id="email">
          <Input id="email" name="email" type="email" autoComplete="email" required />
        </Field>

        <Field
          label="Usuario"
          id="username"
          hint="Entre 3 y 20 caracteres: minúsculas, números y guion bajo."
        >
          <Input
            id="username"
            name="username"
            autoComplete="username"
            pattern="[a-zA-Z0-9_]{3,20}"
            required
          />
        </Field>

        <Field label="Nombre visible" id="display_name" hint="Opcional. Es lo que verán los demás.">
          <Input id="display_name" name="display_name" autoComplete="nickname" maxLength={40} />
        </Field>

        <Field
          label="Fecha de nacimiento"
          id="fecha_nacimiento"
          hint={`Hay que tener al menos ${edadMinima} años para usar Kaizu.`}
        >
          <Input id="fecha_nacimiento" name="fecha_nacimiento" type="date" required />
        </Field>

        <Field label="Contraseña" id="password" hint={`Mínimo ${minLength} caracteres.`}>
          <Input
            id="password"
            name="password"
            type="password"
            autoComplete="new-password"
            minLength={minLength}
            required
          />
        </Field>

        <Field label="Repite la contraseña" id="password_repetida">
          <Input
            id="password_repetida"
            name="password_repetida"
            type="password"
            autoComplete="new-password"
            required
          />
        </Field>

        <label className="flex items-start gap-2.5 text-sm">
          <input
            type="checkbox"
            name="acepta_terminos"
            className="accent-marca mt-1 h-4 w-4"
            required
          />
          <span>Acepto los términos del servicio y la política de privacidad.</span>
        </label>

        {/*
          Casilla separada y no obligatoria: la evidencia de ejercicio, sueño o
          alimentación puede ser dato de salud (art. 9 RGPD) y su base legal es el
          consentimiento explícito, que no puede ir empaquetado con los términos.
        */}
        <label className="flex items-start gap-2.5 text-sm">
          <input type="checkbox" name="consiente_evidencia" className="accent-marca mt-1 h-4 w-4" />
          <span>
            Consiento que Kaizu guarde las fotos, vídeos y notas que suba como evidencia de mis
            hábitos, sabiendo que pueden revelar datos de salud. Puedo retirarlo cuando quiera desde
            el menú de mi cuenta.
          </span>
        </label>

        <SubmitButton pending={pending}>Crear cuenta</SubmitButton>
      </form>

      <p className="text-texto-suave mt-5 text-sm">
        ¿Ya tienes cuenta?{" "}
        <Link
          href={conDestino("/entrar", volverA)}
          className="text-marca underline underline-offset-4"
        >
          Entrar
        </Link>
      </p>
    </Card>
  );
}
