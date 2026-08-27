import type { Metadata } from "next";

import {
  AvatarForm,
  DeleteAccountForm,
  PasswordForm,
  ProfileForm,
  VerificationCard,
} from "@/components/forms/ProfileForms";
import { Card } from "@/components/ui";
import { publicApi } from "@/lib/api";
import { getUsuario } from "@/lib/dal";

export const metadata: Metadata = { title: "Perfil · Kaizu" };

export default async function PerfilPage() {
  const [usuario, politica] = await Promise.all([
    getUsuario(),
    publicApi.passwordPolicy().catch(() => ({ min_length: 10 })),
  ]);

  return (
    <div className="flex flex-col gap-6">
      <header>
        <h1 className="text-2xl font-semibold tracking-tight">Tu perfil</h1>
        <p className="text-texto-suave mt-1 text-sm">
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
      <PasswordForm minLength={politica.min_length} />

      <Card>
        <h2 className="font-medium">Tus datos</h2>
        <p className="text-texto-suave mt-2 text-sm">
          Todo tu progreso será exportable. La descarga en CSV y JSON llega con el resto del
          registro diario, en la próxima fase.
        </p>
      </Card>

      <DeleteAccountForm />
    </div>
  );
}
