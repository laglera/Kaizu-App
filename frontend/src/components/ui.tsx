/**
 * Piezas de interfaz compartidas.
 *
 * Sin librería de componentes: son ocho elementos, y una dependencia externa aquí
 * costaría más en configuración y en peso que lo que ahorra. Cuando la identidad visual
 * se cierre, este archivo es el único sitio donde hay que tocar.
 */

import Link from "next/link";
import type { ComponentProps, ReactNode } from "react";

export function Card({ children, className = "" }: { children: ReactNode; className?: string }) {
  return (
    <div className={`bg-superficie border-borde rounded-xl border p-5 ${className}`}>
      {children}
    </div>
  );
}

export function Alert({
  tipo = "info",
  children,
}: {
  tipo?: "info" | "error" | "exito" | "aviso";
  children: ReactNode;
}) {
  const estilos = {
    info: "border-borde text-texto-suave",
    error: "border-peligro/40 bg-peligro-suave text-peligro",
    exito: "border-marca/40 bg-marca-suave text-marca-fuerte",
    aviso: "border-hp/40 bg-aviso-suave text-texto",
  }[tipo];
  return (
    <p
      role={tipo === "error" ? "alert" : "status"}
      className={`rounded-lg border px-4 py-3 text-sm ${estilos}`}
    >
      {children}
    </p>
  );
}

type VarianteBoton = "primario" | "secundario" | "peligro" | "fantasma";

const BOTON: Record<VarianteBoton, string> = {
  primario: "bg-marca text-white hover:bg-marca-fuerte",
  secundario: "border border-borde bg-superficie hover:bg-marca-suave",
  peligro: "border border-peligro/50 text-peligro hover:bg-peligro-suave",
  fantasma: "text-texto-suave hover:text-texto",
};

const BASE_BOTON =
  "inline-flex items-center justify-center gap-2 rounded-lg px-4 py-2 text-sm font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-50";

export function Button({
  variante = "primario",
  className = "",
  ...props
}: ComponentProps<"button"> & { variante?: VarianteBoton }) {
  return <button className={`${BASE_BOTON} ${BOTON[variante]} ${className}`} {...props} />;
}

export function ButtonLink({
  variante = "primario",
  className = "",
  ...props
}: ComponentProps<typeof Link> & { variante?: VarianteBoton }) {
  return <Link className={`${BASE_BOTON} ${BOTON[variante]} ${className}`} {...props} />;
}

/**
 * Campo de formulario con etiqueta asociada.
 *
 * `htmlFor` e `id` no son decoración: sin ellos, un lector de pantalla anuncia el campo
 * sin decir qué se le está pidiendo, y pulsar sobre el texto no enfoca el control.
 */
export function Field({
  label,
  id,
  hint,
  children,
}: {
  label: string;
  id: string;
  hint?: string;
  children: ReactNode;
}) {
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className="text-sm font-medium">
        {label}
      </label>
      {children}
      {hint ? <p className="text-texto-suave text-xs">{hint}</p> : null}
    </div>
  );
}

const CONTROL =
  "border-borde bg-superficie w-full rounded-lg border px-3 py-2 text-sm placeholder:text-texto-suave/60";

export function Input({ className = "", ...props }: ComponentProps<"input">) {
  return <input className={`${CONTROL} ${className}`} {...props} />;
}

export function Textarea({ className = "", ...props }: ComponentProps<"textarea">) {
  return <textarea className={`${CONTROL} ${className}`} {...props} />;
}

export function Select({ className = "", ...props }: ComponentProps<"select">) {
  return <select className={`${CONTROL} ${className}`} {...props} />;
}

export function Badge({
  children,
  tono = "neutro",
}: {
  children: ReactNode;
  tono?: "neutro" | "marca" | "aviso";
}) {
  const estilos = {
    neutro: "border-borde text-texto-suave",
    marca: "border-marca/40 bg-marca-suave text-marca-fuerte",
    aviso: "border-hp/40 bg-aviso-suave text-texto",
  }[tono];
  return (
    <span className={`rounded-full border px-2.5 py-0.5 text-xs font-medium ${estilos}`}>
      {children}
    </span>
  );
}

export function EmptyState({
  titulo,
  descripcion,
  children,
}: {
  titulo: string;
  descripcion: string;
  children?: ReactNode;
}) {
  return (
    <div className="border-borde flex flex-col items-center gap-3 rounded-xl border border-dashed px-6 py-12 text-center">
      <p className="font-medium">{titulo}</p>
      <p className="text-texto-suave max-w-sm text-sm">{descripcion}</p>
      {children}
    </div>
  );
}
