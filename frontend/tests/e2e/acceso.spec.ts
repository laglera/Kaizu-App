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
  expect(await page.context().cookies()).toEqual([]);
});

test("con sesión, la pantalla de acceso devuelve al dashboard", async ({ page }) => {
  await entrar(page);

  await page.goto("/entrar");

  await expect(page).toHaveURL(/\/dashboard$/);
});

test("el dashboard pinta el estado del juego", async ({ page }) => {
  await entrar(page);

  await expect(page.getByRole("meter", { name: "Puntos de vida" })).toHaveAttribute(
    "aria-valuenow",
    "72",
  );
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

test("la boleta compartida se abre sin sesión", async ({ page }) => {
  const respuesta = await page.goto("/b/codigo-que-no-existe");

  // Lo que importa es que no redirige a /entrar: que ese código no exista es otra cosa,
  // y la pantalla que sale es la del 404 de la aplicación.
  expect(page.url()).not.toContain("/entrar");
  expect(respuesta!.status()).toBeLessThan(500);
});
