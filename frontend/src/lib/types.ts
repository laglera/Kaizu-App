/**
 * Tipos del dominio, espejo de los schemas del backend.
 *
 * Se escriben a mano en lugar de generarse del OpenAPI: en Fase 1 el contrato es
 * pequeño y un generador añade un paso de build que hay que mantener. Si la superficie
 * crece como se espera en Fase 2, merecerá la pena cambiar de opinión.
 */

export type EvidenceType = "foto" | "video" | "texto" | "checkbox" | "dispositivo";
export type Difficulty = "facil" | "medio" | "dificil";
export type Frequency = "diario" | "semanal" | "personalizado";
export type AccountStatus = "activa" | "bloqueada";

/** Fase 5. El tema libre es `kaizu`; los otros tres son premium. */
export type TemaInterfaz = "kaizu" | "indigo" | "ciruela" | "pizarra";
export type PlanPremium = "mensual" | "anual";
export type EstadoSuscripcion = "activa" | "impagada" | "cancelada";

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
  /** Fase 5: el distintivo de quien paga la factura. No da nada, igual que una insignia. */
  premium: boolean;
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
  escudos_racha: number;
  estado_cuenta: AccountStatus;
  es_admin: boolean;
  /** Fase 7: con qué puede entrar esta cuenta. El perfil no ofrece quitar Google a
      quien se quedaría sin ninguna forma de entrar. */
  tiene_password: boolean;
  google_vinculado: boolean;
  consent_evidencia: boolean;
  /** Fase 4: permiso para mandar las fotos al verificador de plausibilidad. */
  consent_ia: boolean;
  /** El tema que hay que pintar, que no siempre es el guardado: sin premium, el libre. */
  tema: TemaInterfaz;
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
  meta_metrica: string | null;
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
  /** El objetivo de la métrica: "30" minutos. Decimal en texto, como el resto de cifras. */
  meta_metrica: string | null;
  /** Verificación automática (Fase 4). `null` = este hábito se registra a mano. */
  verificacion_fuente: IntegrationProvider | null;
  verificacion_deporte: string | null;
  verificacion_metrica: MetricaExterna | null;
  verificacion_minimo: string | null;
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
  /** Cuántos activos se marcan sin demostrar nada, y cuántos caben (Fase 4). */
  sin_evidencia: number;
  max_sin_evidencia: number;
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
  xp_level_base: number;
  xp_level_step: number;
  streak_bonus_per_week: number;
  streak_bonus_cap: number;
  difficulty_multipliers: Record<Difficulty, number>;
  coins_perfect_day: number;
  coins_level_up: number;
  streak_shield_cost: number;
  max_streak_shields: number;
  rest_days_per_year: number;
  rest_mode_notice_hours: number;
  hp_low_threshold: number;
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
  dispositivo: "Actividad importada",
};

export const DIAS = ["L", "M", "X", "J", "V", "S", "D"] as const;

// --- Fase 2: el núcleo del juego ---

export type LogStatus = "aprobado" | "en_revision" | "rechazado";
export type ModerationFlag =
  "ninguna" | "duplicada" | "contenido" | "reportada" | "jurado" | "implausible";
export type VeredictoIA = "no_evaluada" | "plausible" | "dudosa";
export type ReportReason = "contenido_inapropiado" | "no_demuestra_habito" | "reutilizada" | "otro";
export type BuddyStatus = "pendiente" | "aceptada" | "terminada";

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
  xp_otorgado: number;
  aplausos: number;
  he_aplaudido: boolean;
};

export type HabitoDelDia = {
  habit_id: number;
  nombre: string;
  criterio_exito: string;
  tipo_evidencia: EvidenceType;
  dificultad: Difficulty;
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
  delta_hp_previsto: string;
  delta_hp_si_completo: string;
};

export type Dia = { resumen: ResumenHoy; habitos: HabitoDelDia[] };

export type PuntoDiario = {
  fecha: string;
  programados: number;
  cumplidos: number;
  hp: string;
  racha: number;
  en_descanso: boolean;
};

export type MetricaHabito = {
  habit_id: number;
  nombre: string;
  dificultad: Difficulty;
  programados: number;
  cumplidos: number;
  porcentaje: number;
  metrica_nombre: string | null;
  metrica_unidad: string | null;
  metrica_total: string | null;
  metrica_media: string | null;
};

export type Boleta = {
  desde: string;
  hasta: string;
  dias_con_datos: number;
  dias_perfectos: number;
  dias_cumplidos: number;
  habitos_programados: number;
  habitos_cumplidos: number;
  cumplimiento: number;
  xp_ganado: number;
  nivel: number;
  liga: string;
  racha_actual: number;
  racha_maxima: number;
  hp_actual: string;
  hp_max: number;
  evidencias: number;
  serie: PuntoDiario[];
  por_habito: MetricaHabito[];
};

export type ProgresoNivel = {
  nivel: number;
  liga: string;
  xp_total: number;
  xp_del_nivel: number;
  xp_para_siguiente: number;
};

export type BuddyEstado = {
  estado: BuddyStatus | null;
  companero: UserPublic | null;
  desde: string | null;
  invitacion_pendiente: { creada_en: string; expira_en: string } | null;
};

export type Invitacion = { codigo: string; enlace: string; expira_en: string };

export type InvitacionPreview = { solicitante: UserPublic; expira_en: string };

export type DiaDelCompanero = {
  companero: UserPublic;
  fecha: string;
  hp_actual: string;
  hp_max: number;
  habitos: HabitoDelDia[];
  /** Para explicar un día vacío: sin hábitos elegidos, elegidos hoy o con el día libre. */
  habitos_activos: number;
  empiezan_el: string | null;
};

// --- Fase 3: clanes ---

export type ClanRole = "lider" | "miembro";

export type MiembroClan = {
  usuario: UserPublic;
  rol: ClanRole;
  unido_en: string;
};

export type Clan = {
  id: number;
  nombre: string;
  descripcion: string | null;
  creado_en: string;
  max_miembros: number;
  num_miembros: number;
  soy_lider: boolean;
  /** Si el clan valida por pares. Lo enciende quien lidera. */
  jurado_activo: boolean;
  miembros: MiembroClan[];
};

/** `clan` nulo es el estado normal de quien todavía no está en ninguno. */
export type EstadoClan = { clan: Clan | null };

/** El enlace recién generado. El código en claro solo viaja aquí, una vez. */
export type InvitacionClan = { codigo: string; enlace: string };

export type PreviewClan = {
  nombre: string;
  descripcion: string | null;
  num_miembros: number;
  max_miembros: number;
  lleno: boolean;
};

export type DiaDeMiembro = {
  usuario: UserPublic;
  /** Su día local: dos miembros en husos distintos no comparten "hoy". */
  fecha: string;
  nivel: number;
  racha_actual: number;
  hp_actual: string;
  hp_max: number;
  habitos: HabitoDelDia[];
  /** Para explicar un día vacío: sin hábitos elegidos, elegidos hoy o con el día libre. */
  habitos_activos: number;
  empiezan_el: string | null;
};

/** Lo que ve quien abre una boleta compartida, con o sin cuenta. Solo agregados. */
export type MensajeClan = {
  id: number;
  autor: UserPublic | null;
  /** Vacío cuando está retirado: el texto no viaja siquiera para no pintarlo. */
  texto: string;
  creado_en: string;
  retirado: boolean;
  puedo_retirarlo: boolean;
};

export type Tablon = {
  clan_id: number;
  nombre: string;
  mensajes: MensajeClan[];
};

export type ClavePush = { activo: boolean; clave_publica: string };

/** Lo que ve quien abre una boleta compartida, con o sin cuenta. Solo agregados. */
export type TarjetaPublica = {
  nombre: string;
  desde: string;
  hasta: string;
  dias_con_datos: number;
  dias_perfectos: number;
  cumplimiento: number;
  habitos_cumplidos: number;
  evidencias: number;
  nivel: number;
  racha_actual: number;
  racha_maxima: number;
};

export type BoletaCompartida = { slug: string; enlace: string; creada_en: string };
export type EstadoCompartir = { compartida: BoletaCompartida | null };

export type LogroItem = {
  slug: string;
  nombre: string;
  descripcion: string;
  desbloqueado: boolean;
  desbloqueado_en: string | null;
  progreso: number;
  umbral: number;
};

export type Logros = {
  desbloqueados: number;
  total: number;
  items: LogroItem[];
};

export type ChallengeStatus = "pendiente" | "activo" | "terminado" | "cancelado";

export type LadoDelReto = {
  usuario: UserPublic;
  habito: string;
  dias_cumplidos: number;
};

export type Reto = {
  id: number;
  titulo: string;
  dias: number;
  estado: ChallengeStatus;
  inicio: string | null;
  fin: string | null;
  yo: LadoDelReto;
  rival: LadoDelReto | null;
  /** `null` mientras está en curso y también en un empate, que es un resultado normal. */
  ganador_id: number | null;
  soy_el_ganador: boolean;
};

export type InvitacionReto = { codigo: string; enlace: string; expira_en: string };

export type PreviewReto = {
  titulo: string;
  dias: number;
  retador: UserPublic;
  habito_del_retador: string;
};

export type EstadoRetos = {
  activo: Reto | null;
  invitacion_abierta: InvitacionReto | null;
  historial: Reto[];
};

export type Division = "bronce" | "plata" | "oro" | "platino" | "diamante";
export type MovimientoDivision = "sube" | "sigue" | "baja";

export const DIVISIONES: Record<Division, string> = {
  bronce: "Bronce",
  plata: "Plata",
  oro: "Oro",
  platino: "Platino",
  diamante: "Diamante",
};

export type Puesto = {
  posicion: number;
  usuario: UserPublic;
  xp: number;
  soy_yo: boolean;
};

export type Clasificacion = {
  temporada: number;
  inicio: string;
  fin: string;
  abierta: boolean;
  division: Division;
  mi_posicion: number | null;
  mi_xp: number;
  suben: number;
  bajan: number;
  puestos: Puesto[];
};

export type ResultadoTemporada = {
  temporada: number;
  division: Division;
  posicion: number | null;
  xp_final: number;
  movimiento: MovimientoDivision | null;
};

export type VotoJurado = "valida" | "no_valida";

export type EvidenciaAJuzgar = {
  habit_log_id: number;
  autor: UserPublic;
  habito: string;
  criterio_exito: string;
  fecha_local: string;
  registrado_en: string;
  /** Cuándo se aprueba sola si nadie vota. */
  caduca_en: string;
  tipo_evidencia: EvidenceType;
  evidencia_texto: string | null;
  evidencia_url: string | null;
  nota: string | null;
};

export type ColaJurado = {
  activo: boolean;
  pendientes: number;
  items: EvidenciaAJuzgar[];
};

export type DiaDelClan = {
  clan_id: number;
  nombre: string;
  miembros: DiaDeMiembro[];
};

export type NotificationType =
  | "habito_pendiente"
  | "dia_cerrado"
  | "nivel_subido"
  | "hp_bajo"
  | "cuenta_bloqueada"
  | "cuenta_desbloqueada"
  | "racha_rota"
  | "escudo_usado"
  | "evidencia_rechazada"
  | "buddy_invitacion"
  | "buddy_aceptado"
  | "buddy_dia_completo"
  | "buddy_reaccion"
  | "clan_miembro_nuevo"
  | "clan_miembro_salio"
  | "clan_expulsado"
  | "clan_disuelto"
  | "clan_liderazgo"
  | "jurado_pendiente"
  | "jurado_validada"
  | "temporada_cerrada"
  | "reto_aceptado"
  | "reto_terminado"
  | "logro_desbloqueado";

export type Notificacion = {
  id: number;
  tipo: NotificationType;
  titulo: string;
  cuerpo: string;
  payload: Record<string, unknown> | null;
  creada_en: string;
  leida: boolean;
};

export type Notificaciones = { no_leidas: number; items: Notificacion[] };

export type PeriodoDescanso = {
  id: number;
  desde: string;
  hasta: string;
  dias: number;
  cancelado: boolean;
};

export type SaldoDescanso = {
  disponibles: number;
  usados: number;
  total_anual: number;
  primer_dia_solicitable: string;
  periodos: PeriodoDescanso[];
};

export type Articulo = {
  codigo: string;
  nombre: string;
  descripcion: string;
  precio: number;
  en_posesion: number;
  maximo: number;
  asequible: boolean;
  motivo_no_disponible: string | null;
};

export type Reporte = {
  id: number;
  habit_log_id: number;
  motivo: ReportReason;
  comentario: string | null;
  estado: string;
  creado_en: string;
};

export type EnCola = {
  log_id: number;
  usuario: string;
  habito: string;
  criterio_exito: string;
  fecha_local: string;
  registrado_en: string;
  tipo_evidencia: EvidenceType;
  estado: LogStatus;
  motivo_revision: ModerationFlag;
  evidencia_url: string | null;
  evidencia_texto: string | null;
  nota: string | null;
  /** Lo que opinó el verificador de plausibilidad, si opinó (Fase 4). */
  ia_veredicto: VeredictoIA;
  ia_motivo: string | null;
  reportes: Reporte[];
};

export type ColaModeracion = { pendientes: number; items: EnCola[] };

export const MOTIVOS_REVISION: Record<ModerationFlag, string> = {
  ninguna: "",
  duplicada: "La misma foto ya se usó antes",
  contenido: "Marcada por el filtro de contenido",
  reportada: "Alguien la ha reportado",
  jurado: "Espera el voto del clan",
  implausible: "El verificador no la ve coherente con el hábito",
};

export const MOTIVOS_REPORTE: Record<ReportReason, string> = {
  contenido_inapropiado: "Contenido inapropiado",
  no_demuestra_habito: "No demuestra el hábito",
  reutilizada: "Foto reutilizada",
  otro: "Otro motivo",
};

export const ESTADOS_LOG: Record<LogStatus, string> = {
  aprobado: "Registrado",
  en_revision: "En revisión",
  rechazado: "Retirada",
};

// --- Fase 4: dificultad adaptativa ---

export type SentidoAjuste = "subir" | "bajar";
export type MotivoAjuste = "cumplimiento_alto" | "cumplimiento_bajo";

/**
 * Una propuesta del sistema para mover el listón de un hábito.
 *
 * Llega con `titulo` y `texto` ya redactados por el backend: la misma frase viaja en la
 * notificación, y componerla otra vez aquí garantizaría que un día dijesen cosas
 * distintas. Las cifras sueltas vienen además para poder enseñar el antes y el después.
 */
export type Sugerencia = {
  id: number;
  habit_id: number;
  habito: string;
  sentido: SentidoAjuste;
  motivo: MotivoAjuste;
  titulo: string;
  texto: string;
  dificultad_actual: Difficulty;
  dificultad_nueva: Difficulty | null;
  meta_actual: string | null;
  meta_nueva: string | null;
  metrica_nombre: string | null;
  metrica_unidad: string | null;
  ratio_porcentaje: number;
  dias_observados: number;
  creada_en: string;
};

export type Sugerencias = {
  ventana_dias: number;
  items: Sugerencia[];
};

// --- Fase 4: integraciones de actividad ---

export type IntegrationProvider = "strava";
export type EstadoIntegracion = "conectada" | "caducada";
export type MetricaExterna = "duracion" | "distancia";

export type ActividadImportada = {
  id: number;
  proveedor: IntegrationProvider;
  nombre: string;
  deporte: string;
  comienzo: string;
  fecha_local: string;
  duracion_minutos: string;
  distancia_km: string | null;
  /** El registro que generó. `null` = no casaba con ningún hábito o su día ya cerró. */
  habit_log_id: number | null;
};

export type Conexion = {
  proveedor: IntegrationProvider;
  estado: EstadoIntegracion;
  cuenta_externa_id: string;
  conectada_en: string;
  ultima_sync_en: string | null;
};

export type Integraciones = {
  /** `false` cuando el servidor no tiene credenciales del proveedor ni clave de cifrado. */
  disponible: boolean;
  conexion: Conexion | null;
  actividades: ActividadImportada[];
};

/** Deportes de Strava que aparecen en el selector. La API acepta cualquiera. */
export const DEPORTES: Record<string, string> = {
  Run: "Carrera",
  TrailRun: "Trail",
  Ride: "Bici",
  Walk: "Caminata",
  Hike: "Senderismo",
  Swim: "Natación",
  WeightTraining: "Pesas",
  Workout: "Entrenamiento",
  Yoga: "Yoga",
};

// --- Fase 4: analítica avanzada ---

export type Semana = {
  inicio: string;
  programados: number;
  cumplidos: number;
  porcentaje: number;
  xp: number;
  /** Días de esa semana ya cerrados. La última llega incompleta y no es una caída. */
  dias_con_datos: number;
};

export type DiaSemana = {
  dia: number;
  nombre: string;
  programados: number;
  cumplidos: number;
  porcentaje: number;
};

export type DiaCalendario = {
  fecha: string;
  programados: number;
  cumplidos: number;
  porcentaje: number;
  en_descanso: boolean;
};

export type TendenciaHabito = {
  habit_id: number;
  nombre: string;
  porcentaje: number;
  /** `null` = el hábito no existía en el periodo anterior; no hay con qué comparar. */
  porcentaje_anterior: number | null;
  delta: number | null;
  cumplidos: number;
  programados: number;
  metrica_nombre: string | null;
  metrica_unidad: string | null;
  metrica_total: string | null;
};

export type Analitica = {
  desde: string;
  hasta: string;
  dias: number;
  dias_con_datos: number;
  cumplimiento: number;
  cumplimiento_anterior: number | null;
  delta_cumplimiento: number | null;
  dias_perfectos: number;
  xp_ganado: number;
  xp_anterior: number | null;
  evidencias: number;
  mejor_dia: DiaSemana | null;
  peor_dia: DiaSemana | null;
  semanas: Semana[];
  por_dia_semana: DiaSemana[];
  calendario: DiaCalendario[];
  por_habito: TendenciaHabito[];
};

// --- Fase 4: propuestas de la comunidad ---

export type EstadoPropuesta = "abierta" | "aprobada" | "rechazada";

export type Propuesta = {
  id: number;
  nombre: string;
  descripcion: string;
  categoria: HabitCategory;
  criterio_exito: string;
  tipo_evidencia: EvidenceType;
  dificultad: Difficulty;
  metrica_nombre: string | null;
  metrica_unidad: string | null;
  meta_metrica: string | null;
  estado: EstadoPropuesta;
  /** `null` si quien la propuso ha borrado su cuenta. */
  autor: string | null;
  votos: number;
  he_votado: boolean;
  /** Con apoyo suficiente para mirarla ya. No la aprueba: eso lo decide una persona. */
  destacada: boolean;
  motivo_resolucion: string | null;
  creada_en: string;
  resuelta_en: string | null;
};

export type Propuestas = {
  votos_para_destacar: number;
  puedo_proponer: boolean;
  abiertas: Propuesta[];
  resueltas: Propuesta[];
};

// --- Fase 5: premium ---

export type Beneficio = {
  codigo: string;
  titulo: string;
  descripcion: string;
};

/** Lo que premium no incluye, con el motivo. Se enseña: es parte de la oferta. */
export type Rechazado = {
  titulo: string;
  motivo: string;
};

export type Suscripcion = {
  estado: EstadoSuscripcion;
  plan: PlanPremium | null;
  periodo_fin: string | null;
  cancelar_al_final: boolean;
};

/** Un precio tal como lo devuelve Stripe. El frontend no guarda importes. */
export type Precio = {
  plan: PlanPremium;
  importe_centimos: number;
  moneda: string;
};

export type Factura = {
  id: string;
  fecha: string;
  importe_centimos: number;
  moneda: string;
  pagada: boolean;
  /** La página de la factura en Stripe. Suya, no nuestra. */
  url: string | null;
};

export type Premium = {
  /** Si este servidor tiene la pasarela configurada. Sin ella no hay nada que comprar. */
  disponible: boolean;
  premium: boolean;
  suscripcion: Suscripcion | null;
  precios: Precio[];
  beneficios: Beneficio[];
  no_incluido: Rechazado[];
  tema: TemaInterfaz;
  temas: TemaInterfaz[];
};

/** El nombre que se enseña de cada tema. El backend solo manda el identificador. */
export const TEMAS: Record<TemaInterfaz, string> = {
  kaizu: "Kaizu",
  indigo: "Índigo",
  ciruela: "Ciruela",
  pizarra: "Pizarra",
};

/** El embudo de free a premium (Fase 5, tarea 4). Solo lo ve quien modera. */
export type Conversion = {
  ventana_dias: number;
  usuarios: number;
  verificados: number;
  activos: number;
  premium: number;
  tasa_sobre_usuarios: number;
  tasa_sobre_activos: number;
  por_plan: Record<string, number>;
  altas: number;
  bajas: number;
  cancelaciones_pendientes: number;
  impagadas: number;
};
