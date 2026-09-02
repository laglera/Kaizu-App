"use client";

import { useActionState, useState, useTransition } from "react";

import { SubmitButton } from "@/components/forms/SubmitButton";
import { Alert, Button, Card, Field, Input, Select, Textarea } from "@/components/ui";
import { reenviarVerificacion, cambiarPassword, type EstadoFormulario } from "@/lib/actions/auth";
import { borrarCuenta, guardarPerfil, subirAvatar, type EstadoPerfil } from "@/lib/actions/profile";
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

export function DeleteAccountForm() {
  const [estado, accion, pending] = useActionState<EstadoPerfil, FormData>(borrarCuenta, {});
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

          <Field label="Tu contraseña" id="password_borrado">
            <Input
              id="password_borrado"
              name="password"
              type="password"
              autoComplete="current-password"
              required
            />
          </Field>

          <Field label="Escribe BORRAR para confirmar" id="confirmacion">
            <Input id="confirmacion" name="confirmacion" required />
          </Field>

          <div className="flex items-center gap-3">
            <SubmitButton pending={pending} variante="peligro">
              Borrar definitivamente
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
