import { type FormEvent, startTransition } from "react";

/**
 * Envía un formulario a su acción sin que React lo vacíe al terminar.
 *
 * Con `<form action={…}>`, React restablece el formulario cuando acaba la acción, haya ido
 * bien o no. Para un formulario que se rechaza —un usuario ya cogido en el alta— eso
 * significa volver a escribirlo todo y volver a marcar las casillas. Enviado desde
 * `onSubmit`, el formulario se queda como estaba y el `pending` de `useActionState` sigue
 * funcionando, porque la acción se lanza dentro de una transición.
 *
 * Lo que se pierde es el envío antes de que cargue el JavaScript; solo vale para
 * formularios que ya pasaban por una función de cliente y no lo tenían. El de entrar sí lo
 * tiene, y conserva lo escrito de otra forma: la acción devuelve el usuario y vuelve como
 * `defaultValue`.
 */
export function enviarSinVaciar(accion: (datos: FormData) => void) {
  return (evento: FormEvent<HTMLFormElement>) => {
    evento.preventDefault();
    const datos = new FormData(evento.currentTarget);
    startTransition(() => accion(datos));
  };
}
