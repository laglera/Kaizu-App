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
  return new Date(`${fecha}T00:00:00Z`).toLocaleDateString("es-ES", {
    day: "numeric",
    month: "long",
    timeZone: "UTC",
  });
}
