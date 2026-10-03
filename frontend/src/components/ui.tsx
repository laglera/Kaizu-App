/**
 * Piezas de interfaz compartidas.
 *
 * Sin librería de componentes: son nueve elementos, y una dependencia externa aquí
 * costaría más en configuración y en peso que lo que ahorra. El aspecto de cristal sale
 * de los tokens de `globals.css` (ADR-044); aquí solo se decide qué token usa cada pieza.
 *
 * Los radios salen de la escala de `globals.css` y no de números sueltos: `caja` para lo
 * que contiene, `control` para lo que se pulsa o se escribe, `pastilla` para lo que
 * etiqueta. Ninguna clase de aquí inventa un radio propio.
 */

import Link from "next/link";
import type { ComponentProps, ReactNode } from "react";

export function Card({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <div className={`cristal p-5 ${className}`}>{children}</div>;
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
    error: "border-peligro/40 bg-peligro-suave text-white",
    exito: "border-borde-fuerte bg-marca-suave text-white",
    aviso: "border-hp/40 bg-aviso-suave text-texto",
  }[tipo];
  return (
    <p
      role={tipo === "error" ? "alert" : "status"}
      className={`rounded-caja border px-4 py-3 text-sm ${estilos}`}
    >
      {children}
    </p>
  );
}

type VarianteBoton = "primario" | "secundario" | "peligro" | "fantasma";

/**
 * Los botones son pastillas de cristal, como los de la pantalla de acceso. El primario se
 * distingue por ser más opaco, no por un color: sobre cuatro fondos distintos, un color
 * de marca choca con alguno, y el blanco más denso se lee en los cuatro.
 */
const BOTON: Record<VarianteBoton, string> = {
  primario: "border border-white/40 bg-white/28 font-semibold text-white hover:bg-white/38",
  secundario: "border-borde-fuerte bg-superficie border hover:bg-white/20",
  peligro: "border-peligro/60 text-peligro hover:bg-peligro-suave border",
  fantasma: "text-texto-suave hover:text-texto",
};

/**
 * `active:scale` da la respuesta física de que el botón se ha hundido. Sin ella, entre
 * pulsar y que la Server Action conteste no pasa nada en pantalla y la app parece colgada.
 */
const BASE_BOTON =
  "inline-flex items-center justify-center gap-2 rounded-control px-4 py-2 text-sm font-medium transition-[color,background-color,border-color,transform] duration-150 active:scale-[0.98] disabled:cursor-not-allowed disabled:opacity-50 disabled:active:scale-100";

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
 * El borde del control es `--borde-fuerte` y no `--borde`: el mismo blanco tenue que
 * separa paneles es demasiado flojo para decir "aquí se escribe".
 */
const CONTROL =
  "border-borde-fuerte bg-superficie placeholder:text-texto-tenue rounded-control w-full border px-4 py-2 text-sm transition-colors duration-150 focus:bg-white/20";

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
    marca: "border-borde-fuerte bg-marca-suave text-white",
    aviso: "border-hp/40 bg-aviso-suave text-texto",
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
    <div className="border-borde-fuerte rounded-caja flex flex-col items-center gap-3 border border-dashed px-6 py-10 text-center">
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
