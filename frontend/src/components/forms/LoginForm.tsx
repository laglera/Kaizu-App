"use client";

import Link from "next/link";
import { useActionState } from "react";

import { BotonGoogle } from "@/components/forms/BotonGoogle";
import { SubmitButton } from "@/components/forms/SubmitButton";
import { Alert, Card, Field, Input } from "@/components/ui";
import { entrar, entrarComoDev, type EstadoFormulario } from "@/lib/actions/auth";
import { conDestino } from "@/lib/destino";

export function LoginForm({
  volverA,
  aviso,
  error,
  google = false,
  accesoDev = false,
}: {
  volverA?: string;
  aviso?: string;
  /** Lo que ha salido mal al volver de Google, ya traducido a algo legible. */
  error?: string;
  /** Pinta el acceso con Google. Falso si este servidor no tiene credenciales. */
  google?: boolean;
  /** Pinta el atajo a la cuenta de desarrollo. Solo lo activa la página fuera de producción. */
  accesoDev?: boolean;
}) {
  const [estado, accion, pending] = useActionState<EstadoFormulario, FormData>(entrar, {});
  const [estadoDev, accionDev, pendingDev] = useActionState<EstadoFormulario, FormData>(
    entrarComoDev,
    {},
  );

  return (
    <Card>
      <h1>Entrar</h1>
      <form action={accion} className="mt-5 flex flex-col gap-4">
        {aviso ? <Alert tipo="exito">{aviso}</Alert> : null}
        {error ? <Alert tipo="error">{error}</Alert> : null}
        {estado.error ? <Alert tipo="error">{estado.error}</Alert> : null}
        {estadoDev.error ? <Alert tipo="error">{estadoDev.error}</Alert> : null}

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

      {/* Debajo del formulario y no encima: quien ya tiene contraseña no debería tener
          que saltarse otra cosa para usarla. */}
      {google ? (
        <div className="mt-5 flex flex-col gap-4">
          <Separador />
          <BotonGoogle />
        </div>
      ) : null}

      {accesoDev ? (
        <form action={accionDev} className="border-borde mt-5 flex flex-col gap-2 border-t pt-5">
          <input type="hidden" name="volver_a" value={volverA ?? ""} />
          <SubmitButton pending={pendingDev} variante="secundario">
            Entrar como dev
          </SubmitButton>
          <p className="text-texto-suave text-xs">
            Solo en desarrollo: usa la cuenta de <code>make dev-user</code>.
          </p>
        </form>
      ) : null}

      <div className="text-texto-suave mt-5 flex flex-col gap-1 text-sm">
        <Link href="/recuperar-password" className="hover:text-texto underline underline-offset-4">
          He olvidado mi contraseña
        </Link>
        <span>
          ¿Aún no tienes cuenta?{" "}
          <Link
            href={conDestino("/crear-cuenta", volverA)}
            className="text-marca underline underline-offset-4"
          >
            Crear una
          </Link>
        </span>
      </div>
    </Card>
  );
}

/** Una línea con la palabra "o" centrada, para separar las dos formas de entrar. */
function Separador() {
  return (
    <div className="text-texto-suave flex items-center gap-3 text-xs">
      <span className="bg-borde h-px flex-1" />o<span className="bg-borde h-px flex-1" />
    </div>
  );
}
