import type { Metadata } from "next";
import Link from "next/link";

import { Alert, ButtonLink, Card } from "@/components/ui";
import { verificarEmail } from "@/lib/actions/auth";

export const metadata: Metadata = { title: "Confirmar correo · Kaizu" };

/**
 * El enlace del correo llega aquí con el token en la URL y se consume al renderizar.
 *
 * Consumirlo en el render y no tras pulsar un botón es aceptable porque el token es de
 * un solo uso y de vida corta: si un prefetch del navegador lo gastase, el usuario ve
 * "correo confirmado", que es exactamente el resultado que buscaba.
 */
export default async function VerificarEmailPage({ searchParams }: PageProps<"/verificar-email">) {
  const params = await searchParams;
  const token = typeof params.token === "string" ? params.token : "";

  if (!token) {
    return (
      <Card>
        <Alert tipo="error">Este enlace no lleva ningún código de confirmación.</Alert>
      </Card>
    );
  }

  const estado = await verificarEmail(token);

  return (
    <Card>
      <h1 className="text-lg font-semibold">Confirmar correo</h1>
      <div className="mt-4">
        {estado.error ? (
          <Alert tipo="error">
            {estado.error} Puedes pedir otro enlace desde{" "}
            <Link href="/perfil" className="underline underline-offset-4">
              tu perfil
            </Link>
            .
          </Alert>
        ) : (
          <Alert tipo="exito">Tu correo está confirmado.</Alert>
        )}
      </div>
      <div className="mt-5">
        <ButtonLink href="/dashboard">Ir a mi panel</ButtonLink>
      </div>
    </Card>
  );
}
