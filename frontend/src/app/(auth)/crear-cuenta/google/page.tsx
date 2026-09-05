import type { Metadata } from "next";
import { redirect } from "next/navigation";

import { GoogleSignupForm } from "@/components/forms/GoogleSignupForm";
import { publicApi } from "@/lib/api";
import { getRegistroGoogle } from "@/lib/session";

export const metadata: Metadata = { title: "Terminar de crear la cuenta · Kaizu" };

/**
 * Segundo paso del alta con Google: lo que Google no puede decir por nadie.
 *
 * La edad mínima y la aceptación de los términos son requisitos propios (DECISIONS.md
 * §6.1) y no viajan en ningún `id_token`. El correo no se pide ni se deja cambiar: viene
 * dentro del token de registro que el backend firmó tras verificar a Google.
 */
export default async function CrearCuentaConGooglePage() {
  const registro = await getRegistroGoogle();
  // Sin registro pendiente esta pantalla no tiene nada que hacer: o caducó, o alguien ha
  // llegado por la URL directamente.
  if (!registro) redirect("/entrar?google_error=registro_caducado");

  const politica = await publicApi.passwordPolicy().catch(() => ({ min_signup_age: 16 }));

  return (
    <GoogleSignupForm
      email={registro.email}
      nombre={registro.nombre}
      usernameSugerido={registro.username_sugerido}
      edadMinima={politica.min_signup_age}
    />
  );
}
