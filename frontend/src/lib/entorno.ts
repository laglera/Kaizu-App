/**
 * Las variables del entorno que el frontend necesita, resueltas en un solo sitio.
 *
 * Existe por un fallo concreto: la dirección de la API estaba escrita tres veces —en el
 * cliente, en la política de contenido y en el proxy— cada una con su propio
 * `?? "http://localhost:8000"`. Tres copias de un valor por defecto que nadie mira son
 * tres formas de acabar apuntando a un sitio donde no hay nada, y la avería no se ve al
 * arrancar sino cuando alguien intenta entrar.
 *
 * Y hay un modo de fallo peor que ese. La CSP declara a qué servidor puede hablar el
 * navegador y el cliente decide a cuál habla de verdad: si las dos copias divergen, la
 * aplicación arranca, se pinta entera y las peticiones se quedan bloqueadas por la
 * política sin más rastro que una línea en la consola del navegador. Que las tres lean de
 * aquí lo convierte en imposible por construcción, no por que nadie se despiste.
 */

/**
 * Dónde vive la API.
 *
 * En desarrollo cae en el puerto de `.env.example`, para que un `git clone` seguido de
 * `npm run dev` funcione sin configurar nada. En producción no hay valor por defecto
 * razonable —`localhost` allí es la garantía de que nada funciona— así que falta la
 * variable y el build se para en vez de publicar una aplicación que no puede hablar con
 * su servidor.
 */
function urlDeLaApi(): string {
  const declarada = process.env.NEXT_PUBLIC_API_URL;
  if (declarada) return declarada;

  if (process.env.NODE_ENV === "production") {
    throw new Error(
      "Falta NEXT_PUBLIC_API_URL. Es la dirección de la API y se incrusta en el build, " +
        "así que hay que darla al compilar y no al arrancar. Ver DEPLOY.md.",
    );
  }

  // El aviso importa tanto como el valor: el fallo que esto evita es tener el `.env`
  // apuntando a un puerto y el frontend a otro, que no da error hasta que alguien
  // intenta entrar y ve que no se puede contactar con un servidor que sí está.
  console.warn(
    "[entorno] NEXT_PUBLIC_API_URL no está definida; se usa http://localhost:8000. " +
      "Si tu .env tiene otro API_PORT, cópialo a frontend/.env.local o no coincidirán.",
  );
  return "http://localhost:8000";
}

export const API_URL = urlDeLaApi();
