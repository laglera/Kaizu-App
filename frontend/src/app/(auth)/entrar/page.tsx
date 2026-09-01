import type { Metadata } from "next";

import { LoginForm } from "@/components/forms/LoginForm";

export const metadata: Metadata = { title: "Entrar · Kaizu" };

const AVISOS: Record<string, string> = {
  password_cambiada: "Contraseña actualizada. Entra con la nueva.",
  cuenta_borrada: "Tu cuenta y tus datos se han borrado. Gracias por haber pasado por aquí.",
};

export default async function EntrarPage({ searchParams }: PageProps<"/entrar">) {
  const params = await searchParams;
  const volverA = typeof params.volver_a === "string" ? params.volver_a : undefined;
  const aviso = Object.keys(AVISOS).find((clave) => params[clave] === "1");

  return (
    <LoginForm
      volverA={volverA}
      aviso={aviso ? AVISOS[aviso] : undefined}
      // Se decide en el servidor y en tiempo de compilación: en el build de producción la
      // condición es constante y el atajo no llega ni al HTML.
      accesoDev={process.env.NODE_ENV !== "production"}
    />
  );
}
