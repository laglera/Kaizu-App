/**
 * Entrar con Google y borrarse sin tener contraseña (Fase 7 y ADR-038).
 *
 * Este es el caso que la Fase 8 arregló: quien abrió su cuenta con Google no tiene
 * ninguna contraseña, y hasta entonces el borrado la exigía — un derecho del RGPD detrás
 * de un trámite imposible. Lo que solo se puede comprobar con un navegador es dónde
 * acaba el vaivén y qué cookie queda escrita al salir: el propósito viaja en una cookie
 * `httpOnly` y no en la URL, porque en la URL lo podría cambiar quien pegase el enlace, y
 * eso es la diferencia entre vincular una cuenta y borrarla.
 */

import { expect, test, type Page } from "@playwright/test";

import { CUENTA_GOOGLE, entrar, esperarAviso } from "./ayudas";

async function abrirElBorrado(page: Page) {
  await page.goto("/perfil");
  await page.getByRole("button", { name: "Quiero borrar mi cuenta" }).click();
}

test("la pantalla de acceso ofrece Google cuando el servidor lo tiene", async ({ page }) => {
  await page.goto("/entrar");

  // Lo decide el backend y no una variable del frontend: un botón que lleva a un 409 es
  // peor que no tener botón.
  await expect(page.getByRole("button", { name: /Continuar con Google/ })).toBeVisible();
});

test("entrar con Google guarda el state en una cookie que la página no puede leer", async ({
  page,
}) => {
  await page.goto("/entrar");

  await page.getByRole("button", { name: /Continuar con Google/ }).click();
  // La API de mentira devuelve un destino de este mismo servidor en vez de Google.
  await page.waitForURL(/google-de-mentira\?flujo=entrar/);

  const state = (await page.context().cookies()).find((c) => c.name === "kaizu_oauth_state");
  // Un `state` legible desde la página deja de atar la vuelta al navegador que empezó,
  // que es lo único para lo que existe.
  expect(state?.httpOnly).toBe(true);
  expect(state?.value).toContain("entrar");
  expect(await page.evaluate(() => document.cookie)).not.toContain("kaizu_oauth_state");
});

test("sin contraseña, el perfil no ofrece cambiarla", async ({ page }) => {
  await entrar(page, CUENTA_GOOGLE);
  await page.goto("/perfil");

  // Cambiar la contraseña solo tiene sentido si hay una: quien entró con Google se pone
  // la primera desde la tarjeta de acceso.
  await expect(page.getByRole("heading", { name: "Tu perfil" })).toBeVisible();
  await expect(page.getByLabel("Contraseña actual")).toBeHidden();
});

test("sin contraseña, el borrado no la pide y explica a dónde va", async ({ page }) => {
  await entrar(page, CUENTA_GOOGLE);
  await abrirElBorrado(page);

  await expect(page.getByLabel("Tu contraseña")).toBeHidden();
  await expect(page.getByText(/te llevaremos allí para confirmar que eres tú/)).toBeVisible();
  await expect(page.getByRole("button", { name: "Confirmar con Google y borrar" })).toBeVisible();
});

test("la confirmación escrita se exige antes de salir hacia Google", async ({ page }) => {
  await entrar(page, CUENTA_GOOGLE);
  await abrirElBorrado(page);

  await page.getByLabel("Escribe BORRAR para confirmar").fill("borrar");
  await page.getByRole("button", { name: "Confirmar con Google y borrar" }).click();

  // Al volver de Google ya no habría formulario donde pedirla.
  await esperarAviso(page, "Escribe BORRAR en mayúsculas para confirmar");
  await expect(page).toHaveURL(/\/perfil$/);
  expect(
    (await page.context().cookies()).find((c) => c.name === "kaizu_oauth_state"),
  ).toBeUndefined();
});

test("confirmado, sale hacia Google con el propósito en la cookie y la sesión en pie", async ({
  page,
}) => {
  await entrar(page, CUENTA_GOOGLE);
  await abrirElBorrado(page);

  await page.getByLabel("Escribe BORRAR para confirmar").fill("BORRAR");
  await page.getByRole("button", { name: "Confirmar con Google y borrar" }).click();
  await page.waitForURL(/google-de-mentira\?flujo=confirmar/);

  const cookies = await page.context().cookies();
  expect(cookies.find((c) => c.name === "kaizu_oauth_state")?.value).toContain("confirmar");
  // Aquí todavía no se ha borrado nada, y la sesión hace falta para volver e
  // identificarse: la cuenta se borra al volver, en `/perfil/google`.
  expect(cookies.find((c) => c.name === "kaizu_access")).toBeDefined();
});
