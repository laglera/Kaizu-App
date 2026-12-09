"use client";

import Link from "next/link";
import { useActionState } from "react";

import { BotonGoogle } from "@/components/forms/BotonGoogle";
import { Alert, Button, Field, Input } from "@/components/ui";
import { entrar, entrarComoDev, type EstadoFormulario } from "@/lib/actions/auth";
import { conDestino } from "@/lib/destino";

/**
 * La pantalla de acceso (ADR-047).
 *
 * Arriba lo que hace quien llega por primera vez —crear cuenta, o entrar con Google, que
 * es un toque—, y debajo el correo y la contraseña. Las etiquetas van encima de los
 * campos y a la vista: el marcador desaparece al escribir, la etiqueta no.
 */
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
    <div className="flex flex-col gap-6">
      <div className="flex flex-col gap-1.5">
        <h1 className="text-3xl tracking-[-0.03em]">Entrar</h1>
        <p className="text-texto-suave">
          ¿Primera vez?{" "}
          <Link
            href={conDestino("/crear-cuenta", volverA)}
            className="text-marca hover:text-marca-fuerte font-medium underline-offset-4 hover:underline"
          >
            Crea una cuenta
          </Link>
        </p>
      </div>

      {aviso ? <Alert tipo="exito">{aviso}</Alert> : null}
      {error ? <Alert tipo="error">{error}</Alert> : null}

      {google ? (
        <>
          <BotonGoogle />
          <div className="text-texto-tenue flex items-center gap-3 text-sm">
            <span className="bg-borde h-px flex-1" />o con tu correo
            <span className="bg-borde h-px flex-1" />
          </div>
        </>
      ) : null}

      <form action={accion} className="flex flex-col gap-4">
        {estado.error ? <Alert tipo="error">{estado.error}</Alert> : null}
        {estadoDev.error ? <Alert tipo="error">{estadoDev.error}</Alert> : null}

        <input type="hidden" name="volver_a" value={volverA ?? ""} />

        <Field label="Correo o usuario" id="identificador">
          <Input
            id="identificador"
            name="identificador"
            defaultValue={estado.identificador}
            autoComplete="username"
            autoFocus
            required
          />
        </Field>

        <div className="flex flex-col gap-1.5">
          <div className="flex items-baseline justify-between gap-3">
            <label htmlFor="password" className="text-sm font-medium">
              Contraseña
            </label>
            <Link
              href="/recuperar-password"
              className="text-marca hover:text-marca-fuerte text-sm underline-offset-4 hover:underline"
            >
              ¿Has olvidado la contraseña?
            </Link>
          </div>
          <Input
            id="password"
            name="password"
            type="password"
            autoComplete="current-password"
            required
          />
        </div>

        <Button type="submit" disabled={pending} className="mt-1 w-full">
          {pending ? "Un momento…" : "Entrar"}
        </Button>
      </form>

      {accesoDev ? (
        <form action={accionDev} className="self-center">
          <input type="hidden" name="volver_a" value={volverA ?? ""} />
          <button
            type="submit"
            disabled={pendingDev}
            className="text-texto-tenue hover:text-texto text-xs underline-offset-4 hover:underline"
          >
            {pendingDev ? "Un momento…" : "Entrar como dev"}
          </button>
        </form>
      ) : null}
    </div>
  );
}
