import { Card } from "@/components/ui";
import type { Conversion } from "@/lib/types";

/**
 * El embudo de free a premium (Fase 5, tarea 4).
 *
 * Dos tasas y no una, porque miden cosas distintas: sobre el total de cuentas y sobre las
 * que han cerrado algún día en el último mes. La segunda es la honesta —quien se registró
 * y no volvió nunca no es alguien que haya decidido no pagar—, y enseñar solo la primera
 * es la forma habitual de convencerse de que el producto no interesa.
 *
 * Es un componente de servidor: son cifras que se leen, no una pantalla con la que se
 * interactúa, y no necesita ni un `useState`.
 */
export function Conversion({ datos }: { datos: Conversion }) {
  return (
    <div className="flex flex-col gap-3">
      <div className="grid gap-3 sm:grid-cols-3">
        <Cifra
          valor={String(datos.usuarios)}
          etiqueta="Cuentas"
          nota={`${datos.verificados} verificadas`}
        />
        <Cifra
          valor={String(datos.activos)}
          etiqueta="Activas"
          nota={`con algún día cerrado en ${datos.ventana_dias} días`}
        />
        <Cifra
          valor={String(datos.premium)}
          etiqueta="Premium"
          nota={`${datos.por_plan.mensual ?? 0} mensual · ${datos.por_plan.anual ?? 0} anual`}
        />
      </div>

      <div className="grid gap-3 sm:grid-cols-2">
        <Cifra
          valor={`${datos.tasa_sobre_activos}%`}
          etiqueta="Conversión sobre activas"
          nota="La cifra que importa"
        />
        <Cifra
          valor={`${datos.tasa_sobre_usuarios}%`}
          etiqueta="Conversión sobre el total"
          nota="Incluye a quien nunca volvió"
        />
      </div>

      <div className="grid gap-3 sm:grid-cols-3">
        <Cifra valor={`+${datos.altas}`} etiqueta="Altas" nota={`en ${datos.ventana_dias} días`} />
        <Cifra valor={`−${datos.bajas}`} etiqueta="Bajas" nota={`en ${datos.ventana_dias} días`} />
        <Cifra
          valor={String(datos.cancelaciones_pendientes)}
          etiqueta="Se van a ir"
          nota={
            datos.impagadas > 0
              ? `renovación apagada · ${datos.impagadas} con el cobro fallando`
              : "renovación apagada, todavía dentro del periodo"
          }
        />
      </div>
    </div>
  );
}

function Cifra({ valor, etiqueta, nota }: { valor: string; etiqueta: string; nota: string }) {
  return (
    <Card>
      <p className="text-2xl font-medium tabular-nums">{valor}</p>
      <p className="mt-1 text-sm font-medium">{etiqueta}</p>
      <p className="text-texto-suave mt-0.5 text-xs">{nota}</p>
    </Card>
  );
}
