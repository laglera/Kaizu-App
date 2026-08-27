/**
 * Tipos del dominio, espejo de los schemas del backend.
 *
 * Se escriben a mano en lugar de generarse del OpenAPI: en Fase 1 el contrato es
 * pequeño y un generador añade un paso de build que hay que mantener. Si la superficie
 * crece como se espera en Fase 2, merecerá la pena cambiar de opinión.
 */

export type EvidenceType = "foto" | "video" | "texto" | "checkbox";
export type Difficulty = "facil" | "medio" | "dificil";
export type Frequency = "diario" | "semanal" | "personalizado";
export type AccountStatus = "activa" | "bloqueada";

export type HabitCategory =
  | "salud"
  | "ejercicio"
  | "alimentacion"
  | "sueno"
  | "lectura"
  | "aprendizaje"
  | "social"
  | "pantalla"
  | "meta_personal";

export type UserPublic = {
  id: number;
  username: string;
  display_name: string | null;
  avatar_url: string | null;
  bio: string | null;
  nivel: number;
  racha_actual: number;
};

export type UserMe = UserPublic & {
  email: string;
  email_verificado: boolean;
  timezone: string;
  fecha_nacimiento: string;
  xp_total: number;
  hp_actual: string;
  hp_max: number;
  racha_maxima: number;
  coins: number;
  estado_cuenta: AccountStatus;
  consent_evidencia: boolean;
  creado_en: string;
};

export type HabitTemplate = {
  id: number;
  slug: string;
  nombre: string;
  descripcion: string;
  categoria: HabitCategory;
  criterio_exito: string;
  tipo_evidencia: EvidenceType;
  dificultad: Difficulty;
  metrica_nombre: string | null;
  metrica_unidad: string | null;
};

export type Habit = {
  id: number;
  template_id: number | null;
  nombre: string;
  descripcion: string | null;
  criterio_exito: string;
  tipo_evidencia: EvidenceType;
  dificultad: Difficulty;
  frecuencia: Frequency;
  /** 0 = lunes … 6 = domingo, igual que `Date.prototype.getDay()` desplazado. */
  dias_programados: number[];
  metrica_nombre: string | null;
  metrica_unidad: string | null;
  activo: boolean;
  activo_desde: string | null;
  inactivo_desde: string | null;
  archivado: boolean;
  /** Instante ISO hasta el que el hábito no se puede activar ni desactivar. */
  cooldown_hasta: string | null;
  creado_en: string;
};

export type ActiveHabitsSummary = {
  activos: number;
  minimo: number;
  maximo: number;
  puede_activar_mas: boolean;
  cumple_minimo: boolean;
};

export type TokenPair = {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
};

export type League = { name: string; from_level: number; to_level: number };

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

export const CATEGORIAS: Record<HabitCategory, string> = {
  salud: "Salud",
  ejercicio: "Ejercicio",
  alimentacion: "Alimentación",
  sueno: "Sueño",
  lectura: "Lectura",
  aprendizaje: "Aprendizaje",
  social: "Social",
  pantalla: "Pantalla",
  meta_personal: "Meta personal",
};

export const DIFICULTADES: Record<Difficulty, string> = {
  facil: "Fácil",
  medio: "Medio",
  dificil: "Difícil",
};

export const EVIDENCIAS: Record<EvidenceType, string> = {
  foto: "Foto",
  video: "Vídeo",
  texto: "Texto",
  checkbox: "Sin evidencia",
};

export const DIAS = ["L", "M", "X", "J", "V", "S", "D"] as const;
