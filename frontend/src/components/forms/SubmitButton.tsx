"use client";

import { Button } from "@/components/ui";

/**
 * Botón de envío que se deshabilita mientras la acción está en curso.
 *
 * El estado `pending` llega desde `useActionState` en el formulario padre en vez de
 * `useFormStatus`: así el mismo formulario puede tener varios botones sin que todos
 * reaccionen a la vez.
 */
export function SubmitButton({
  pending,
  children,
  variante = "primario",
  className = "",
}: {
  pending: boolean;
  children: React.ReactNode;
  variante?: "primario" | "secundario" | "peligro";
  className?: string;
}) {
  return (
    <Button type="submit" variante={variante} disabled={pending} className={className}>
      {pending ? "Un momento…" : children}
    </Button>
  );
}
