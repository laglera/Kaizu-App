# DECISIONS.md — Kaizu

> Registro de decisiones de producto y arquitectura derivadas de la revisión de [PROJECT.md](PROJECT.md).
> PROJECT.md se mantiene como la visión estable; este documento recoge las correcciones, los valores
> concretos y las decisiones que aún están abiertas.
>
> **Última revisión**: 2026-09-07 · **Estado del repo**: Fase 8 cerrada — ver
> [ARCHITECTURE.md](ARCHITECTURE.md) para las decisiones técnicas que salieron de ella,
> [DEPLOY.md](DEPLOY.md) para el runbook de puesta en producción y
> [MOVIL.md](MOVIL.md) para el de la app móvil.

---

## Índice

1. [Diagnóstico de partida](#1-diagnóstico-de-partida)
2. [Balance del juego](#2-balance-del-juego)
3. [Scheduler y cierre de día](#3-scheduler-y-cierre-de-día)
4. [Correcciones al modelo de datos](#4-correcciones-al-modelo-de-datos)
5. [Pieza social mínima en el MVP](#5-pieza-social-mínima-en-el-mvp)
6. [Privacidad, almacenamiento y moderación](#6-privacidad-almacenamiento-y-moderación)
7. [Observabilidad y calidad](#7-observabilidad-y-calidad)
8. [Fases reordenadas](#8-fases-reordenadas)
9. [Decisiones abiertas](#9-decisiones-abiertas)

---

## 1. Diagnóstico de partida

Cuatro problemas estructurales detectados en PROJECT.md, por orden de impacto:

| # | Problema | Sección afectada | Corrección |
|---|---|---|---|
| D1 | El MVP no contiene el diferenciador: evidencia autoaprobada + cero capa social | §3, §6, Fase 2 | [§5](#5-pieza-social-mínima-en-el-mvp) |
| D2 | Los valores de HP hacen que el "riesgo real" no exista (1000 HP, −5 por fallo ⇒ 40 días hasta el bloqueo) | §6 | [§2](#2-balance-del-juego) |
| D3 | No existe scheduler en ninguna parte, y sin él la mecánica central no puede ejecutarse | §4, Fase 0, Fase 2 | [§3](#3-scheduler-y-cierre-de-día) |
| D4 | El RGPD se pospone a Fase 2, pero lo determinan decisiones de Fase 0 | §9 | [§6](#6-privacidad-almacenamiento-y-moderación) |

**Sobre D1**: la Fase 2 declara que sirve para medir retención D1/D7/D30. Un MVP donde la foto se
aprueba sola y no compites contra nadie es una app de hábitos con adjunto: esa retención no valida la
hipótesis del producto (presión social positiva + evidencia verificable), sino la de un mercado
saturado donde los números no serán accionables.

---

## 2. Balance del juego

> **Retirado entero el 3 de octubre de 2026** ([ADR-046](ARCHITECTURE.md#adr-046--fuera-el-juego-sin-vida-xp-niveles-rachas-ligas-retos-ni-insignias)).
> Kaizu dejó de ser un juego: no hay vida, ni XP, ni niveles, ni rachas. Las tablas de esta
> sección se conservan como registro de lo que hubo y de por qué se calibró así. Lo que sigue
> vigente es §2.4 (la lista de hábitos), con la razón reescrita en el ADR.

### 2.1 HP

| Parámetro | Valor | Razón |
|---|---|---|
| `HP_MAX` | 100 | Escala legible en barra; el usuario intuye "me queda la mitad" |
| Daño de un día 100% fallado | −20 | Fijo **por día**, no por hábito |
| Curación de un día 100% cumplido | +10 | Asimetría 2:1 — perder pesa el doble que ganar |
| Daño por hábito fallado | `20 / n` (`n` = hábitos activos) | Neutraliza el gaming de reducir hábitos |
| Curación por hábito cumplido | `10 / n` | Ídem |

**Por qué se normaliza por `n`**: con un daño fijo por hábito, el usuario aprende que tener menos
hábitos es estrictamente mejor y el sistema empuja hacia el mínimo. Normalizando, elegir 3 o 5
hábitos es neutro en HP y la elección vuelve a ser sobre ambición personal.

Simulación a 30 días con 4 hábitos activos (reproducible con `python3 scripts/balance_sim.py`):

| Cumplimiento | Δ HP/día | Resultado |
|---|---|---|
| 100% | +10 | estable en el tope |
| 75% (3 de 4) | +2,5 | estable |
| 50% (2 de 4) | −5 | **bloqueo el día 20** |
| 25% (1 de 4) | −12,5 | **bloqueo el día 8** |
| 0% | −20 | **bloqueo el día 5** |

**Punto de equilibrio: cumplir 2 de cada 3.** Por encima subes, por debajo sangras. Es comunicable en
una frase durante el onboarding y da 5 días de margen al que abandona del todo — ventana suficiente
para que una notificación de recuperación lo reenganche antes del bloqueo.

**Recuperación tras el bloqueo**: completar un día perfecto devuelve **30 HP**, no el máximo. El
bloqueo debe costar algo, pero la salida tiene que estar a 24 h de distancia. Descartada la
alternativa de "esperar X días": esperar es exactamente el momento en que el usuario desinstala.

### 2.2 XP y niveles

- Curva: `XP(nivel → nivel+1) = 50 + 20 × nivel` ⇒ **26.950 XP acumulados hasta el nivel 50**.
- XP base por hábito aprobado: **10**. Bonus por día perfecto: **+20**.
- Multiplicador de dificultad por hábito: ×1 / ×1,5 / ×2 (configurable desde el día 1).
- Bonus de racha: +10% por cada 7 días consecutivos, tope +50%.
- **Sin evidencia: ×0,5** (Fase 4). Un hábito marcado sin prueba da la mitad del XP que
  daría demostrado. Es la definición del producto puesta en una cifra —lo que se recompensa
  es demostrar el hábito— y la rebaja es proporcional, así que la dificultad y el bonus de
  racha siguen contando. Solo se admite **un hábito activo así**, y ni el HP ni la racha
  cambian: fallar duele lo mismo se demuestre o no
  ([ADR-028](ARCHITECTURE.md#adr-028--el-modo-sin-evidencia-existe-cuesta-la-mitad-y-no-sale-de-tu-lista)).

| Perfil (4 hábitos) | XP/mes | Nivel 10 | Nivel 25 | Nivel 50 |
|---|---|---|---|---|
| Perfecto (100%) | 1.800 | 0,8 meses | 4 meses | 15 meses |
| Bueno (75%) | 900 | 1,5 meses | 8 meses | 30 meses |
| Tibio (50%) | 600 | 2,2 meses | 12 meses | 45 meses |

**Nivel 10 dentro del primer mes** es la cifra que importa: movimiento constante en las semanas en
que el usuario decide si se queda. El nivel 50 a 15-30 meses funciona como horizonte lejano siempre
que las ligas por temporada (Fase 3) aporten el ciclo corto de recompensa.

Mapeo de ligas: **Bronce** 1-10 · **Plata** 11-20 · **Oro** 21-30 · **Platino** 31-40 · **Diamante** 41-50.

### 2.3 Racha

**Un día cuenta para la racha si su delta de HP no es negativo** (es decir, si se cumple al menos 2/3
de los hábitos programados ese día).

Se elimina el "mínimo de hábitos configurable por el usuario" de §6: era el vector de explotación
—poner el mínimo en 1 y mantener racha infinita mientras el HP se desangra— y además obligaba a
explicar dos reglas distintas en el onboarding. Una sola regla gobierna HP y racha.

### 2.4 Antifarmeo de la configuración de hábitos

Sin restricción, el usuario que va a fallar cambia el hábito difícil por uno fácil a las 23:00.

- **Cooldown de 7 días** para añadir o retirar un hábito de la lista activa.
- Los cambios entran en vigor **al día siguiente**, nunca en el día en curso.

**El mínimo de 3 y el máximo de 5 se retiraron el 14 de septiembre de 2026.** Ninguno
frenaba el farmeo, que es lo que esta sección existe para frenar: el daño de HP está
normalizado por número de hábitos, así que llevar diez no da ventaja sobre llevar tres y
llevar uno no es una escapatoria. Lo que producían era fricción el primer día, que es donde
menos se la puede permitir. El cooldown, que sí frena el cambio de las 23:00, se queda.

### 2.5 Coins y modo descanso — retirados (14 de septiembre de 2026)

Las dos existieron y se han eliminado del producto, con la tienda y el escudo de racha que
las justificaban.

Las monedas nunca llegaron a comprar más que una cosa, y esa cosa —el escudo— era
precisamente la que le quitaba el peso al fallo. El modo descanso hacía lo mismo por otra
vía: congelar el castigo. Quitando las dos, la regla del juego vuelve a caber en una frase
—cumple dos de cada tres y no pierdes vida— y no hay ningún saldo que consultar antes de
saber qué pasa si hoy no llegas.

Lo que esto deja sin resolver es lo que §2.6 planteaba bien: **un sistema con castigo por
fallo necesita una salida para el viaje y la enfermedad**. Hoy esa salida es que fallar
cuesta HP y el HP se recupera; si eso resulta ser insuficiente con usuarios reales, la
respuesta tendrá que ser una que no se compre.

---

## 3. Scheduler y cierre de día

Nada de lo anterior existe sin un proceso diario que decida qué hábitos se fallaron. No aparecía en
el stack (§4) ni en las tareas de las fases 0 y 2.

- **Componente**: APScheduler para empezar; migrar a Celery + Redis cuando lleguen las notificaciones
  push (Fase 3). Si el hosting es Railway/Render, evaluar sus cron jobs nativos antes de mantener un
  proceso propio.
- **Ejecución por franja horaria**: el job no corre "a medianoche" en absoluto, sino que barre las
  zonas horarias hora a hora, cerrando el día de los usuarios cuya medianoche local acaba de pasar.
- **Hora de corte: 04:00 local**, no 00:00. Quien registra su lectura a la 01:30 lo percibe como
  "anoche"; penalizarlo es la clase de injusticia que genera abandono y reseñas de una estrella.
- **Idempotencia**: clave única por `user_id + fecha_local`. El cierre debe poder re-ejecutarse sin
  duplicar daño.
- **Recuperación de días atrasados**: si el worker estuvo caído, procesa el backlog. Un despliegue
  fallido no puede traducirse ni en un día sin daño ni en daño doble al recuperarse.
- **Respeto de la frecuencia**: un hábito de 5 días/semana no genera fallo los otros 2. El campo
  `frecuencia` existe en el modelo pero nada lo conectaba con el cálculo de fallos.

**Añadir**: Fase 0 → esqueleto del worker desplegado con job de prueba. Fase 2 → lógica de cierre de día.

---

## 4. Correcciones al modelo de datos

### 4.1 `User` — campos nuevos

| Campo | Motivo |
|---|---|
| `timezone` (IANA, ej. `Europe/Madrid`) | Sin esto el juego no tiene concepto de "día". Retrofittearlo con rachas históricas ya existentes es reconstruir el pasado a mano |
| `estado_cuenta` (activa/bloqueada), `bloqueada_desde` | Estado del bloqueo por HP 0 |
| `fecha_ultimo_cierre` | Permite al scheduler saber qué días le faltan |

`hp_max` por usuario se mantiene: habilita subir el techo como recompensa de nivel más adelante.

### 4.2 Separar `HabitTemplate` de `Habit`

El "user_id, o global si es de biblioteca" de §5 mete plantillas e instancias en una tabla, con un
`user_id` nullable que significa dos cosas distintas. En Fase 4 la biblioteca crece y la comunidad
vota plantillas: esa tabla acaba con la mitad de las columnas vacías en la mitad de las filas.

- `HabitTemplate`: catálogo, categoría, votos, tipo de evidencia sugerido.
- `Habit`: instancia del usuario, con `template_id` opcional si vino del catálogo.

### 4.3 `Habit` — campos nuevos

| Campo | Motivo |
|---|---|
| `metrica_nombre`, `metrica_unidad` | "minutos", "páginas" — necesarios para la boleta |
| `dificultad` | Multiplicador de XP (×1 / ×1,5 / ×2) |
| `dias_programados` | Máscara de días de la semana, además de `frecuencia` |
| `archivado_en` | Archivar en lugar de borrar: el histórico debe sobrevivir a la desactivación o la boleta de 30 días miente |

### 4.4 `HabitLog` — campos nuevos

| Campo | Motivo |
|---|---|
| `valor_metrica` (numérico, opcional) | La boleta de Fase 2 (§7) promete "minutos de ejercicio, páginas leídas" y no había dónde guardarlos |
| `fecha_local` (date) | Además del `timestamp` UTC. Índice único `(habit_id, fecha_local)` |
| `evidencia_hash` (pHash perceptual) | Detección de reutilización de fotos. **Se calcula en la subida desde Fase 2**, o no habrá histórico contra el que comparar cuando la función llegue en Fase 3 |
| `evidencia_key` (sustituye a `evidencia_url`) | Guardar la clave del objeto y firmar la URL en cada lectura. Guardar URLs públicas de fotos personales convierte un incidente menor en una brecha de datos |

### 4.5 Nueva entidad `DayClose`

Un registro por usuario y día local: `hp_antes`, `hp_despues`, `habitos_programados`,
`habitos_cumplidos`, `racha_resultante`.

Es lo que hace el sistema auditable ("¿por qué perdí 12 HP el martes?"), lo que permite reprocesar
sin duplicar, y la fuente de datos de la boleta sin recalcular sobre todo el histórico.

### 4.6 Nueva entidad `Buddy`

Ver [§5](#5-pieza-social-mínima-en-el-mvp).

---

## 5. Pieza social mínima en el MVP

Corrige D1. **No son clanes: es un compañero.**

- Modelo `Buddy`: relación 1:1 por invitación con enlace; estados pendiente / aceptada / terminada.
- Una pantalla adicional: el día del compañero (hábitos cumplidos, evidencia, racha, HP).
- Una única interacción: reacción (👏) sobre una evidencia ajena.
- Notificación in-app cuando el compañero completa su día.

**Coste**: ~3 tareas sobre las 11 de la Fase 2.
**Beneficio**: el MVP mide por fin la hipótesis real del producto, y desbloquea el bucle de
crecimiento por invitación meses antes que la Fase 3.

El resto de la Fase 3 queda intacto: clanes, ligas, jurado, chat.

---

## 6. Privacidad, almacenamiento y moderación

§9 posponía el RGPD a "antes de Fase 2 en producción", pero lo determinan decisiones de infraestructura
de Fase 0. **Todo lo siguiente se decide en Fase 0.**

### 6.1 RGPD

- **Región del bucket en la UE** (Frankfurt/París; R2 admite jurisdicción EU). Cambiar de región con
  terabytes de vídeo y usuarios activos es una migración, no un ajuste.
- **Base legal**: la evidencia de hábitos de ejercicio, sueño o alimentación puede constituir dato de
  salud (art. 9 RGPD, categoría especial) ⇒ **consentimiento explícito y separado**, no una casilla
  enterrada en los términos.
- **Cifrado en reposo, buckets privados, URLs firmadas de corta duración** (minutos). Nunca objetos públicos.
- **Retención**: 90 días para evidencia multimedia; métricas agregadas indefinidas. Resuelve a la vez
  cumplimiento y coste.
- **Borrado en cascada real**: cuenta borrada ⇒ objetos del bucket eliminados, no solo la fila en DB.
  Se confirma con la credencial que esa cuenta tenga —la contraseña, o pasar otra vez por Google si
  no hay ninguna. La Fase 7 dejó sin querer el derecho de supresión detrás de un trámite: quien
  abría la cuenta con Google tenía que inventarse antes una contraseña para poder borrarse
  ([ADR-038](ARCHITECTURE.md#adr-038--borrar-la-cuenta-se-confirma-con-la-credencial-que-esa-cuenta-tenga)).
- **Edad mínima**: la LOPDGDD sitúa el consentimiento del menor en 14 años en España; por debajo hace
  falta autorización parental. Recomendación con multimedia + capa social: **16+**, validado en registro.
  **También cuando se entra con Google** (Fase 7): Google no dice la edad ni acepta los términos por
  nadie, así que el alta con Google no crea la cuenta hasta que la persona rellena las dos cosas
  ([ADR-035](ARCHITECTURE.md#adr-035--entrar-con-google-solo-identidad-y-la-cuenta-sigue-siendo-de-kaizu)).
  La casilla de la evidencia sigue aparte y sin marcar, por lo mismo de siempre.
- **DPA firmado** con el proveedor de almacenamiento y registro de actividades de tratamiento.

### 6.2 Límites de media

Tamaño máximo 10 MB foto / 50 MB vídeo · duración máxima de vídeo 30 s · transcodificación y
compresión en la subida. Sin esto, el coste por usuario activo crece sin techo justo en las fases
donde no hay ingresos.

### 6.3 Moderación de contenido

Distinto de detectar trampas, que era lo único contemplado. Desde el momento en que la evidencia se
comparte con otra persona —Fase 2 con la corrección de [§5](#5-pieza-social-mínima-en-el-mvp), Fase 3
sin ella— existe una plataforma de subida de imágenes entre usuarios:

- Clasificación automática de contenido explícito en la subida (Rekognition / Cloudflare Images / Hive).
- Botón de reporte en cada evidencia visible por terceros, con cola en el panel admin.
- Bloqueo de usuario y borrado de evidencia como acciones de admin.

Es una tarea propia de Fase 2, no un apartado del panel admin genérico ya listado.

### 6.4 Colusión en la validación por pares (Fase 3)

En clanes de 3-6 personas el equilibrio natural es aprobarse todo mutuamente, y eso destruye la
integridad que es el diferenciador. Mitigaciones:

- Jurado formado por miembros de **otro** clan.
- Tasa de aprobación del validador como señal de calidad: quien aprueba el 100% deja de contar.
- Peso de voto según reputación acumulada.

---

## 7. Observabilidad y calidad

- **Analítica de producto**: las métricas de §8 dicen "trackear desde Fase 2" y no había tarea que las
  implementara ni herramienta en el stack. **Añadir a Fase 0** (instrumentar es trivial al principio y
  doloroso después): PostHog con hosting EU o equivalente. Eventos: `signup`, `habit_created`,
  `evidence_submitted`, `day_closed`, `hp_zero`, `streak_broken`, `buddy_invited`, `buddy_accepted`.
- **Tests**: la Fase 0 configuraba CI que ejecuta tests que nadie escribe hasta la Fase 2. La lógica de
  HP/racha/XP es pura, determinista y crítica: tests unitarios desde la primera línea, con casos de
  cambio de zona horaria, día parcialmente cumplido, worker ejecutado dos veces y días atrasados.
  Añadir pytest + factories a Fase 0.
- **Backups**: no aparecían en ninguna fase. PITR del proveedor gestionado o `pg_dump` diario cifrado a
  bucket, más una **prueba de restauración** antes de abrir el MVP al público. Un backup que nunca se ha
  restaurado no es un backup.
- **Exportación de datos**: el principio 5 de §1 promete que todo el progreso es exportable y no había
  tarea hasta Fase 4. Un export JSON/CSV crudo en Fase 2 son un par de horas y cubre a la vez el
  principio declarado y el derecho de portabilidad; la analítica avanzada puede esperar a Fase 4.

---

## 8. Fases reordenadas

**Fase 0** — añadir:
- Worker de tareas programadas desplegado.
- Decisiones de privacidad y almacenamiento (región, retención, límites, cifrado).
- Analítica instrumentada.
- pytest + factories.
- Backups con restauración probada.

**Fase 1** — añadir: ✅ **hecho**
- `timezone` en el registro (detectada del navegador, editable).
- Cooldown de cambio de hábitos.
- Separación plantilla/instancia en el modelo.

**Fase 2** — añadir: ✅ **hecho**
- Compañero: invitación, vista del día ajeno, reacción.
- Cierre de día idempotente en el worker.
- Moderación automática de contenido y flujo de reporte.
- Export de datos.
- Economía mínima de coins, o su retirada del HUD.
- Modo descanso.

Lo único que quedó a medias de esta lista es la **clasificación automática de contenido
explícito**: el punto de conexión está escrito y el backend por defecto no clasifica nada
([ADR-017](ARCHITECTURE.md#adr-017--moderación-el-phash-se-implementa-el-clasificador-se-deja-enchufado)).
La parte que sí funciona —y la que era irreversible— es la huella perceptual: se guarda
desde la primera evidencia, porque a los 90 días ya no habría contra qué comparar.

**Fase 3** — quitar lo adelantado a Fase 2; añadir jurado cruzado entre clanes y reputación de validador.

**Fase 5** — la lista de candidatos al tier premium de PROJECT.md se ha resuelto en la
propia fase y con una regla que no estaba escrita en ningún sitio: **premium no compra
ventaja de juego**. De los cinco candidatos, cuatro la incumplían y están rechazados con su
motivo ([ADR-029](ARCHITECTURE.md#adr-029--premium-no-compra-ventaja-de-juego)). La
consecuencia asumida es un tier flaco, y el precio tendrá que reflejarlo.

**Fase 4** — sin cambios.

**Fase 6** — el título de la fase ("app móvil nativa") ya no describe lo que se ha hecho ni
lo que conviene hacer. La evaluación que pedía su primera tarea concluyó que aquí no hay una
lógica de negocio de cliente que reusar —está en el backend— y que una segunda base de
código, para un producto sin un solo usuario, es la forma más cara de no saber si el
producto interesa
([ADR-033](ARCHITECTURE.md#adr-033--la-app-móvil-es-la-web-instalada-no-una-segunda-base-de-código)).
La app es la web instalada, y la de Google Play será esa misma web envuelta. Nativo de
verdad hay uno solo pendiente, y con nombre: el puente de salud que Apple Health y Health
Connect exigen.

También queda claro que **la fase no podía cerrarse entera**: su tercera tarea es publicar
en dos tiendas, y eso depende de un despliegue que sigue pendiente desde la Fase 2, de dos
cuentas de pago y de semanas de revisión ajena. Es la segunda fase seguida —tras la 5 y su
"ajustar la propuesta según datos reales"— que topa con el mismo muro: **el despliegue es
ya la dependencia que bloquea el trabajo, no una tarea atrasada más.**

**Coste de la reordenación**: unas semanas de retraso del MVP. Se asume porque todo lo añadido es de
la categoría que no se puede retrofittear barato —zonas horarias, instrumentación, región de datos y
esquema del histórico—. Lo que sí se pospone sin coste (analítica avanzada, integraciones, IA) ya
estaba correctamente pospuesto en PROJECT.md.

---

## 9. Decisiones abiertas

| # | Decisión | Opciones | Estado |
|---|---|---|---|
| A1 | ¿Sube el compañero a la Fase 2? | Sí (recomendado) / No | **Cerrada: sí.** Implementado en Fase 2: invitación por enlace con código hasheado, pantalla del día ajeno y aviso in-app. El aplauso se retiró el 14 de septiembre de 2026 |
| A2 | Coins en Fase 2 | Economía mínima (recomendado) / fuera del HUD hasta Fase 3 | **Cerrada: economía mínima.** +10 por día perfecto, +50 por nivel; escudo de racha a 500, con tope de 3 acumulables |
| A3 | Edad mínima | 14 (mínimo legal en España) / 16 (recomendado) | **Cerrada en Fase 1: 16**, validada en el registro contra la fecha de nacimiento. Sigue siendo configurable (`MIN_SIGNUP_AGE`) por si el análisis del público objetivo la mueve |
| A4 | Retención de evidencia | 90 días (recomendado) / histórico permanente | **Cerrada: 90 días**, y con job que lo ejecuta (`purge_evidence`). Se apuntó como candidato al premium de Fase 5 y **se ha descartado ahí**: cobrar por conservar fotos personales más tiempo invierte el principio de retención en vez de respetarlo ([ADR-029](ARCHITECTURE.md#adr-029--premium-no-compra-ventaja-de-juego)) |

**Cerradas en la Fase 2**, además de A1, A2 y A4:

- **El escudo protege la racha, no la vida.** Si protegiera las dos cosas, comprar escudos
  sería comprar inmunidad y el riesgo dejaría de existir. Hay tope de 3 acumulables por la
  misma razón: sin él, quien lleva medio año jugando no vuelve a perder una racha nunca.
- **La evidencia en revisión cuenta para el día.** Marcarla como dudosa no puede restar HP
  antes de que un humano la mire: la cola protege a los demás de la evidencia falsa, no
  castiga por adelantado al que da un falso positivo.
- **Rechazar una evidencia no baja de nivel.** Se revierte el XP y se avisa, pero quitar un
  nivel que la persona vio ganar convierte un caso de moderación en un motivo para
  desinstalar. El XP revertido ya impide que ese fraude cuente hacia el siguiente nivel.
- **El bloqueo por HP 0 no cierra el registro de hábitos.** Es la única salida (un día
  completo devuelve 30 HP), así que bloquearlo sería una trampa sin puerta. Lo que sí se
  cierra es la tienda, el modo descanso y las invitaciones de compañero.
- **Un día sin hábitos programados no cuenta para la racha, pero tampoco la rompe.** El
  hábito de 5 días/semana no puede sangrar los otros dos, ni regalar racha por no hacer
  nada.
- **La recuperación de días atrasados se limita a 30 días.** Quien lleva dos meses fuera
  está bloqueado desde el quinto día; los días anteriores a la ventana no se cierran y la
  boleta los presenta como días sin datos, no como días fallados.
- **Solo se puede reportar la evidencia del compañero.** Es lo único visible de otra
  persona, y aceptar cualquier id convertiría el endpoint en una forma de averiguar qué
  registros existen sin haberlos visto.

**Cerradas en la Fase 1** además de A3:

- **Consentimiento de evidencia**: casilla separada de los términos, **no obligatoria** para crear
  la cuenta y revocable desde el perfil. Impedir el registro a quien no la marca convertiría el
  consentimiento del art. 9 en una condición del servicio, que es justo lo que la norma no admite.
  A partir de Fase 2, sin ella no se puede subir evidencia.
- **Verificación de email**: no bloquea el acceso en Fase 1 —el usuario recién registrado tiene que
  poder elegir sus hábitos sin salir a buscar un correo—, y sí bloqueará la subida de evidencia en
  Fase 2. El interruptor ya existe (`REQUIRE_VERIFIED_EMAIL`).
- **Mínimo de 3 hábitos activos**: se comprueba y se comunica, pero no se impone al desactivar. Con
  el daño normalizado por número de hábitos ([§2.1](#21-hp)), tener menos no da ventaja mecánica, y
  retener a alguien dentro de una lista de hábitos que ya no quiere es la clase de fricción que
  acaba en desinstalación.
- **OAuth de Google**: ~~pospuesto a Fase 2~~. **Cerrada en la Fase 7**
  ([ADR-035](ARCHITECTURE.md#adr-035--entrar-con-google-solo-identidad-y-la-cuenta-sigue-siendo-de-kaizu)):
  se pide identidad y nada más, no se guarda ninguna credencial de Google, y la cuenta sigue siendo
  de Kaizu. Fueron cinco fases de retraso, y el modelo lo admitió sin migración de datos como estaba
  previsto: solo hizo falta añadir una columna.

Heredadas de §9 de PROJECT.md: **monorepo** y **JWT propio** quedaron cerradas en la Fase 0
([ADR-001](ARCHITECTURE.md#adr-001--monorepo) y
[ADR-002](ARCHITECTURE.md#adr-002--autenticación-jwt-propio)). Sigue abierta la disponibilidad
real de dominio y marca "Kaizu", que bloquea la identidad visual de la Fase 1.
