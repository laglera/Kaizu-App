import type { Metadata } from "next";

import { Premium } from "@/components/Premium";
import { getPremium } from "@/lib/dal";

export const metadata: Metadata = { title: "Premium · Kaizu" };

export default async function PremiumPage() {
  const datos = await getPremium();

  return (
    <div className="flex flex-col gap-6">
      <header>
        <h1>Premium</h1>
        <p className="text-texto-suave mt-1 max-w-prose text-sm">
          El juego es gratis y seguirá siéndolo. Premium es mirar tu historia más atrás, cambiarle
          el color a la aplicación y que se note quién paga la factura.
        </p>
      </header>

      <Premium datos={datos} />
    </div>
  );
}
