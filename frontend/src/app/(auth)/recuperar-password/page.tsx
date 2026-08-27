import type { Metadata } from "next";

import { RecoverForm } from "@/components/forms/RecoverForm";

export const metadata: Metadata = { title: "Recuperar contraseña · Kaizu" };

export default function RecuperarPasswordPage() {
  return <RecoverForm />;
}
