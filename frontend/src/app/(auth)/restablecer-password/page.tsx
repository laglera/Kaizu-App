import type { Metadata } from "next";

import { ResetForm } from "@/components/forms/RecoverForm";
import { publicApi } from "@/lib/api";

export const metadata: Metadata = { title: "Nueva contraseña · Kaizu" };

export default async function RestablecerPasswordPage({
  searchParams,
}: PageProps<"/restablecer-password">) {
  const params = await searchParams;
  const token = typeof params.token === "string" ? params.token : "";
  const politica = await publicApi.passwordPolicy().catch(() => ({ min_length: 10 }));

  return <ResetForm token={token} minLength={politica.min_length} />;
}
