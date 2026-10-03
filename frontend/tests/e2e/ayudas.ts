/**
 * Lo que comparten los tests de navegador.
 *
 * Entrar en la aplicación es el primer paso de casi todos, y el aviso de error tiene una
 * trampa que conviene resolver en un solo sitio: Next mantiene su propio anunciador de
 * rutas con `role="alert"`, así que buscar ese rol a secas encuentra dos elementos y
 * falla por ambigüedad en vez de por lo que se estaba probando.
 */

import { expect, type Locator, type Page } from "@playwright/test";

/** Las cuentas que sirve `api-de-mentira.mjs`. */
export const CUENTA = { identificador: "ana", password: "s3cr3ta-de-prueba" };
/** La de quien abrió su cuenta con Google y nunca se puso contraseña. */
export const CUENTA_GOOGLE = { identificador: "gonzalo", password: "s3cr3ta-de-prueba" };

export async function entrar(page: Page, cuenta = CUENTA): Promise<void> {
  await page.goto("/entrar");
  await page.getByLabel("Correo o usuario").fill(cuenta.identificador);
  await page.getByLabel("Contraseña").fill(cuenta.password);
  await page.getByRole("button", { name: "iniciar sesión", exact: true }).click();
  await page.waitForURL("**/dashboard");
}

/** El aviso que dice eso, distinguido del anunciador de rutas de Next. */
export function aviso(page: Page, texto: string): Locator {
  return page.getByRole("alert").filter({ hasText: texto });
}

/** Afirma que la pantalla enseña ese error. */
export async function esperarAviso(page: Page, texto: string): Promise<void> {
  await expect(aviso(page, texto)).toBeVisible();
}

/**
 * El HTML tal y como sale del servidor.
 *
 * Hace falta para mirar los nonce: el navegador los borra del DOM en cuanto termina de
 * parsear —es una defensa deliberada, para que un CSS que lea atributos no pueda
 * filtrarlos— así que en la página ya no están y hay que leerlos de la respuesta.
 */
export async function htmlDe(page: Page, ruta: string): Promise<{ html: string; csp: string }> {
  const respuesta = await page.goto(ruta);
  return {
    html: await respuesta!.text(),
    csp: respuesta!.headers()["content-security-policy"] ?? "",
  };
}

/**
 * Abre el borrado de cuenta desde el menú de la cuenta, que es donde vive desde que el
 * panel es la única pantalla (ADR-044). Son tres desplegables: el menú, la sección de
 * borrar, y el botón que enseña el formulario.
 */
export async function abrirElBorrado(page: Page): Promise<void> {
  await page.goto("/dashboard");
  await page.getByText("Cuenta", { exact: true }).click();
  await page.getByText("Borrar mi cuenta", { exact: true }).click();
  await page.getByRole("button", { name: "Quiero borrar mi cuenta" }).click();
}
