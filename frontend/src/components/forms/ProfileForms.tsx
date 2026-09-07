"use client";

import { useActionState, useState, useTransition } from "react";

import { SubmitButton } from "@/components/forms/SubmitButton";
import { Alert, Button, Card, Field, Input, Select, Textarea } from "@/components/ui";
import {
  cambiarPassword,
  desvincularGoogle,
  ponerPassword,
  reenviarVerificacion,
  vincularGoogle,
  type EstadoFormulario,
} from "@/lib/actions/auth";
import {
  borrarCuenta,
  borrarCuentaConGoogle,
  guardarPerfil,
  subirAvatar,
  type EstadoPerfil,
} from "@/lib/actions/profile";
import type { UserMe } from "@/lib/types";

/** Un puñado de zonas representativas más la del usuario: no las 400 de la IANA. */
const ZONAS = [
  "Europe/Madrid",
  "Europe/London",
  "Europe/Lisbon",
  "Europe/Berlin",
  "Atlantic/Canary",
  "America/Mexico_City",
  "America/Bogota",
  "America/Argentina/Buenos_Aires",
  "America/New_York",
  "America/Los_Angeles",
  "UTC",
];

export function ProfileForm({ usuario }: { usuario: UserMe }) {
  const [estado, accion, pending] = useActionState<EstadoPerfil, FormData>(guardarPerfil, {});
  const zonas = ZONAS.includes(usuario.timezone) ? ZONAS : [usuario.timezone, ...ZONAS];

  return (
    <Card>
      <h2>Tus datos</h2>
      <form action={accion} className="mt-4 flex flex-col gap-5">
        {estado.error ? <Alert tipo="error">{estado.error}</Alert> : null}
        {estado.exito ? <Alert tipo="exito">{estado.exito}</Alert> : null}

        <Field label="Nombre visible" id="display_name">
          <Input
            id="display_name"
            name="display_name"
            defaultValue={usuario.display_name ?? ""}
            maxLength={40}
          />
        </Field>

        <Field label="Sobre ti" id="bio" hint="Lo verá tu compañero cuando llegue esa función.">
          <Textarea id="bio" name="bio" defaultValue={usuario.bio ?? ""} maxLength={280} rows={3} />
        </Field>

        <Field
          label="Zona horaria"
          id="timezone"
          hint="Determina cuándo empieza y acaba tu día. El corte es a las 4 de la madrugada."
        >
          <Select id="timezone" name="timezone" defaultValue={usuario.timezone}>
            {zonas.map((zona) => (
              <option key={zona} value={zona}>
                {zona}
              </option>
            ))}
          </Select>
        </Field>

        <label className="flex items-start gap-2.5 text-sm">
          <input
            type="checkbox"
            name="consiente_evidencia"
            defaultChecked={usuario.consent_evidencia}
            className="mt-1"
          />
          <span>
            Consiento que Kaizu guarde mis fotos, vídeos y notas de evidencia, sabiendo que pueden
            revelar datos de salud. Si lo retiro, no podré subir evidencia nueva; lo ya subido se
            borra al borrar la cuenta.
          </span>
        </label>

        {/* Tercer consentimiento y casilla aparte, no una sub-opción de la anterior:
            mandar la foto a un tercero para que opine no es lo mismo que guardarla, y una
            casilla que engloba las dos cosas no es un consentimiento informado. */}
        <label className="flex items-start gap-2.5 text-sm">
          <input
            type="checkbox"
            name="consiente_ia"
            defaultChecked={usuario.consent_ia}
            className="mt-1"
          />
          <span>
            Consiento que Kaizu mande mis fotos de evidencia a un modelo de inteligencia artificial
            para comprobar si encajan con el hábito. Solo viajan la foto y el criterio del hábito,
            nunca mi nombre ni mis datos. El sistema no puede rechazar nada por su cuenta: como
            mucho avisa a una persona.
          </span>
        </label>

        <SubmitButton pending={pending} className="self-start">
          Guardar
        </SubmitButton>
      </form>
    </Card>
  );
}

export function AvatarForm({ usuario }: { usuario: UserMe }) {
  const [estado, accion, pending] = useActionState<EstadoPerfil, FormData>(subirAvatar, {});

  return (
    <Card>
      <h2>Foto de perfil</h2>
      <form action={accion} className="mt-4 flex flex-col gap-4">
        {estado.error ? <Alert tipo="error">{estado.error}</Alert> : null}
        {estado.exito ? <Alert tipo="exito">{estado.exito}</Alert> : null}

        <div className="flex items-center gap-4">
          {usuario.avatar_url ? (
            /* eslint-disable-next-line @next/next/no-img-element --
               La URL viene firmada y caduca en 5 minutos (ADR-003): el optimizador de
               `next/image` la cachearía y acabaría sirviendo enlaces ya muertos. */
            <img
              src={usuario.avatar_url}
              alt=""
              width={64}
              height={64}
              className="border-borde rounded-pastilla size-16 border object-cover"
            />
          ) : (
            <div className="bg-marca-suave text-marca-fuerte rounded-pastilla flex size-16 items-center justify-center text-xl font-semibold">
              {(usuario.display_name ?? usuario.username).charAt(0).toUpperCase()}
            </div>
          )}

          <Field label="Nueva imagen" id="file" hint="JPG, PNG o WebP. Máximo 2 MB.">
            <Input id="file" name="file" type="file" accept="image/*" required />
          </Field>
        </div>

        <SubmitButton pending={pending} variante="secundario" className="self-start">
          Subir
        </SubmitButton>
      </form>
    </Card>
  );
}

/**
 * Las formas de entrar en la cuenta (Fase 7, ADR-035).
 *
 * Una sola tarjeta y no dos porque son la misma decisión: mientras haya una forma de
 * entrar, la otra se puede quitar. Por eso el botón de desvincular no aparece si no hay
 * contraseña, y por eso el de ponerse una está aquí y no en la sección de cambiarla.
 */
export function AccesoForm({
  usuario,
  minLength,
  aviso,
  error,
}: {
  usuario: UserMe;
  minLength: number;
  aviso?: string;
  error?: string;
}) {
  const [estado, accion, pending] = useActionState<EstadoFormulario, FormData>(
    desvincularGoogle,
    {},
  );
  const [estadoVincular, accionVincular, pendingVincular] = useActionState<
    EstadoFormulario,
    FormData
  >(vincularGoogle, {});

  return (
    <Card>
      <h2>Cómo entras</h2>

      <div className="mt-4 flex flex-col gap-4">
        {aviso ? <Alert tipo="exito">{aviso}</Alert> : null}
        {error ? <Alert tipo="error">{error}</Alert> : null}
        {estado.error ? <Alert tipo="error">{estado.error}</Alert> : null}
        {estadoVincular.error ? <Alert tipo="error">{estadoVincular.error}</Alert> : null}

        <div className="border-borde rounded-control flex flex-wrap items-center justify-between gap-3 border px-4 py-3">
          <div className="text-sm">
            <p className="font-medium">Google</p>
            <p className="text-texto-suave text-xs">
              {usuario.google_vinculado
                ? "Vinculado. No guardamos ninguna credencial de Google."
                : "Sin vincular. Entrar con un toque, sin escribir la contraseña."}
            </p>
          </div>
          {usuario.google_vinculado ? (
            usuario.tiene_password ? (
              <form action={accion}>
                <SubmitButton pending={pending} variante="peligro">
                  Desvincular
                </SubmitButton>
              </form>
            ) : (
              // Sin contraseña, quitar Google sería cerrarse la puerta desde dentro. El
              // botón no se pinta y se dice por qué, en vez de enseñar uno que da 409.
              <p className="text-texto-suave max-w-xs text-xs">
                Ponte una contraseña abajo si quieres poder desvincular Google: ahora mismo es tu
                única forma de entrar.
              </p>
            )
          ) : (
            <form action={accionVincular}>
              <SubmitButton pending={pendingVincular} variante="secundario">
                Vincular Google
              </SubmitButton>
            </form>
          )}
        </div>
      </div>

      {usuario.tiene_password ? null : <PrimeraPassword minLength={minLength} />}
    </Card>
  );
}

function PrimeraPassword({ minLength }: { minLength: number }) {
  const [estado, accion, pending] = useActionState<EstadoFormulario, FormData>(ponerPassword, {});

  return (
    <form action={accion} className="mt-5 flex flex-col gap-5">
      <div>
        <h3 className="text-base font-medium">Ponerte una contraseña</h3>
        <p className="text-texto-suave mt-1 text-sm">
          Opcional. Te deja entrar también sin Google, y es lo que hace falta para poder
          desvincularlo.
        </p>
      </div>

      {estado.error ? <Alert tipo="error">{estado.error}</Alert> : null}
      {estado.exito ? <Alert tipo="exito">{estado.exito}</Alert> : null}

      <Field label="Contraseña" id="password_primera" hint={`Mínimo ${minLength} caracteres.`}>
        <Input
          id="password_primera"
          name="password"
          type="password"
          autoComplete="new-password"
          minLength={minLength}
          required
        />
      </Field>

      <Field label="Repítela" id="password_primera_repetida">
        <Input
          id="password_primera_repetida"
          name="password_repetida"
          type="password"
          autoComplete="new-password"
          required
        />
      </Field>

      <SubmitButton pending={pending} variante="secundario" className="self-start">
        Guardar contraseña
      </SubmitButton>
    </form>
  );
}

export function PasswordForm({ minLength }: { minLength: number }) {
  const [estado, accion, pending] = useActionState<EstadoFormulario, FormData>(cambiarPassword, {});

  return (
    <Card>
      <h2>Cambiar contraseña</h2>
      <form action={accion} className="mt-4 flex flex-col gap-5">
        {estado.error ? <Alert tipo="error">{estado.error}</Alert> : null}

        <Field label="Contraseña actual" id="password_actual">
          <Input
            id="password_actual"
            name="password_actual"
            type="password"
            autoComplete="current-password"
            required
          />
        </Field>

        <Field label="Nueva" id="password_nueva" hint={`Mínimo ${minLength} caracteres.`}>
          <Input
            id="password_nueva"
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

        <p className="text-texto-suave text-xs">Se cerrarán todas tus sesiones, incluida esta.</p>

        <SubmitButton pending={pending} variante="secundario" className="self-start">
          Cambiar contraseña
        </SubmitButton>
      </form>
    </Card>
  );
}

export function VerificationCard({ verificado }: { verificado: boolean }) {
  const [mensaje, setMensaje] = useState<string | null>(null);
  const [pending, startTransition] = useTransition();

  if (verificado) {
    return (
      <Card>
        <h2>Correo</h2>
        <p className="text-texto-suave mt-2 text-sm">Tu correo está confirmado.</p>
      </Card>
    );
  }

  return (
    <Card>
      <h2>Correo sin confirmar</h2>
      <p className="text-texto-suave mt-2 text-sm">
        Puedes usar Kaizu igualmente, pero subir evidencia requerirá tener el correo confirmado.
      </p>
      {mensaje ? (
        <div className="mt-3">
          <Alert tipo="exito">{mensaje}</Alert>
        </div>
      ) : null}
      <Button
        variante="secundario"
        className="mt-4"
        disabled={pending}
        onClick={() =>
          startTransition(async () => {
            const resultado = await reenviarVerificacion();
            setMensaje(resultado.exito ?? resultado.error ?? null);
          })
        }
      >
        {pending ? "Enviando…" : "Reenviar el enlace"}
      </Button>
    </Card>
  );
}

/**
 * Borrar la cuenta, con la prueba de identidad que corresponda (Fase 8, ADR-038).
 *
 * Quien tiene contraseña la escribe. Quien abrió la cuenta con Google y nunca se puso
 * ninguna pasa otra vez por Google, que es la misma prueba: que quien está delante
 * controla la credencial con la que se entra aquí. Antes solo existía el primer camino, y
 * el segundo grupo tenía que inventarse una contraseña para poder borrarse.
 *
 * La confirmación escrita se pide en los dos, y antes de salir hacia Google: al volver ya
 * no hay dónde pedirla.
 */
export function DeleteAccountForm({ tienePassword }: { tienePassword: boolean }) {
  const [estado, accion, pending] = useActionState<EstadoPerfil, FormData>(
    tienePassword ? borrarCuenta : borrarCuentaConGoogle,
    {},
  );
  const [abierto, setAbierto] = useState(false);

  return (
    <Card className="border-peligro/30">
      <h2 className="text-peligro">Borrar mi cuenta</h2>
      <p className="text-texto-suave mt-2 text-sm">
        Se borran tus datos y también las fotos y vídeos que hayas subido. No hay vuelta atrás.
      </p>

      {!abierto ? (
        <Button variante="peligro" className="mt-4" onClick={() => setAbierto(true)}>
          Quiero borrar mi cuenta
        </Button>
      ) : (
        <form action={accion} className="mt-4 flex flex-col gap-4">
          {estado.error ? <Alert tipo="error">{estado.error}</Alert> : null}

          {tienePassword ? (
            <Field label="Tu contraseña" id="password_borrado">
              <Input
                id="password_borrado"
                name="password"
                type="password"
                autoComplete="current-password"
                required
              />
            </Field>
          ) : (
            <p className="text-texto-suave text-sm">
              Entraste con Google, así que te llevaremos allí para confirmar que eres tú. La cuenta
              se borra al volver.
            </p>
          )}

          <Field label="Escribe BORRAR para confirmar" id="confirmacion">
            <Input id="confirmacion" name="confirmacion" required />
          </Field>

          <div className="flex items-center gap-3">
            <SubmitButton pending={pending} variante="peligro">
              {tienePassword ? "Borrar definitivamente" : "Confirmar con Google y borrar"}
            </SubmitButton>
            <button
              type="button"
              onClick={() => setAbierto(false)}
              className="text-texto-suave hover:text-texto text-sm"
            >
              Cancelar
            </button>
          </div>
        </form>
      )}
    </Card>
  );
}
