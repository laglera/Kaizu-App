/**
 * Las piezas de interfaz compartidas.
 *
 * Lo que se prueba de ellas es lo que no se ve mirando la pantalla: que la etiqueta y el
 * campo están atados, que un aviso de error se anuncia y uno informativo no, que el
 * esqueleto de carga no se lee en voz alta. Nada de esto se nota en una captura, y todo
 * se rompe con un descuido de una línea.
 */

import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { Alert, Badge, Button, EmptyState, Field, Input, Skeleton } from "@/components/ui";

describe("Field", () => {
  it("ata la etiqueta al campo", () => {
    render(
      <Field label="Correo o usuario" id="identificador">
        <Input id="identificador" name="identificador" />
      </Field>,
    );

    // Sin la atadura, un lector de pantalla anuncia el campo sin decir qué se le pide, y
    // pulsar sobre el texto no enfoca el control.
    expect(screen.getByLabelText("Correo o usuario")).toBe(
      screen.getByRole("textbox", { name: "Correo o usuario" }),
    );
  });

  it("pinta la pista debajo cuando la hay, y nada cuando no", () => {
    const { rerender } = render(
      <Field label="Usuario" id="u" hint="Solo letras y números">
        <Input id="u" />
      </Field>,
    );
    expect(screen.getByText("Solo letras y números")).toBeVisible();

    rerender(
      <Field label="Usuario" id="u">
        <Input id="u" />
      </Field>,
    );
    expect(screen.queryByText("Solo letras y números")).not.toBeInTheDocument();
  });
});

describe("Alert", () => {
  it("anuncia los errores con `alert` y el resto con `status`", () => {
    const { rerender } = render(<Alert tipo="error">Credenciales incorrectas</Alert>);

    // `alert` interrumpe al lector de pantalla; `status` espera a que termine la frase
    // en curso. Un error que no interrumpe se pierde, y un aviso que interrumpe molesta.
    expect(screen.getByRole("alert")).toHaveTextContent("Credenciales incorrectas");

    for (const tipo of ["info", "exito", "aviso"] as const) {
      rerender(<Alert tipo={tipo}>Un aviso</Alert>);
      expect(screen.getByRole("status")).toHaveTextContent("Un aviso");
      expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    }
  });

  it("es informativo por defecto", () => {
    render(<Alert>Algo que contar</Alert>);

    expect(screen.getByRole("status")).toBeVisible();
  });
});

describe("Button", () => {
  it("es un botón de verdad, con su nombre accesible", () => {
    render(<Button>Entrar</Button>);

    expect(screen.getByRole("button", { name: "Entrar" })).toBeEnabled();
  });

  it("deja de ser pulsable cuando se deshabilita", () => {
    render(<Button disabled>Entrar</Button>);

    expect(screen.getByRole("button", { name: "Entrar" })).toBeDisabled();
  });

  it("conserva las clases propias además de las de su variante", () => {
    render(
      <Button variante="peligro" className="w-full">
        Borrar
      </Button>,
    );

    // Una variante que pisara la clase de quien la usa obligaría a `!important` en cada
    // sitio donde hace falta ajustar el ancho.
    expect(screen.getByRole("button")).toHaveClass("w-full");
  });
});

describe("EmptyState", () => {
  it("cuenta qué falta y deja sitio para la salida", () => {
    render(
      <EmptyState titulo="Hoy no toca ningún hábito" descripcion="Elige entre 3 y 5 hábitos.">
        <Button>Elegir hábitos</Button>
      </EmptyState>,
    );

    expect(screen.getByText("Hoy no toca ningún hábito")).toBeVisible();
    expect(screen.getByText("Elige entre 3 y 5 hábitos.")).toBeVisible();
    expect(screen.getByRole("button", { name: "Elegir hábitos" })).toBeVisible();
  });
});

describe("Skeleton", () => {
  it("no se lee en voz alta", () => {
    const { container } = render(<Skeleton className="h-8" />);

    // El estado de carga ya lo anuncia el navegador; un bloque gris repetido cinco veces
    // solo añade ruido.
    expect(container.firstElementChild).toHaveAttribute("aria-hidden", "true");
  });
});

describe("Badge", () => {
  it("pinta su contenido en los tres tonos", () => {
    for (const tono of ["neutro", "marca", "aviso"] as const) {
      const { unmount } = render(<Badge tono={tono}>Premium</Badge>);
      expect(screen.getByText("Premium")).toBeVisible();
      unmount();
    }
  });
});
