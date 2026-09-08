/**
 * La barra de estado del juego.
 *
 * Sale en todas las pantallas con sesión y es donde se lee lo único que cambia el
 * comportamiento: cuánta vida queda y cuánto falta para el siguiente nivel. Las barras
 * llevan `role="meter"` con sus cifras porque un `div` con un ancho en porcentaje no dice
 * absolutamente nada a quien navega con lector de pantalla — y eso es justo lo que un
 * refactor de estilos rompe sin que se note.
 */

import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { Hud } from "@/components/Hud";
import type { GameRules, ProgresoNivel, UserMe } from "@/lib/types";

const USUARIO: UserMe = {
  id: 1,
  username: "ana",
  display_name: "Ana",
  avatar_url: null,
  bio: null,
  nivel: 4,
  racha_actual: 12,
  premium: false,
  email: "ana@ejemplo.es",
  email_verificado: true,
  timezone: "Europe/Madrid",
  fecha_nacimiento: "1990-05-01",
  xp_total: 640,
  hp_actual: "72",
  hp_max: 100,
  racha_maxima: 20,
  coins: 1250,
  escudos_racha: 0,
  estado_cuenta: "activa",
  es_admin: false,
  tiene_password: true,
  google_vinculado: false,
  consent_evidencia: true,
  consent_ia: false,
  tema: "kaizu",
  creado_en: "2026-01-01T00:00:00Z",
};

const REGLAS = {
  hp_low_threshold: 30,
  leagues: [
    { name: "Bronce", from_level: 1, to_level: 5 },
    { name: "Plata", from_level: 6, to_level: 10 },
  ],
} as GameRules;

const PROGRESO: ProgresoNivel = {
  nivel: 4,
  liga: "Bronce",
  xp_total: 640,
  xp_del_nivel: 40,
  xp_para_siguiente: 200,
};

function pintar(usuario: Partial<UserMe> = {}, progreso: ProgresoNivel | null = PROGRESO) {
  return render(<Hud usuario={{ ...USUARIO, ...usuario }} reglas={REGLAS} progreso={progreso} />);
}

describe("las cifras", () => {
  it("enseña nivel, vida, racha y monedas", () => {
    pintar();

    expect(screen.getByText("Nivel")).toBeVisible();
    expect(screen.getByText("72/100")).toBeVisible();
    expect(screen.getByText("12")).toBeVisible();
    expect(screen.getByText("1250")).toBeVisible();
  });

  it("agrupa las monedas como se hace en español", () => {
    pintar({ coins: 12500 });

    // Con el punto a partir de cinco cifras, no de cuatro: `toLocaleString("es-ES")` ya
    // lo sabe, y escribir el separador a mano lo pondría donde no toca.
    expect(screen.getByText("12.500")).toBeVisible();
  });

  it("concuerda el día en singular", () => {
    const { rerender } = pintar({ racha_actual: 1 });
    expect(screen.getByText("día")).toBeVisible();

    rerender(<Hud usuario={{ ...USUARIO, racha_actual: 2 }} reglas={REGLAS} progreso={PROGRESO} />);
    expect(screen.getByText("días")).toBeVisible();
  });

  it("solo nombra los escudos cuando hay alguno", () => {
    const { rerender } = pintar({ escudos_racha: 0 });
    expect(screen.queryByText(/escudo/)).not.toBeInTheDocument();

    rerender(
      <Hud usuario={{ ...USUARIO, escudos_racha: 2 }} reglas={REGLAS} progreso={PROGRESO} />,
    );
    expect(screen.getByText("2 escudo(s)")).toBeVisible();
  });
});

describe("las barras", () => {
  it("dicen su valor y su máximo, no solo un ancho en porcentaje", () => {
    pintar();

    const vida = screen.getByRole("meter", { name: "Puntos de vida" });
    expect(vida).toHaveAttribute("aria-valuenow", "72");
    expect(vida).toHaveAttribute("aria-valuemax", "100");
    expect(vida).toHaveAttribute("aria-valuemin", "0");
  });

  it("la de progreso cuenta el XP del nivel, no el total", () => {
    pintar();

    const progreso = screen.getByRole("meter", { name: "Progreso al siguiente nivel" });
    expect(progreso).toHaveAttribute("aria-valuenow", "40");
    expect(progreso).toHaveAttribute("aria-valuemax", "200");
    expect(screen.getByText("40/200 XP")).toBeVisible();
    expect(screen.getByText("Nivel 4 → 5")).toBeVisible();
  });

  it("no pinta la de progreso al llegar al tope de nivel", () => {
    // `xp_para_siguiente` a cero es el nivel máximo: una barra que nunca se llena ahí
    // sería una promesa falsa.
    pintar({}, { ...PROGRESO, xp_para_siguiente: 0 });

    expect(
      screen.queryByRole("meter", { name: "Progreso al siguiente nivel" }),
    ).not.toBeInTheDocument();
  });

  it("no se sale de rango con datos raros", () => {
    pintar({ hp_actual: "150", hp_max: 100 });

    const vida = screen.getByRole("meter", { name: "Puntos de vida" });
    // El ancho se recorta al 100%; el valor anunciado sigue siendo el real, que es lo
    // que hay que arreglar en el backend si aparece.
    expect(vida.firstElementChild).toHaveStyle({ width: "100%" });
  });

  it("no divide entre cero si el máximo viene a cero", () => {
    pintar({ hp_actual: "0", hp_max: 0 });

    expect(screen.getByRole("meter", { name: "Puntos de vida" }).firstElementChild).toHaveStyle({
      width: "0%",
    });
  });
});

describe("la cuenta a cero de vida", () => {
  it("dice que está bloqueada y a dónde ir", () => {
    pintar({ hp_actual: "0" });

    expect(screen.getByText(/Tu cuenta está bloqueada/)).toBeVisible();
    expect(screen.getByRole("link", { name: "Así se recupera" })).toHaveAttribute(
      "href",
      "/bloqueado",
    );
  });

  it("no avisa mientras quede algo de vida", () => {
    pintar({ hp_actual: "1" });

    expect(screen.queryByText(/Tu cuenta está bloqueada/)).not.toBeInTheDocument();
  });
});

describe("la liga", () => {
  it("usa la que dice el progreso cuando viene", () => {
    pintar({}, { ...PROGRESO, liga: "Plata" });

    expect(screen.getByText("Plata")).toBeVisible();
  });

  it("la deduce del nivel si no hay progreso", () => {
    // Ocurre en las pantallas que pintan el HUD sin haber pedido el progreso.
    pintar({ nivel: 7 }, null);

    expect(screen.getByText("Plata")).toBeVisible();
  });

  it("no inventa una liga si el nivel no cae en ninguna", () => {
    pintar({ nivel: 99 }, null);

    expect(screen.queryByText("Bronce")).not.toBeInTheDocument();
    expect(screen.queryByText("Plata")).not.toBeInTheDocument();
  });
});

describe("sin las reglas del backend", () => {
  it("se pinta igual: el HUD no puede desaparecer porque falle una llamada auxiliar", () => {
    render(<Hud usuario={USUARIO} reglas={null} progreso={PROGRESO} />);

    expect(screen.getByText("72/100")).toBeVisible();
    expect(screen.getByRole("meter", { name: "Puntos de vida" })).toBeVisible();
  });
});
