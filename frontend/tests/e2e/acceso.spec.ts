/**
 * El vaivén de la sesión, de punta a punta.
 *
 * Aquí no se prueba la lógica de cada pieza —eso está en `tests/servidor`— sino que las
 * tres encajan: el proxy escribe cookies, la Server Action las guarda y la siguiente
 * navegación las encuentra. Es lo único que cierra el círculo, porque cada mitad puede
 * estar bien por separado y no entenderse con la otra: una cookie `secure` mal puesta, o
 * un `sameSite` que el navegador descarte, no fallan en ningún test unitario.
 */

import { expect, test } from "@playwright/test";

import { CUENTA, entrar, esperarAviso } from "./ayudas";

test("sin sesión, la raíz lleva a la pantalla de acceso", async ({ page }) => {
  await page.goto("/");

  await expect(page).toHaveURL(/\/entrar$/);
});

test("sin sesión, una pantalla de dentro recuerda a dónde se iba", async ({ page }) => {
  await page.goto("/habitos");

  await expect(page).toHaveURL(/\/entrar\?volver_a=%2Fhabitos$/);
});

test("entrar deja la sesión en cookies que el JavaScript no puede leer", async ({ page }) => {
  await entrar(page);

  await expect(page.getByRole("heading", { name: "Hola, Ana" })).toBeVisible();

  const cookies = await page.context().cookies();
  const access = cookies.find((c) => c.name === "kaizu_access");
  expect(access?.httpOnly).toBe(true);
  expect(access?.sameSite).toBe("Lax");
  // La comprobación de verdad: lo que ve el `document.cookie` de la página.
  expect(await page.evaluate(() => document.cookie)).not.toContain("kaizu_access");
});

test("una contraseña equivocada no deja pasar y lo dice", async ({ page }) => {
  await page.goto("/entrar");
  await page.getByLabel("Correo o usuario").fill(CUENTA.identificador);
  await page.getByLabel("Contraseña").fill("la-que-no-es");
  await page.getByRole("button", { name: "Entrar", exact: true }).click();

  await esperarAviso(page, "Credenciales incorrectas");
  await expect(page).toHaveURL(/\/entrar/);
  // Ninguna cookie de sesión.
  const nombres = (await page.context().cookies()).map((c) => c.name);
  expect(nombres).toEqual([]);
});

test("con sesión, la pantalla de acceso devuelve al dashboard", async ({ page }) => {
  await entrar(page);

  await page.goto("/entrar");

  await expect(page).toHaveURL(/\/dashboard$/);
});

test("el panel pinta el año, las tareas de hoy y el mes", async ({ page }) => {
  await entrar(page);

  await expect(
    page.getByRole("img", { name: /Resumen del último año: 2 días completos/ }),
  ).toBeVisible();
  await expect(page.getByRole("heading", { name: "Tareas de hoy" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "septiembre de 2026" })).toBeVisible();
  await expect(page.getByText("Correr 20 minutos")).toBeVisible();
  await expect(page.getByText("Leer 10 páginas")).toBeVisible();
});

test("la sesión se renueva sola cuando caduca el access y sigue vivo el refresh", async ({
  page,
}) => {
  await entrar(page);

  // Es lo que pasa media hora después: la cookie de acceso desaparece y la de refresh
  // sigue ahí. Sin la renovación del proxy, esto acabaría en /entrar.
  await page.context().clearCookies({ name: "kaizu_access" });
  await page.goto("/dashboard");

  await expect(page).toHaveURL(/\/dashboard$/);
  await expect(page.getByRole("heading", { name: "Hola, Ana" })).toBeVisible();
  const cookies = await page.context().cookies();
  expect(cookies.find((c) => c.name === "kaizu_access")).toBeDefined();
});

test("sin nada que renovar, se acaba en la pantalla de acceso", async ({ page }) => {
  await entrar(page);

  await page.context().clearCookies();
  await page.goto("/dashboard");

  await expect(page).toHaveURL(/\/entrar/);
});

test("tocar un día del calendario lo abre al lado, con lo que tiene agendado", async ({ page }) => {
  await entrar(page);
  await expect(page.getByText("Comprar pan")).toBeVisible();

  await page
    .getByRole("button", { name: "10 de septiembre: aún no ha llegado, 1 agendada" })
    .click();

  await expect(page.getByRole("heading", { name: "Tareas del día" })).toBeVisible();
  await expect(page.getByText("Llamar al dentista")).toBeVisible();
  await expect(page.getByText("Comprar pan")).toBeHidden();

  await page.getByRole("button", { name: "Agendar tarea" }).click();
  await expect(page.getByLabel("Nueva tarea")).toHaveAttribute(
    "placeholder",
    "Tarea para el 10 de septiembre",
  );
});

test("añadir una tarea la deja en hoy, y salir devuelve a la pantalla de acceso", async ({
  page,
}) => {
  await entrar(page);

  // La Server Action refresca el panel sin recargar la página.
  await page.getByRole("button", { name: "Añadir tarea" }).click();
  await page.getByLabel("Nueva tarea").fill("Regar las plantas");
  await page.getByRole("button", { name: "Añadir", exact: true }).click();
  await expect(page.getByText("«Regar las plantas» está en hoy")).toBeVisible();

  await page.getByText("Cuenta", { exact: true }).click();
  await page.getByRole("button", { name: "Salir" }).click();
  await page.waitForURL(/\/entrar/);
  await expect(page.getByRole("heading", { name: "Entrar" })).toBeVisible();
});
