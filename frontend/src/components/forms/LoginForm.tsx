"use client";

import Link from "next/link";
import { useActionState } from "react";

import { SubmitButton } from "@/components/forms/SubmitButton";
import { Alert, Card, Field, Input } from "@/components/ui";
import { entrar, type EstadoFormulario } from "@/lib/actions/auth";

export function LoginForm({ volverA, aviso }: { volverA?: string; aviso?: string }) {
  const [estado, accion, pending] = useActionState<EstadoFormulario, FormData>(entrar, {});

  return (
    <Card>
      <h1 className="text-lg font-semibold">Entrar</h1>
      <form action={accion} className="mt-5 flex flex-col gap-4">
        {aviso ? <Alert tipo="exito">{aviso}</Alert> : null}
        {estado.error ? <Alert tipo="error">{estado.error}</Alert> : null}

        <input type="hidden" name="volver_a" value={volverA ?? ""} />

        <Field label="Correo o usuario" id="identificador">
          <Input
            id="identificador"
            name="identificador"
            autoComplete="username"
            autoFocus
            required
          />
        </Field>

        <Field label="Contraseña" id="password">
          <Input
            id="password"
            name="password"
            type="password"
            autoComplete="current-password"
            required
          />
        </Field>

        <SubmitButton pending={pending}>Entrar</SubmitButton>
      </form>

      <div className="text-texto-suave mt-5 flex flex-col gap-1 text-sm">
        <Link href="/recuperar-password" className="hover:text-texto underline underline-offset-4">
          He olvidado mi contraseña
        </Link>
        <span>
          ¿Aún no tienes cuenta?{" "}
          <Link href="/crear-cuenta" className="text-marca underline underline-offset-4">
            Crear una
          </Link>
        </span>
      </div>
    </Card>
  );
}
