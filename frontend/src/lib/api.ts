/**
 * Cliente de la API de Kaizu.
 *
 * Las reglas del juego y los límites de media se piden al backend en lugar de
 * duplicarse aquí: recalibrar el balance no debe exigir un despliegue del frontend.
 */

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export type Health = {
  status: string;
  env: string;
  app: string;
};

export type League = {
  name: string;
  from_level: number;
  to_level: number;
};

export type GameRules = {
  hp_max: number;
  damage_full_fail_day: number;
  heal_full_success_day: number;
  hp_on_unblock: number;
  xp_per_habit: number;
  xp_perfect_day_bonus: number;
  max_level: number;
  min_active_habits: number;
  max_active_habits: number;
  habit_change_cooldown_days: number;
  leagues: League[];
};

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status?: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, {
      ...init,
      // En esta versión de Next los `fetch` no se cachean por defecto, que es justo lo
      // que queremos aquí: un dato viejo del backend es peor que ninguno. Si en el
      // futuro alguna respuesta merece caché, se marca con `use cache` en su consumidor.
      headers: { "Content-Type": "application/json", ...init?.headers },
    });
  } catch (cause) {
    throw new ApiError(`No se pudo contactar con la API en ${API_URL}: ${String(cause)}`);
  }
  if (!response.ok) {
    throw new ApiError(`La API respondió ${response.status} en ${path}`, response.status);
  }
  return (await response.json()) as T;
}

export const api = {
  health: () => request<Health>("/health"),
  gameRules: () => request<GameRules>("/api/v1/meta/game-rules"),
};

export { API_URL };
