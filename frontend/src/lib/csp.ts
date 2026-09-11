/**
 * La política de seguridad de contenido (Fase 8, ADR-037).
 *
 * De todas las cabeceras de seguridad esta es la única que hay que pensar, porque es la
 * única que puede romper la aplicación: dice qué se permite cargar y ejecutar, y todo lo
 * que no esté declarado deja de funcionar sin previo aviso. Por eso vive en su propio
 * fichero, comentada directiva a directiva, y no como una cadena larga escondida en la
 * configuración.
 *
 * Lo que compra: si algún día entra HTML ajeno por un nombre de usuario, una nota o un
 * mensaje del tablón, el navegador se niega a ejecutar lo que traiga. Kaizu escapa esas
 * entradas —React lo hace por defecto—, pero la CSP es lo que sigue en pie el día que un
 * `dangerouslySetInnerHTML` se cuele en una revisión.
 *
 * El nonce es la pieza central: un número al azar por petición que se pone en la cabecera
 * y en los scripts propios. Next lo lee de aquí y se lo pone a los suyos. Un script
 * inyectado no puede adivinarlo, y sin él no se ejecuta.
 */

import { API_URL } from "./entorno";

// Dónde vive la API: la CSP tiene que dejar salir las peticiones hacia ella, y hacia el
// mismo sitio al que el cliente las manda. Por eso el valor se lee de `entorno.ts` y no
// de la variable directamente: dos lecturas son dos oportunidades de discrepar, y cuando
// discrepan el navegador bloquea las peticiones sin que nada más falle.

/**
 * De dónde llegan las fotos y los vídeos de evidencia.
 *
 * No es la API: son URLs firmadas del bucket, que apuntan al proveedor de almacenamiento
 * y no se conocen hasta que hay uno contratado. Sin declarar, se acepta cualquier origen
 * `https:`, que para imágenes es un riesgo pequeño —lo que se filtra es que se ha pedido
 * una URL— y evita que la evidencia deje de verse en un despliegue por olvidar una
 * variable. Con ella declarada, la política se cierra a ese origen y a ninguno más.
 *
 * En desarrollo, sin declarar, se añade `http://localhost:*`: el almacenamiento de
 * `make up` es un MinIO en `http://localhost:9000`, y con solo `https:` la foto recién
 * subida no se veía nunca en local.
 */
const MEDIA_ORIGIN = process.env.NEXT_PUBLIC_MEDIA_ORIGIN ?? "";

export function politica(nonce: string, desarrollo: boolean): string {
  const media = MEDIA_ORIGIN || (desarrollo ? "https: http://localhost:*" : "https:");

  const directivas = [
    // Todo lo que no tenga regla propia: solo de aquí.
    `default-src 'self'`,

    // `strict-dynamic` es lo que hace esto llevadero: en vez de mantener una lista de
    // rutas de scripts que cambia con cada build, se confía en los que llevan el nonce y
    // en lo que ellos carguen. Los chunks de Next los pide su propio bootstrap, así que
    // heredan la confianza sin declararlos uno a uno.
    //
    // `unsafe-eval` solo en desarrollo: el refresco en caliente compila en el navegador y
    // no arranca sin él. En producción no está, que es donde importa.
    `script-src 'self' 'nonce-${nonce}' 'strict-dynamic' ${desarrollo ? "'unsafe-eval'" : ""}`,

    // Los estilos sí llevan `unsafe-inline`, y es una concesión consciente. React escribe
    // los `style={{...}}` de los componentes como atributos inline y no hay forma de
    // ponerles un nonce; con la directiva estricta, media interfaz se pinta sin colores.
    // Lo que se pierde es pequeño: un atacante que solo puede inyectar CSS puede afear la
    // página o tapar un botón, no ejecutar código ni leer la sesión.
    `style-src 'self' 'unsafe-inline'`,

    // `blob:` es la vista previa de la foto que se acaba de elegir, antes de subirla;
    // `data:` son los iconos incrustados.
    `img-src 'self' blob: data: ${media}`,
    `media-src 'self' blob: ${media}`,

    `font-src 'self' data:`,

    // A dónde puede hablar el navegador. La API y nada más: es la directiva que convierte
    // un XSS en un incordio en lugar de en una fuga de datos, porque el script inyectado
    // no tiene a dónde mandar lo que robe.
    `connect-src 'self' ${API_URL}`,

    // El pago ocurre navegando a Stripe, no dentro de un marco (ADR-030). Nada de lo que
    // hace Kaizu necesita empotrar una página ajena.
    `frame-src 'none'`,
    // Y Kaizu tampoco se deja empotrar: es la versión moderna de `X-Frame-Options`, y la
    // que impide montar una copia de la pantalla de acceso dentro de otra web.
    `frame-ancestors 'none'`,

    `object-src 'none'`,
    // Sin esto, una inyección puede cambiar la base de las URLs relativas y hacer que
    // todos los scripts de la página se pidan a otro servidor.
    `base-uri 'self'`,
    // Los formularios solo pueden enviarse a Kaizu: un formulario de contraseña
    // reapuntado a un tercero es la forma más barata de robar credenciales.
    `form-action 'self'`,
    `worker-src 'self'`,
    `manifest-src 'self'`,
  ];

  // En producción, cualquier recurso pedido por `http://` se reintenta por `https://` en
  // vez de fallar. En local no, donde todo es http a propósito.
  if (!desarrollo) directivas.push("upgrade-insecure-requests");

  return directivas.map((d) => d.trim().replace(/\s+/g, " ")).join("; ");
}
