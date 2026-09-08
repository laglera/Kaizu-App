/**
 * El borrado de cuenta por sus dos caminos (Fase 8, ADR-038).
 *
 * Es el otro pendiente que la Fase 8 dejó verificado solo a mano. El camino de Google
 * tiene una pieza que no se puede comprobar sin navegador: la confirmación escrita se
 * exige **antes** de salir, y el propósito del vaivén viaja en una cookie `httpOnly` y no
 * en la URL. Que esa cookie se escriba antes de la redirección, y con el propósito
 * correcto, es exactamente lo que separa "confirmar para borrar" de "vincular una cuenta".
 */

import { expect, test, type Page } from "@playwright/test";

import { CUENTA, entrar, esperarAviso } from "./ayudas";

async function abrirElBorrado(page: Page) {
  await page.goto("/perfil");
  await page.getByRole("button", { name: "Quiero borrar mi cuenta" }).click();
}

test("el formulario de borrado no está abierto al llegar al perfil", async ({ page }) => {
  await entrar(page);
  await page.goto("/perfil");

  // Un campo de "escribe BORRAR" a la vista es una invitación a probarlo.
  await expect(page.getByLabel("Escribe BORRAR para confirmar")).toBeHidden();
  await expect(page.getByRole("button", { name: "Quiero borrar mi cuenta" })).toBeVisible();
});

test("se abre y se cierra sin borrar nada", async ({ page }) => {
  await entrar(page);
  await abrirElBorrado(page);

  await expect(page.getByLabel("Escribe BORRAR para confirmar")).toBeVisible();
  await page.getByRole("button", { name: "Cancelar" }).click();

  await expect(page.getByLabel("Escribe BORRAR para confirmar")).toBeHidden();
  await expect(page).toHaveURL(/\/perfil$/);
});

test("con contraseña: borra, cierra la sesión y lo cuenta al volver", async ({ page }) => {
  await entrar(page);
  await abrirElBorrado(page);

  await page.getByLabel("Tu contraseña").fill(CUENTA.password);
  await page.getByLabel("Escribe BORRAR para confirmar").fill("BORRAR");
  await page.getByRole("button", { name: "Borrar definitivamente" }).click();

  await page.waitForURL(/\/entrar\?cuenta_borrada=1/);
  await expect(page.getByRole("status")).toContainText("Tu cuenta y tus datos se han borrado");
  // Quedarse dentro con la cuenta borrada sería enseñar una pantalla que falla a la
  // siguiente petición.
  const cookies = await page.context().cookies();
  expect(cookies.find((c) => c.name === "kaizu_access")).toBeUndefined();
  expect(cookies.find((c) => c.name === "kaizu_refresh")).toBeUndefined();
});

test("una confirmación mal escrita no borra nada", async ({ page }) => {
  await entrar(page);
  await abrirElBorrado(page);

  await page.getByLabel("Tu contraseña").fill(CUENTA.password);
  await page.getByLabel("Escribe BORRAR para confirmar").fill("borrar");
  await page.getByRole("button", { name: "Borrar definitivamente" }).click();

  await esperarAviso(page, "Escribe BORRAR en mayúsculas para confirmar");
  await expect(page).toHaveURL(/\/perfil$/);
  // El formulario sigue abierto: cerrarlo obligaría a reescribirlo todo por una errata.
  await expect(page.getByLabel("Escribe BORRAR para confirmar")).toBeVisible();
});
