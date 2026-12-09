"use client";

import { useActionState } from "react";

import { SubmitButton } from "@/components/forms/SubmitButton";
import { Alert, Card, Field, Input } from "@/components/ui";
import { completarRegistroGoogle, type EstadoFormulario } from "@/lib/actions/auth";
import { enviarSinVaciar } from "@/lib/sin-vaciar";

export function GoogleSignupForm({
  email,
  nombre,
  usernameSugerido,
  edadMinima,
}: {
  email: string;
  nombre: string | null;
  usernameSugerido: string;
  edadMinima: number;
}) {
  const [estado, accion, pending] = useActionState<EstadoFormulario, FormData>(
    completarRegistroGoogle,
    {},
  );

  // La zona horaria la detecta el navegador y se añade al enviar, no en el render: en
  // servidor `Intl` daría la de la máquina y no coincidiría al hidratar (DECISIONS.md §4.1).
  function enviar(datos: FormData) {
    datos.set("timezone", Intl.DateTimeFormat().resolvedOptions().timeZone || "Europe/Madrid");
    return accion(datos);
  }

  return (
    <Card>
      <h1>Ya casi está</h1>
      <p className="text-texto-suave mt-2 text-sm">
        Entras como <strong className="text-texto">{email}</strong>. Nos faltan dos cosas que Google
        no nos dice.
      </p>

      <form onSubmit={enviarSinVaciar(enviar)} className="mt-5 flex flex-col gap-4">
        {estado.error ? <Alert tipo="error">{estado.error}</Alert> : null}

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
            defaultValue={usernameSugerido}
            required
          />
        </Field>

        <Field label="Nombre visible" id="display_name" hint="Opcional. Es lo que verán los demás.">
          <Input
            id="display_name"
            name="display_name"
            autoComplete="nickname"
            defaultValue={nombre ?? ""}
            maxLength={40}
          />
        </Field>

        <Field
          label="Fecha de nacimiento"
          id="fecha_nacimiento"
          hint={`Hay que tener al menos ${edadMinima} años para usar Kaizu.`}
        >
          <Input id="fecha_nacimiento" name="fecha_nacimiento" type="date" required />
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

        {/* Casilla separada y no obligatoria, igual que en el alta con contraseña: la
            evidencia puede ser dato de salud (art. 9 RGPD) y su base legal es el
            consentimiento explícito, que no puede ir empaquetado con los términos. */}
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

      <p className="text-texto-suave mt-5 text-xs">
        No guardamos ninguna credencial de Google ni tenemos acceso a tu correo: solo hemos
        preguntado quién eres, una vez.
      </p>
    </Card>
  );
}
