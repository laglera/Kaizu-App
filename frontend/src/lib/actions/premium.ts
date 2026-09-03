"use server";

/**
 * El tema de color de la interfaz (Fase 5, tarea 1).
 *
 * Cambiar el tema es una escritura del servidor y no un `localStorage`: la elección tiene
 * que viajar con la cuenta —el mismo color en el portátil y en el móvil— y el servidor es
 * además quien sabe si esa persona puede elegirlo, cosa que el navegador no puede decidir.
 */

import { refresh } from "next/cache";

import { ApiError, PREFIJO, apiFetch } from "@/lib/api";
import { getAccessToken } from "@/lib/session";
import type { PlanPremium, TemaInterfaz, UserMe } from "@/lib/types";

export type EstadoPremium = { error?: string; mensaje?: string; url?: string };

export async function cambiarTema(tema: TemaInterfaz): Promise<EstadoPremium> {
  try {
    await apiFetch<UserMe>(`${PREFIJO}/premium/tema`, {
      method: "PUT",
      body: { tema },
      token: await getAccessToken(),
    });
  } catch (error) {
    if (error instanceof ApiError) return { error: error.message };
    throw error;
  }
  refresh();
  return {};
}

/**
 * La URL de Checkout a la que mandar el navegador.
 *
 * El pago ocurre en Stripe, no aquí: ni un número de tarjeta pasa por este servidor ni
 * por este JavaScript, que es lo que hace que no haya nada que proteger de nuestro lado.
 */
export async function abrirCheckout(plan: PlanPremium): Promise<EstadoPremium> {
  try {
    const { url } = await apiFetch<{ url: string }>(`${PREFIJO}/premium/checkout`, {
      method: "POST",
      body: { plan },
      token: await getAccessToken(),
    });
    return { url };
  } catch (error) {
    if (error instanceof ApiError) return { error: error.message };
    throw error;
  }
}

/** La URL del portal de facturación: plan, tarjeta, facturas y baja. */
export async function abrirPortal(): Promise<EstadoPremium> {
  try {
    const { url } = await apiFetch<{ url: string }>(`${PREFIJO}/premium/portal`, {
      method: "POST",
      token: await getAccessToken(),
    });
    return { url };
  } catch (error) {
    if (error instanceof ApiError) return { error: error.message };
    throw error;
  }
}

/**
 * Apaga o vuelve a encender la renovación automática.
 *
 * Es la única acción de la gestión que no manda al portal de Stripe, y es deliberado:
 * cancelar tiene que costar lo mismo que suscribirse. Cambiar de plan o de tarjeta sí va
 * al portal, porque llevan prorrateos e impuestos detrás.
 */
export async function cambiarRenovacion(renovar: boolean): Promise<EstadoPremium> {
  try {
    await apiFetch(`${PREFIJO}/premium/renovacion`, {
      method: "PUT",
      body: { renovar },
      token: await getAccessToken(),
    });
  } catch (error) {
    if (error instanceof ApiError) return { error: error.message };
    throw error;
  }
  refresh();
  return {
    mensaje: renovar
      ? "Tu suscripción vuelve a renovarse"
      : "No se renovará. Conservas premium hasta el final del periodo que ya has pagado.",
  };
}
