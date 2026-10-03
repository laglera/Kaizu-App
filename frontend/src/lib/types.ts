/**
 * Tipos del dominio, espejo de los schemas del backend.
 *
 * Se escriben a mano en lugar de generarse del OpenAPI: el contrato que usa la web es
 * pequeño —una pantalla (ADR-044)— y un generador añade un paso de build que mantener.
 *
 * Solo está lo que el frontend usa. El backend sirve más, y lo que se dejó de pintar se
 * quitó de aquí con su pantalla; el juego (vida, XP, niveles, rachas) se quitó también
 * del backend (ADR-046).
 */

export type EvidenceType = "foto" | "video" | "texto" | "checkbox";
export type Frequency = "diario" | "semanal" | "personalizado";

export type UserMe = {
  id: number;
  username: string;
  display_name: string | null;
  avatar_url: string | null;
  bio: string | null;
  email: string;
  email_verificado: boolean;
  timezone: string;
  fecha_nacimiento: string;
  es_admin: boolean;
  /** Con qué puede entrar esta cuenta: el borrado pide la contraseña o pasa por Google. */
  tiene_password: boolean;
  google_vinculado: boolean;
  consent_evidencia: boolean;
  /** Permiso para mandar las fotos al verificador de plausibilidad. */
  consent_ia: boolean;
  creado_en: string;
};

export type Habit = {
  id: number;
  template_id: number | null;
  nombre: string;
  descripcion: string | null;
  criterio_exito: string;
  tipo_evidencia: EvidenceType;
  frecuencia: Frequency;
  /** 0 = lunes … 6 = domingo, igual que `Date.prototype.getDay()` desplazado. */
  dias_programados: number[];
  metrica_nombre: string | null;
  metrica_unidad: string | null;
  /** El objetivo de la métrica: "30" minutos. Decimal en texto, como el resto de cifras. */
  meta_metrica: string | null;
  activo: boolean;
  activo_desde: string | null;
  inactivo_desde: string | null;
  archivado: boolean;
  /** Instante ISO hasta el que el hábito no se puede activar ni desactivar. */
  cooldown_hasta: string | null;
  creado_en: string;
};

export type TokenPair = {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
};

export type LogStatus = "aprobado" | "en_revision" | "rechazado";
export type ModerationFlag = "ninguna" | "duplicada" | "contenido" | "reportada" | "implausible";

export type HabitLog = {
  id: number;
  habit_id: number;
  fecha_local: string;
  registrado_en: string;
  tipo_evidencia: EvidenceType;
  estado: LogStatus;
  motivo_revision: ModerationFlag;
  evidencia_texto: string | null;
  /** URL firmada, viva unos minutos. No se cachea ni se guarda. */
  evidencia_url: string | null;
  evidencia_purgada: boolean;
  valor_metrica: string | null;
  nota: string | null;
};

export type HabitoDelDia = {
  habit_id: number;
  nombre: string;
  criterio_exito: string;
  tipo_evidencia: EvidenceType;
  metrica_nombre: string | null;
  metrica_unidad: string | null;
  log: HabitLog | null;
};

export type ResumenHoy = {
  fecha: string;
  programados: number;
  cumplidos: number;
  pendientes: number;
  dia_completo: boolean;
};

export type Dia = { resumen: ResumenHoy; habitos: HabitoDelDia[] };

/** Un día cerrado: cuántas tareas de cada día tocaban y cuántas se hicieron. */
export type PuntoDiario = {
  fecha: string;
  programados: number;
  cumplidos: number;
};

export type MetricaHabito = {
  habit_id: number;
  nombre: string;
  programados: number;
  cumplidos: number;
  porcentaje: number;
  metrica_nombre: string | null;
  metrica_unidad: string | null;
  metrica_total: string | null;
  metrica_media: string | null;
};

/** El historial de días. El panel solo lee `serie`; el resto lo sirve la misma ruta. */
export type Boleta = {
  desde: string;
  hasta: string;
  dias_con_datos: number;
  dias_perfectos: number;
  habitos_programados: number;
  habitos_cumplidos: number;
  cumplimiento: number;
  evidencias: number;
  serie: PuntoDiario[];
  por_habito: MetricaHabito[];
};

export const MOTIVOS_REVISION: Record<ModerationFlag, string> = {
  ninguna: "",
  duplicada: "La misma foto ya se usó antes",
  contenido: "Marcada por el filtro de contenido",
  reportada: "Alguien la ha reportado",
  implausible: "El verificador no la ve coherente con el hábito",
};

// --- Agenda por días (ADR-045) ---

/** Una tarea suelta con fecha. No es un hábito: se tacha con un toque y no pide evidencia. */
export type TareaAgendada = {
  id: number;
  /** Día local en ISO: `2026-10-05`. */
  fecha: string;
  texto: string;
  hecha: boolean;
};
