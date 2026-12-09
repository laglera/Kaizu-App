/**
 * Los formularios de acceso y el de borrado de cuenta.
 *
 * Las Server Actions se sustituyen por dobles: lo que se prueba aquí es la mitad de
 * cliente —qué campos hay, qué se manda, qué se pinta mientras la acción está en curso—
 * y no lo que la acción hace con ello, que ya tiene su propia suite en `tests/servidor`.
 */

import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

/**
 * Los dobles de las acciones. Se declaran fuera del `vi.mock` porque su fábrica se iza
 * por encima de los imports y no puede cerrar sobre nada declarado después.
 */
const acciones = vi.hoisted(() => ({
  entrar: vi.fn(async (..._args: unknown[]): Promise<Record<string, string>> => ({})),
  entrarComoDev: vi.fn(async () => ({})),
  entrarConGoogle: vi.fn(async () => ({})),
  borrarCuenta: vi.fn(async () => ({})),
  borrarCuentaConGoogle: vi.fn(async () => ({})),
  crearCuenta: vi.fn(async (..._args: unknown[]) => ({
    error: "Ese nombre de usuario ya está cogido",
  })),
}));

vi.mock("@/lib/actions/auth", () => acciones);
vi.mock("@/lib/actions/profile", () => acciones);

const { BorrarCuenta } = await import("@/components/forms/BorrarCuenta");
const { LoginForm } = await import("@/components/forms/LoginForm");
const { SignupForm } = await import("@/components/forms/SignupForm");

/** Los campos que llegaron a la acción en su última llamada. */
function enviado(accion: { mock: { calls: unknown[][] } }): Record<string, string> {
  const datos = accion.mock.calls.at(-1)![1] as FormData;
  return Object.fromEntries([...datos.entries()].map(([k, v]) => [k, String(v)]));
}

beforeEach(() => {
  for (const doble of Object.values(acciones)) doble.mockClear();
});

describe("el formulario de entrar", () => {
  it("manda lo escrito a la acción", async () => {
    render(<LoginForm />);

    await userEvent.type(screen.getByLabelText("Correo o usuario"), "ana");
    await userEvent.type(screen.getByLabelText("Contraseña"), "s3cr3ta");
    await userEvent.click(screen.getByRole("button", { name: "Entrar" }));

    await waitFor(() => expect(acciones.entrar).toHaveBeenCalled());
    expect(enviado(acciones.entrar)).toMatchObject({
      identificador: "ana",
      password: "s3cr3ta",
    });
  });

  it("con la contraseña mal, el usuario sigue escrito y la contraseña no", async () => {
    acciones.entrar.mockResolvedValueOnce({
      error: "Credenciales incorrectas",
      identificador: "ana",
    });
    render(<LoginForm />);

    await userEvent.type(screen.getByLabelText("Correo o usuario"), "ana");
    await userEvent.type(screen.getByLabelText("Contraseña"), "mal");
    await userEvent.click(screen.getByRole("button", { name: "Entrar" }));

    expect(await screen.findByText("Credenciales incorrectas")).toBeInTheDocument();
    expect(screen.getByLabelText("Correo o usuario")).toHaveValue("ana");
    expect(screen.getByLabelText("Contraseña")).toHaveValue("");
  });

  it("arrastra el destino al que se iba antes de que le pidieran identificarse", async () => {
    render(<LoginForm volverA="/clan" />);

    await userEvent.type(screen.getByLabelText("Correo o usuario"), "ana");
    await userEvent.type(screen.getByLabelText("Contraseña"), "x");
    await userEvent.click(screen.getByRole("button", { name: "Entrar" }));

    await waitFor(() => expect(enviado(acciones.entrar)).toMatchObject({ volver_a: "/clan" }));
  });

  it("no pierde el destino si la persona aún no tiene cuenta y va a crearla", () => {
    // El camino de quien abre un enlace sin cuenta: /entrar → «Crea una cuenta».
    render(<LoginForm volverA="/companero/invitacion/abc" />);

    expect(screen.getByRole("link", { name: "Crea una cuenta" })).toHaveAttribute(
      "href",
      "/crear-cuenta?volver_a=%2Fcompanero%2Finvitacion%2Fabc",
    );
  });

  it("esconde la contraseña y deja que el gestor rellene la que toca", () => {
    render(<LoginForm />);

    const password = screen.getByLabelText("Contraseña");
    expect(password).toHaveAttribute("type", "password");
    expect(password).toHaveAttribute("autocomplete", "current-password");
    expect(screen.getByLabelText("Correo o usuario")).toHaveAttribute("autocomplete", "username");
  });

  it("pinta como error lo que vuelva mal de Google", () => {
    render(<LoginForm error="Esa autorización no salió de este navegador." />);

    expect(screen.getByRole("alert")).toHaveTextContent(
      "Esa autorización no salió de este navegador.",
    );
  });

  it("pinta como aviso, no como error, lo que salió bien", () => {
    render(<LoginForm aviso="Contraseña actualizada. Entra con la nueva." />);

    expect(screen.getByRole("status")).toHaveTextContent("Contraseña actualizada");
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("solo ofrece Google si este servidor lo tiene", () => {
    const { rerender } = render(<LoginForm google={false} />);
    // Un botón que lleva a un 409 es peor que no tener botón.
    expect(screen.queryByRole("button", { name: /Google/ })).not.toBeInTheDocument();

    rerender(<LoginForm google />);
    expect(screen.getByRole("button", { name: /Continuar con Google/ })).toBeVisible();
  });

  it("solo ofrece el atajo de desarrollo cuando la página lo pide", () => {
    const { rerender } = render(<LoginForm accesoDev={false} />);
    expect(screen.queryByRole("button", { name: "Entrar como dev" })).not.toBeInTheDocument();

    rerender(<LoginForm accesoDev />);
    expect(screen.getByRole("button", { name: "Entrar como dev" })).toBeVisible();
  });

  it("mantiene los dos formularios separados: el atajo no dispara el de arriba", async () => {
    render(<LoginForm accesoDev />);

    await userEvent.click(screen.getByRole("button", { name: "Entrar como dev" }));

    await waitFor(() => expect(acciones.entrarComoDev).toHaveBeenCalled());
    expect(acciones.entrar).not.toHaveBeenCalled();
  });

  it("lleva a recuperar la contraseña y a crear cuenta", () => {
    render(<LoginForm />);

    expect(screen.getByRole("link", { name: "¿Has olvidado la contraseña?" })).toHaveAttribute(
      "href",
      "/recuperar-password",
    );
    expect(screen.getByRole("link", { name: "Crea una cuenta" })).toHaveAttribute(
      "href",
      "/crear-cuenta",
    );
  });
});

describe("el formulario de alta", () => {
  it("si el servidor la rechaza, no hay que rellenar nada otra vez", async () => {
    render(<SignupForm minLength={8} edadMinima={16} />);

    await userEvent.type(screen.getByLabelText("Correo"), "ana@ejemplo.es");
    await userEvent.type(screen.getByLabelText("Usuario"), "dev");
    await userEvent.type(screen.getByLabelText("Fecha de nacimiento"), "1990-01-01");
    await userEvent.type(screen.getByLabelText("Contraseña"), "una-clave-larga");
    await userEvent.type(screen.getByLabelText("Repite la contraseña"), "una-clave-larga");
    const casillas = screen.getAllByRole("checkbox");
    for (const casilla of casillas) await userEvent.click(casilla);
    await userEvent.click(screen.getByRole("button", { name: /crear/i }));

    expect(await screen.findByText("Ese nombre de usuario ya está cogido")).toBeInTheDocument();
    expect(screen.getByLabelText("Correo")).toHaveValue("ana@ejemplo.es");
    expect(screen.getByLabelText("Usuario")).toHaveValue("dev");
    expect(screen.getByLabelText("Fecha de nacimiento")).toHaveValue("1990-01-01");
    expect(screen.getByLabelText("Contraseña")).toHaveValue("una-clave-larga");
    for (const casilla of casillas) expect(casilla).toBeChecked();
  });
});

describe("borrar la cuenta", () => {
  it("no enseña el formulario hasta que se pide", async () => {
    render(<BorrarCuenta tienePassword />);

    // Un campo de "escribe BORRAR" visible de entrada en el perfil es una invitación a
    // probarlo.
    expect(screen.queryByLabelText("Escribe BORRAR para confirmar")).not.toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "Quiero borrar mi cuenta" }));

    expect(screen.getByLabelText("Escribe BORRAR para confirmar")).toBeVisible();
  });

  it("se puede cerrar sin borrar nada", async () => {
    render(<BorrarCuenta tienePassword />);
    await userEvent.click(screen.getByRole("button", { name: "Quiero borrar mi cuenta" }));

    await userEvent.click(screen.getByRole("button", { name: "Cancelar" }));

    expect(screen.queryByLabelText("Escribe BORRAR para confirmar")).not.toBeInTheDocument();
    expect(acciones.borrarCuenta).not.toHaveBeenCalled();
  });

  it("pide la contraseña a quien la tiene", async () => {
    render(<BorrarCuenta tienePassword />);
    await userEvent.click(screen.getByRole("button", { name: "Quiero borrar mi cuenta" }));

    await userEvent.type(screen.getByLabelText("Tu contraseña"), "s3cr3ta");
    await userEvent.type(screen.getByLabelText("Escribe BORRAR para confirmar"), "BORRAR");
    await userEvent.click(screen.getByRole("button", { name: "Borrar definitivamente" }));

    await waitFor(() => expect(acciones.borrarCuenta).toHaveBeenCalled());
    expect(enviado(acciones.borrarCuenta)).toMatchObject({
      password: "s3cr3ta",
      confirmacion: "BORRAR",
    });
  });

  it("no pide contraseña a quien entró con Google, y explica a dónde va", async () => {
    render(<BorrarCuenta tienePassword={false} />);
    await userEvent.click(screen.getByRole("button", { name: "Quiero borrar mi cuenta" }));

    // Es el arreglo del ADR-038: antes, este grupo tenía que inventarse una contraseña
    // para poder ejercer un derecho del RGPD.
    expect(screen.queryByLabelText("Tu contraseña")).not.toBeInTheDocument();
    expect(screen.getByText(/te llevaremos allí para confirmar que eres tú/)).toBeVisible();
  });

  it("exige la confirmación escrita también en el camino de Google", async () => {
    render(<BorrarCuenta tienePassword={false} />);
    await userEvent.click(screen.getByRole("button", { name: "Quiero borrar mi cuenta" }));

    // Al volver de Google ya no habría dónde pedirla.
    await userEvent.type(screen.getByLabelText("Escribe BORRAR para confirmar"), "BORRAR");
    await userEvent.click(screen.getByRole("button", { name: "Confirmar con Google y borrar" }));

    await waitFor(() => expect(acciones.borrarCuentaConGoogle).toHaveBeenCalled());
    expect(enviado(acciones.borrarCuentaConGoogle)).toMatchObject({ confirmacion: "BORRAR" });
    expect(acciones.borrarCuenta).not.toHaveBeenCalled();
  });

  it("llama a una acción o a la otra, nunca a las dos", async () => {
    render(<BorrarCuenta tienePassword />);
    await userEvent.click(screen.getByRole("button", { name: "Quiero borrar mi cuenta" }));

    await userEvent.type(screen.getByLabelText("Tu contraseña"), "x");
    await userEvent.type(screen.getByLabelText("Escribe BORRAR para confirmar"), "BORRAR");
    await userEvent.click(screen.getByRole("button", { name: "Borrar definitivamente" }));

    await waitFor(() => expect(acciones.borrarCuenta).toHaveBeenCalled());
    expect(acciones.borrarCuentaConGoogle).not.toHaveBeenCalled();
  });

  it("enseña el error de la acción sin cerrar el formulario", async () => {
    acciones.borrarCuenta.mockResolvedValueOnce({
      error: "Escribe BORRAR en mayúsculas para confirmar",
    });
    render(<BorrarCuenta tienePassword />);
    await userEvent.click(screen.getByRole("button", { name: "Quiero borrar mi cuenta" }));

    await userEvent.type(screen.getByLabelText("Tu contraseña"), "x");
    await userEvent.type(screen.getByLabelText("Escribe BORRAR para confirmar"), "borrar");
    await userEvent.click(screen.getByRole("button", { name: "Borrar definitivamente" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Escribe BORRAR en mayúsculas para confirmar",
    );
    // Cerrarlo obligaría a volver a abrirlo y reescribirlo todo por una errata.
    expect(screen.getByLabelText("Escribe BORRAR para confirmar")).toBeVisible();
  });
});

describe("el botón de envío", () => {
  it("se apaga y lo dice mientras la acción está en curso", async () => {
    const { SubmitButton } = await import("@/components/forms/SubmitButton");
    const { rerender } = render(<SubmitButton pending={false}>Entrar</SubmitButton>);

    expect(screen.getByRole("button", { name: "Entrar" })).toBeEnabled();

    rerender(<SubmitButton pending>Entrar</SubmitButton>);

    // Entre pulsar y que la Server Action conteste no pasa nada más en pantalla: sin
    // esto la aplicación parece colgada y se pulsa dos veces.
    const boton = screen.getByRole("button", { name: "Un momento…" });
    expect(boton).toBeDisabled();
    expect(boton).toHaveAttribute("type", "submit");
  });
});
