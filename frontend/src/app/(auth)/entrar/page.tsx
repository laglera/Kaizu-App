import type { Metadata } from "next";

import { LoginForm } from "@/components/forms/LoginForm";
import { publicApi } from "@/lib/api";

export const metadata: Metadata = { title: "Entrar · Kaizu" };

const AVISOS: Record<string, string> = {
  password_cambiada: "Contraseña actualizada. Entra con la nueva.",
  cuenta_borrada: "Tu cuenta y tus datos se han borrado. Gracias por haber pasado por aquí.",
};

/**
 * Lo que puede salir mal al volver de Google, dicho en lenguaje de persona (Fase 7).
 *
 * Los códigos los pone el backend y son estables; los textos son de aquí y se pueden
 * reescribir sin romper nada. Cualquiera que no esté en esta lista cae en el genérico:
 * una pantalla de acceso no es sitio para enseñar el código de un error.
 */
const ERRORES_GOOGLE: Record<string, string> = {
  cancelado: "No has terminado de entrar con Google. Puedes intentarlo otra vez.",
  incompleto: "La vuelta desde Google llegó incompleta. Vuelve a intentarlo.",
  state_no_coincide:
    "Esa autorización no salió de este navegador. Empieza otra vez desde aquí, por seguridad.",
  state_invalido: "La autorización ha caducado. Vuelve a intentarlo.",
  email_google_sin_verificar:
    "Google no ha confirmado ese correo, así que no podemos usarlo para entrar.",
  registro_caducado: "El registro ha caducado. Vuelve a entrar con Google.",
  google_inactivo: "Entrar con Google no está disponible ahora mismo.",
};

export default async function EntrarPage({ searchParams }: PageProps<"/entrar">) {
  const params = await searchParams;
  const volverA = typeof params.volver_a === "string" ? params.volver_a : undefined;
  const aviso = Object.keys(AVISOS).find((clave) => params[clave] === "1");
  const fallo = typeof params.google_error === "string" ? params.google_error : undefined;
  // Si la API no contesta, se pinta el formulario de siempre y no un botón muerto.
  const metodos = await publicApi.metodos().catch(() => ({ password: true, google: false }));

  return (
    <LoginForm
      volverA={volverA}
      aviso={aviso ? AVISOS[aviso] : undefined}
      error={
        fallo
          ? (ERRORES_GOOGLE[fallo] ?? "No se ha podido entrar con Google. Vuelve a intentarlo.")
          : undefined
      }
      google={metodos.google}
      // Se decide en el servidor y en tiempo de compilación: en el build de producción la
      // condición es constante y el atajo no llega ni al HTML.
      accesoDev={process.env.NODE_ENV !== "production"}
    />
  );
}
