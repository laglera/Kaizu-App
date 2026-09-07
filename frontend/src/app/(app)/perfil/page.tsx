import type { Metadata } from "next";

import {
  AccesoForm,
  AvatarForm,
  DeleteAccountForm,
  PasswordForm,
  ProfileForm,
  VerificationCard,
} from "@/components/forms/ProfileForms";
import { Badge, ButtonLink, Card } from "@/components/ui";
import { publicApi } from "@/lib/api";
import { getUsuario } from "@/lib/dal";

export const metadata: Metadata = { title: "Perfil · Kaizu" };

/**
 * Lo que puede salir mal al volver de Google desde el perfil (Fase 7, y el borrado de
 * cuenta de la Fase 8).
 *
 * Los mensajes se escriben para los dos vaivenes que aterrizan aquí: no dicen "al
 * vincular" porque la misma pantalla recoge también la confirmación de un borrado, y
 * quien acaba de intentar borrar su cuenta no entendería un aviso sobre vincular.
 */
const ERRORES_GOOGLE: Record<string, string> = {
  cancelado: "No has terminado en Google. Puedes intentarlo cuando quieras.",
  incompleto: "La vuelta desde Google llegó incompleta. Vuelve a intentarlo.",
  state_no_coincide:
    "Esa autorización no salió de este navegador. Empieza otra vez desde aquí, por seguridad.",
  state_de_otra_cuenta: "Esa autorización era de otra cuenta.",
  google_en_otra_cuenta: "Esa cuenta de Google ya está vinculada a otra cuenta de Kaizu.",
  email_google_sin_verificar: "Google no ha confirmado ese correo, así que no podemos usarlo.",
  sesion_caducada: "La sesión caducó mientras estabas en Google. Vuelve a intentarlo.",
  state_de_otro_uso: "Esa autorización era para otra cosa. Empieza otra vez desde aquí.",
  google_de_otra_cuenta:
    "En Google has entrado con otra cuenta, no con la que tienes vinculada aquí. Vuelve a intentarlo con la correcta.",
  sin_google_vinculado: "Esta cuenta no tiene Google vinculado.",
  falta_confirmacion: "Falta confirmar con Google. Empieza otra vez desde aquí.",
  password_incorrecta: "Esta cuenta tiene contraseña: escríbela para borrarla.",
};

export default async function PerfilPage({ searchParams }: PageProps<"/perfil">) {
  const params = await searchParams;
  const [usuario, politica] = await Promise.all([
    getUsuario(),
    publicApi.passwordPolicy().catch(() => ({ min_length: 10 })),
  ]);
  const fallo = typeof params.google_error === "string" ? params.google_error : undefined;

  return (
    <div className="flex flex-col gap-6">
      <header>
        <div className="flex flex-wrap items-center gap-2">
          <h1>Tu perfil</h1>
          {usuario.premium ? <Badge tono="marca">Premium</Badge> : null}
        </div>
        <p className="text-texto-suave mt-1 max-w-prose text-sm">
          @{usuario.username} · en Kaizu desde{" "}
          {new Date(usuario.creado_en).toLocaleDateString("es-ES", {
            day: "numeric",
            month: "long",
            year: "numeric",
          })}
        </p>
      </header>

      <AvatarForm usuario={usuario} />
      <ProfileForm usuario={usuario} />
      <VerificationCard verificado={usuario.email_verificado} />
      <AccesoForm
        usuario={usuario}
        minLength={politica.min_length}
        aviso={params.google === "vinculado" ? "Google vinculado a tu cuenta." : undefined}
        error={
          fallo
            ? (ERRORES_GOOGLE[fallo] ?? "No se ha podido vincular Google. Vuelve a intentarlo.")
            : undefined
        }
      />
      {/* Cambiar la contraseña solo tiene sentido si hay una: quien entró con Google se
          pone la primera desde la tarjeta de arriba. */}
      {usuario.tiene_password ? <PasswordForm minLength={politica.min_length} /> : null}

      <Card>
        <h2>Tus datos</h2>
        <p className="text-texto-suave mt-2 text-sm">
          Todo tu progreso es tuyo y se descarga entero: hábitos, registros, cierres de día y
          descansos. El JSON lo lleva todo; los CSV son los que abre una hoja de cálculo.
        </p>
        <div className="mt-3 flex flex-wrap gap-4 text-sm">
          <a className="text-marca underline" href="/api/export/datos.json">
            Descargar JSON
          </a>
          <a className="text-marca underline" href="/api/export/registros.csv">
            Registros (CSV)
          </a>
          <a className="text-marca underline" href="/api/export/dias.csv">
            Días (CSV)
          </a>
        </div>
        <p className="text-texto-suave mt-3 text-xs">
          Las fotos y vídeos no van dentro del fichero: se borran a los 90 días y hasta entonces los
          tienes en la pantalla de cada día.
        </p>
      </Card>

      <Card>
        <h2>Conexiones</h2>
        <p className="text-texto-suave mt-2 text-sm">
          Conecta Strava y tus carreras darán por hechos los hábitos que configures, sin foto. Solo
          guardamos deporte, duración y distancia: nunca el recorrido.
        </p>
        <ButtonLink href="/conexiones" variante="secundario" className="mt-3">
          Ver conexiones
        </ButtonLink>
      </Card>

      <Card>
        <h2>Premium</h2>
        <p className="text-texto-suave mt-2 text-sm">
          {usuario.premium
            ? "Tu suscripción, lo que incluye y el color de la aplicación."
            : "Tu historia entera en la analítica, el color de la aplicación y un distintivo en tu perfil. Nada que afecte al juego: eso no se vende."}
        </p>
        <ButtonLink href="/premium" variante="secundario" className="mt-3">
          {usuario.premium ? "Ver tu suscripción" : "Ver qué incluye"}
        </ButtonLink>
      </Card>

      <Card>
        <h2>Insignias</h2>
        <p className="text-texto-suave mt-2 text-sm">
          Lo que has ido consiguiendo. No dan monedas ni ventajas: son el recuerdo de algo que
          hiciste.
        </p>
        <ButtonLink href="/logros" variante="secundario" className="mt-3">
          Ver insignias
        </ButtonLink>
      </Card>

      <Card>
        <h2>Tienda y modo descanso</h2>
        <p className="text-texto-suave mt-2 text-sm">
          Gasta tus monedas en escudos de racha y programa los días en los que la vida y la racha se
          congelan.
        </p>
        <ButtonLink href="/tienda" variante="secundario" className="mt-3">
          Abrir
        </ButtonLink>
      </Card>

      <DeleteAccountForm tienePassword={usuario.tiene_password} />
    </div>
  );
}
