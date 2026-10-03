"use client";

import Link from "next/link";
import { useActionState } from "react";

import { BotonGoogle } from "@/components/forms/BotonGoogle";
import { Alert, Card } from "@/components/ui";
import { entrar, entrarComoDev, type EstadoFormulario } from "@/lib/actions/auth";
import { conDestino } from "@/lib/destino";

/**
 * La pantalla de acceso: un saludo, dos pastillas y un botón (ADR-044).
 *
 * Los campos no enseñan etiqueta encima, solo el texto dentro, que es lo que pide el
 * diseño. La etiqueta sigue existiendo para el lector de pantalla —`sr-only`, no
 * ausente—, y el marcador no la sustituye: desaparece al escribir, la etiqueta no.
 *
 * Lo secundario (crear cuenta, recuperar la contraseña, Google) va fuera del panel y en
 * pequeño. Dentro solo está lo que hace quien ya tiene cuenta, que es casi todo el mundo
 * que abre esta pantalla.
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
    // Más estrecho que el resto de pantallas de acceso: con dos campos, un panel ancho se
    // queda vacío por los lados y deja de parecer el del diseño.
    <div className="mx-auto max-w-76">
      <Card className="px-6 pt-9 pb-7">
        <h1 className="text-center text-base tracking-tight uppercase">Bienvenido</h1>

        <form action={accion} className="mt-6 flex flex-col gap-4">
          {aviso ? <Alert tipo="exito">{aviso}</Alert> : null}
          {error ? <Alert tipo="error">{error}</Alert> : null}
          {estado.error ? <Alert tipo="error">{estado.error}</Alert> : null}
          {estadoDev.error ? <Alert tipo="error">{estadoDev.error}</Alert> : null}

          <input type="hidden" name="volver_a" value={volverA ?? ""} />

          <label htmlFor="identificador" className="sr-only">
            Correo o usuario
          </label>
          <input
            id="identificador"
            name="identificador"
            autoComplete="username"
            placeholder="email"
            autoFocus
            required
            className={PASTILLA}
          />

          <label htmlFor="password" className="sr-only">
            Contraseña
          </label>
          <input
            id="password"
            name="password"
            type="password"
            autoComplete="current-password"
            placeholder="contraseña"
            required
            className={PASTILLA}
          />

          <button
            type="submit"
            disabled={pending}
            className={`${PASTILLA} mt-1 cursor-pointer hover:bg-white/30 active:scale-[0.98] disabled:cursor-not-allowed disabled:opacity-60`}
          >
            {pending ? "un momento…" : "iniciar sesión"}
          </button>
        </form>
      </Card>

      <div className="text-texto-suave mt-5 flex flex-col items-center gap-2 text-center text-sm">
        {google ? <BotonGoogle /> : null}

        <Link
          href={conDestino("/crear-cuenta", volverA)}
          className="hover:text-texto font-medium underline-offset-4 hover:underline"
        >
          Crear una cuenta
        </Link>
        <Link
          href="/recuperar-password"
          className="hover:text-texto underline-offset-4 hover:underline"
        >
          He olvidado mi contraseña
        </Link>

        {accesoDev ? (
          <form action={accionDev}>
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
    </div>
  );
}

/**
 * La pastilla del diseño: cristal más denso que el panel, texto centrado y en negrita.
 * Los campos y el botón la comparten porque en el diseño son la misma pieza; lo que los
 * distingue es lo que dicen.
 */
const PASTILLA =
  "w-full rounded-full border border-white/30 bg-white/18 px-5 py-2 text-center text-[0.95rem] font-semibold text-white placeholder:text-white transition-[background-color,transform] duration-150 focus:bg-white/26 focus:placeholder:text-white/60 focus-visible:shadow-none focus-visible:outline-1 focus-visible:outline-offset-0";
