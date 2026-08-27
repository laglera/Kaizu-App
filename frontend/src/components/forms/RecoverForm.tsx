"use client";

import Link from "next/link";
import { useActionState } from "react";

import { SubmitButton } from "@/components/forms/SubmitButton";
import { Alert, Card, Field, Input } from "@/components/ui";
import {
  pedirEnlaceDeRecuperacion,
  restablecerPassword,
  type EstadoFormulario,
} from "@/lib/actions/auth";

export function RecoverForm() {
  const [estado, accion, pending] = useActionState<EstadoFormulario, FormData>(
    pedirEnlaceDeRecuperacion,
    {},
  );

  return (
    <Card>
      <h1 className="text-lg font-semibold">Recuperar contraseña</h1>
      <p className="text-texto-suave mt-2 text-sm">Te enviamos un enlace para elegir una nueva.</p>
      <form action={accion} className="mt-5 flex flex-col gap-4">
        {estado.error ? <Alert tipo="error">{estado.error}</Alert> : null}
        {estado.exito ? <Alert tipo="exito">{estado.exito}</Alert> : null}

        <Field label="Correo" id="email">
          <Input id="email" name="email" type="email" autoComplete="email" required />
        </Field>

        <SubmitButton pending={pending}>Enviar enlace</SubmitButton>
      </form>

      <p className="text-texto-suave mt-5 text-sm">
        <Link href="/entrar" className="hover:text-texto underline underline-offset-4">
          Volver a entrar
        </Link>
      </p>
    </Card>
  );
}

export function ResetForm({ token, minLength }: { token: string; minLength: number }) {
  const [estado, accion, pending] = useActionState<EstadoFormulario, FormData>(
    restablecerPassword,
    {},
  );

  if (!token) {
    return (
      <Card>
        <Alert tipo="error">
          Este enlace no lleva ningún código. Pide uno nuevo desde{" "}
          <Link href="/recuperar-password" className="underline underline-offset-4">
            recuperar contraseña
          </Link>
          .
        </Alert>
      </Card>
    );
  }

  return (
    <Card>
      <h1 className="text-lg font-semibold">Elige una contraseña nueva</h1>
      <form action={accion} className="mt-5 flex flex-col gap-4">
        {estado.error ? <Alert tipo="error">{estado.error}</Alert> : null}

        <input type="hidden" name="token" value={token} />

        <Field label="Contraseña nueva" id="password" hint={`Mínimo ${minLength} caracteres.`}>
          <Input
            id="password"
            name="password"
            type="password"
            autoComplete="new-password"
            minLength={minLength}
            required
          />
        </Field>

        <Field label="Repítela" id="password_repetida">
          <Input
            id="password_repetida"
            name="password_repetida"
            type="password"
            autoComplete="new-password"
            required
          />
        </Field>

        <p className="text-texto-suave text-xs">
          Al cambiarla se cierran todas las sesiones abiertas, también en otros dispositivos.
        </p>

        <SubmitButton pending={pending}>Guardar contraseña</SubmitButton>
      </form>
    </Card>
  );
}
