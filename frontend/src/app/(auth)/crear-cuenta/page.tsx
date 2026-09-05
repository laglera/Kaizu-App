import type { Metadata } from "next";

import { SignupForm } from "@/components/forms/SignupForm";
import { publicApi } from "@/lib/api";

export const metadata: Metadata = { title: "Crear cuenta · Kaizu" };

export default async function CrearCuentaPage() {
  // La política de contraseña y la edad mínima las decide el backend: el formulario las
  // pregunta en lugar de repetirlas, para que no acaben diciendo cosas distintas.
  const [politica, metodos] = await Promise.all([
    publicApi.passwordPolicy().catch(() => ({ min_length: 10, max_bytes: 72, min_signup_age: 16 })),
    // Si la API no contesta, se pinta el formulario de siempre y no un botón que no
    // llevaría a ninguna parte.
    publicApi.metodos().catch(() => ({ password: true, google: false })),
  ]);

  return (
    <SignupForm
      minLength={politica.min_length}
      edadMinima={politica.min_signup_age}
      google={metodos.google}
    />
  );
}
