"use client";

import { useTransition } from "react";

import { Button } from "@/components/ui";
import { marcarAvisosLeidos } from "@/lib/actions/social";

export function MarcarTodo() {
  const [pendiente, startTransition] = useTransition();
  return (
    <Button
      variante="secundario"
      disabled={pendiente}
      onClick={() => startTransition(() => marcarAvisosLeidos().then(() => undefined))}
    >
      Marcar todo como leído
    </Button>
  );
}
