import type { Metadata } from "next";

import { Premium } from "@/components/Premium";
import { getFacturas, getPremium } from "@/lib/dal";

export const metadata: Metadata = { title: "Premium · Kaizu" };

export default async function PremiumPage({ searchParams }: PageProps<"/premium">) {
  const [datos, facturas, params] = await Promise.all([getPremium(), getFacturas(), searchParams]);
  // Con qué cara vuelve el navegador de Stripe. No decide nada: quien enciende premium es
  // el webhook, y `pago=ok` escrito a mano en la barra de direcciones no compra nada.
  const pago = typeof params.pago === "string" ? params.pago : undefined;

  return (
    <div className="flex flex-col gap-6">
      <header>
        <h1>Premium</h1>
        <p className="text-texto-suave mt-1 max-w-prose text-sm">
          El juego es gratis y seguirá siéndolo. Premium es mirar tu historia más atrás, cambiarle
          el color a la aplicación y que se note quién paga la factura.
        </p>
      </header>

      <Premium datos={datos} facturas={facturas} pago={pago} />
    </div>
  );
}
