/**
 * La raíz no tiene contenido propio: `proxy.ts` la redirige al dashboard o a la pantalla
 * de acceso antes de que llegue aquí. Existe para que la ruta `/` no sea un 404 si
 * alguna vez el proxy deja de cubrirla.
 */
import { redirect } from "next/navigation";

export default function Home() {
  redirect("/entrar");
}
