/**
 * A dónde volver después de entrar, solo si es de aquí.
 *
 * `volver_a` llega en la URL de `/entrar`, y esa URL la puede escribir cualquiera. Sin
 * esta comprobación, `/entrar?volver_a=https://otra.web` es un enlace con el dominio de
 * Kaizu que, tras una contraseña correcta, deja a la persona en una copia de la pantalla
 * de acceso que le dice que la sesión ha caducado. Es la forma más barata de robar una
 * contraseña que ya se ha escrito una vez de buena fe.
 *
 * Se resuelve con `URL` en vez de mirar el primer carácter porque los navegadores leen
 * `//otra.web`, `/\otra.web` y `/<tab>/otra.web` como otro dominio, y enumerar a mano
 * esas variantes es perder contra la siguiente.
 */

const BASE = "http://kaizu.invalid";

export function destinoInterno(valor: string | null | undefined, porDefecto = "/dashboard") {
  if (!valor || !valor.startsWith("/")) return porDefecto;
  try {
    const url = new URL(valor, BASE);
    if (url.origin !== BASE) return porDefecto;
    return `${url.pathname}${url.search}${url.hash}`;
  } catch {
    return porDefecto;
  }
}

/**
 * Un enlace entre las dos pantallas de acceso que no pierde el destino por el camino.
 *
 * Quien abre una invitación sin cuenta pasa por /entrar, pulsa «Crear una» y se registra:
 * si el destino se queda en la primera pantalla, la invitación se pierde justo con la
 * persona que más la necesitaba, la que aún no conocía Kaizu.
 */
export function conDestino(ruta: string, volverA: string | undefined) {
  return volverA ? `${ruta}?volver_a=${encodeURIComponent(volverA)}` : ruta;
}
