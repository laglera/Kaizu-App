/**
 * Piezas de interfaz compartidas.
 *
 * Sin librería de componentes: son nueve elementos, y una dependencia externa aquí
 * costaría más en configuración y en peso que lo que ahorra. El aspecto sale de los
 * tokens de `globals.css` (ADR-047); aquí solo se decide qué token usa cada pieza.
 *
 * Los radios salen de la escala de `globals.css` y no de números sueltos: `caja` para lo
 * que contiene, `control` para lo que se pulsa o se escribe, `pastilla` para lo que
 * etiqueta. Ninguna clase de aquí inventa un radio propio.
 */

import Link from "next/link";
import type { ComponentProps, ReactNode } from "react";

export function Card({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <div className={`tarjeta p-6 ${className}`}>{children}</div>;
}

export function Alert({
  tipo = "info",
  children,
}: {
  tipo?: "info" | "error" | "exito" | "aviso";
  children: ReactNode;
}) {
  const estilos = {
    info: "border-borde bg-superficie-hundida text-texto-suave",
    error: "border-peligro/30 bg-peligro-suave text-peligro",
    exito: "border-marca/25 bg-marca-suave text-marca-fuerte",
    aviso: "border-hp/30 bg-aviso-suave text-hp",
  }[tipo];
  return (
    <p
      role={tipo === "error" ? "alert" : "status"}
      className={`rounded-caja border px-4 py-3 text-sm break-words ${estilos}`}
    >
      {children}
    </p>
  );
}

type VarianteBoton = "primario" | "marca" | "secundario" | "peligro" | "fantasma";

/**
 * El primario es tinta: es el de confirmar lo que se está haciendo (entrar, dar por hecha
 * una tarea). El de marca es índigo y se guarda para el que suma algo nuevo, que es lo
 * que significa progreso en este sistema (ADR-047).
 */
const BOTON: Record<VarianteBoton, string> = {
  primario: "bg-texto font-semibold text-white hover:bg-texto-suave",
  marca: "bg-marca font-semibold text-marca-contraste hover:bg-marca-fuerte",
  secundario: "border-borde-fuerte bg-superficie border text-texto hover:bg-superficie-hundida",
  peligro: "border-peligro/50 text-peligro hover:bg-peligro-suave border bg-superficie",
  fantasma: "text-texto-suave hover:text-texto hover:bg-superficie-hundida",
};

/**
 * `active:scale` da la respuesta física de que el botón se ha hundido. Sin ella, entre
 * pulsar y que la Server Action conteste no pasa nada en pantalla y la app parece colgada.
 */
const BASE_BOTON =
  "inline-flex min-h-11 items-center justify-center gap-2 rounded-control px-5 py-2 text-[0.9375rem] font-medium transition-[color,background-color,border-color,transform] duration-150 active:scale-[0.98] disabled:cursor-not-allowed disabled:opacity-50 disabled:active:scale-100";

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

/**
 * El borde del control es `--borde-control` y no `--borde`: el gris que separa tarjetas
 * es demasiado flojo para decir "aquí se escribe". El fondo es el papel y pasa a blanco
 * al enfocarlo, que es la otra señal de dónde se está escribiendo.
 */
const CONTROL =
  "border-borde-control bg-fondo/60 placeholder:text-texto-tenue rounded-control min-h-11 w-full border px-3.5 py-2.5 text-[0.9375rem] text-texto transition-colors duration-150 focus:bg-superficie";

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
    neutro: "border-transparent bg-superficie-hundida text-texto-suave",
    marca: "border-transparent bg-marca-suave text-marca-fuerte",
    aviso: "border-transparent bg-aviso-suave text-hp",
  }[tono];
  return (
    <span className={`rounded-pastilla border px-2.5 py-0.5 text-xs font-medium ${estilos}`}>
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
    <div className="border-borde-control rounded-caja flex flex-col items-center gap-3 border border-dashed px-6 py-10 text-center">
      <p className="font-medium">{titulo}</p>
      <p className="text-texto-suave max-w-sm text-sm">{descripcion}</p>
      {children}
    </div>
  );
}

/**
 * Bloque gris que ocupa el sitio de un dato que aún no ha llegado.
 *
 * Se usa desde los `loading.tsx` para dibujar la forma de la pantalla mientras el
 * servidor resuelve. Un esqueleto con la silueta correcta evita el salto de layout que
 * produce cualquier indicador centrado: cuando llega el contenido, todo está ya en su
 * sitio. Es `aria-hidden` porque el estado de carga ya lo anuncia el navegador.
 */
export function Skeleton({ className = "" }: { className?: string }) {
  return (
    <div
      aria-hidden="true"
      className={`bg-superficie-hundida rounded-control animate-pulse ${className}`}
    />
  );
}
