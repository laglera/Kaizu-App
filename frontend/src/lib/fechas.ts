/**
 * Fechas de calendario en texto, para frases.
 *
 * Las fechas que manda la API son días locales en ISO (`2026-09-11`), sin hora ni zona.
 * Se leen como UTC a propósito: leídas en la zona del servidor, en cualquier huso al
 * oeste de Greenwich se convertirían en el día anterior.
 */

/** «mañana» o «el 14 de septiembre», para completar «empieza a contar…». */
export function cuandoEmpieza(hoy: string, fecha: string): string {
  return fecha === diaSiguiente(hoy) ? "mañana" : `el ${fechaLarga(fecha)}`;
}

function diaSiguiente(fecha: string): string {
  const dia = new Date(`${fecha}T00:00:00Z`);
  dia.setUTCDate(dia.getUTCDate() + 1);
  return dia.toISOString().slice(0, 10);
}

function fechaLarga(fecha: string): string {
  return fechaDia(fecha);
}

/**
 * Un día de calendario de la API en texto: «12 de septiembre» por defecto.
 *
 * Solo para días (`2026-09-12`), nunca para instantes (`…T10:00:00Z`), que sí se leen en
 * la hora de quien mira. `new Date("2026-09-12")` es la medianoche UTC de ese día, y
 * formateado en la zona del navegador, en México o en Nueva York, es el día 11: la tarjeta
 * del hábito decía «Cuenta desde: 11 de septiembre» de uno que empieza el 12.
 */
export function fechaDia(
  fecha: string,
  opciones: Intl.DateTimeFormatOptions = { day: "numeric", month: "long" },
): string {
  return new Date(`${fecha.slice(0, 10)}T00:00:00Z`).toLocaleDateString("es-ES", {
    ...opciones,
    timeZone: "UTC",
  });
}
