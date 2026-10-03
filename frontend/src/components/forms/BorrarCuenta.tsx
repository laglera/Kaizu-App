"use client";

import { useActionState, useState } from "react";

import { SubmitButton } from "@/components/forms/SubmitButton";
import { Alert, Button, Field, Input } from "@/components/ui";
import { borrarCuenta, borrarCuentaConGoogle, type EstadoPerfil } from "@/lib/actions/profile";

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
export function BorrarCuenta({ tienePassword }: { tienePassword: boolean }) {
  const [estado, accion, pending] = useActionState<EstadoPerfil, FormData>(
    tienePassword ? borrarCuenta : borrarCuentaConGoogle,
    {},
  );
  const [abierto, setAbierto] = useState(false);

  return (
    <div>
      <p className="text-texto-suave text-sm">
        Se borran tus datos y también las fotos y vídeos que hayas subido. No hay vuelta atrás.
      </p>

      {!abierto ? (
        <Button variante="peligro" className="mt-3" onClick={() => setAbierto(true)}>
          Quiero borrar mi cuenta
        </Button>
      ) : (
        <form action={accion} className="mt-3 flex flex-col gap-3">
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
    </div>
  );
}
