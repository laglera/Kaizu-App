/**
 * Lo que necesita cada test de componente antes de arrancar.
 *
 * `jest-dom` añade las aserciones que leen como lo que se quiere afirmar
 * (`toBeVisible`, `toHaveAccessibleName`) en vez de como una comprobación de propiedades
 * del DOM; y el `cleanup` desmonta lo montado entre tests, que sin él se acumula en el
 * mismo `document` y hace que un `getByRole` encuentre dos botones donde debería haber uno.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { afterEach } from "vitest";

afterEach(cleanup);
