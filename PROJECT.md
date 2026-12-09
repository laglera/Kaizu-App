# PROJECT.md — Kaizu

> App/web de hábitos gamificada, sin componente de dinero/apuestas: el motor de enganche es la comunidad, la evidencia real y la progresión.

---

## 1. Visión y propuesta de valor

Una plataforma donde el usuario construye hábitos reales (no checkboxes vacíos) mediante:

- **Evidencia obligatoria** (foto, video o texto) por cada hábito completado — no basta con marcar "hecho".
- **Gamificación con riesgo real**: XP, niveles, ligas, rachas y un sistema de HP que baja si fallas y te bloquea si llega a 0.
- **Comunidad como motor de compromiso**, no dinero: clanes pequeños, retos entre amigos, ligas por temporada, validación por pares.
- **Personalización total de hábitos**, frente a modelos rígidos con hábitos fijos iguales para todos los usuarios.

**Diferenciador clave**: apostamos por progreso personalizado + presión social positiva + evidencia verificable, sin meter dinero ni apuestas de por medio ni regulación financiera desde el día 1. Monetización futura vía suscripción premium (ver Fase 5), no vía apuesta.

### Principios de diseño
1. El **gratuito debe ser el juego completo**, sin capar la mecánica central (solo features avanzadas o de conveniencia van en premium).
2. **Evidencia sobre intención**: cualquier hábito debe poder demostrarse, no solo declararse.
3. **Riesgo, pero no castigo excesivo**: el sistema de HP debe generar tensión sin frustrar al punto de abandono.
4. **Comunidad pequeña > leaderboard global**: los clanes de 3-6 personas retienen mejor que rankings anónimos masivos.
5. **Todo dato de progreso es exportable y del usuario** (transparencia, sin vendor lock-in de datos).

---

## 2. Público objetivo

- Usuarios 18-35 años que ya usan apps de productividad/hábitos (Duolingo, Strava, Habitica) y buscan algo con más "mordida" psicológica.
- Perfil que responde bien a gamificación social (estudiantes, profesionales jóvenes, gente con TDAH o dificultad de autogestión).

---

## 3. Alcance funcional (resumen ejecutivo)

> **Desde el 3 de octubre de 2026 Kaizu no es un juego** ([ADR-046](ARCHITECTURE.md#adr-046--fuera-el-juego-sin-vida-xp-niveles-rachas-ligas-retos-ni-insignias)):
> fuera la vida, el XP, los niveles y ligas, las rachas, los retos, las insignias y la
> dificultad. Donde esta visión habla de gamificación, describe lo que hubo.
>
> **Y la web tiene una sola pantalla con sesión**: el panel con el
> resumen anual, las tareas de hoy y el calendario
> ([ADR-044](ARCHITECTURE.md#adr-044--una-sola-pantalla-con-sesión-y-todo-en-cristal-sobre-una-escena)),
> con el sistema visual de papel, tinta e índigo
> ([ADR-047](ARCHITECTURE.md#adr-047--papel-tinta-y-un-solo-color-en-lugar-de-cristal-sobre-una-escena)).
> Lo que esta tabla y las fases describen sigue en el backend, pero la mayor parte no tiene
> pantalla hasta que se decida devolvérsela.

| Bloque | Incluido en MVP | Fase posterior |
|---|---|---|
| Auth y perfil | Sí | — |
| Hábitos personalizables (biblioteca + custom) | Sí | Dificultad adaptativa (Fase 4, hecha) |
| Evidencia + validación | Evidencia simple, autoaprobada | Validación por pares / IA (Fase 3) |
| XP, niveles, HP, racha | Sí | Ligas por temporada (Fase 3) |
| Clanes / grupos pequeños | No | Fase 3 |
| Retos entre amigos | No | Fase 3 |
| Integraciones wearables | No | Strava en Fase 4, hecha; Apple Health y Health Connect exigen un puente nativo que la Fase 6 no construye (ADR-033) |
| Dashboard / analítica exportable | Básico | Avanzado (Fase 4, hecha) |
| Suscripción premium | No | Fase 5, hecha |
| App móvil | No | Fase 6, hecha a medias: se instala desde el navegador; las tiendas esperan al despliegue |

---

## 4. Stack técnico propuesto

> Ajustable según lo que Claude Code recomiende al arrancar, pero esta es la base de partida.

- **Frontend web**: Next.js (React) + TypeScript + Tailwind CSS.
- **Backend**: FastAPI (Python) — reutiliza experiencia previa del desarrollador con FastAPI.
- **Base de datos**: PostgreSQL (relacional, encaja bien con XP/niveles/relaciones de usuarios-clanes).
- **Autenticación**: JWT propio o Auth0/Clerk si se prefiere delegar (a decidir en Fase 0).
- **Almacenamiento de evidencia (fotos/videos)**: S3-compatible (AWS S3, Cloudflare R2, o similar).
- **App móvil**: evaluado en la Fase 6 y decidido en
  [ADR-033](ARCHITECTURE.md#adr-033--la-app-móvil-es-la-web-instalada-no-una-segunda-base-de-código):
  no hay segunda base de código. La aplicación instalable es esta misma web, y la de Google
  Play será esa web envuelta. La lógica que se pensaba reusar con React Native vive en el
  backend, así que no había nada que reusar.
- **Notificaciones push/email**: Fase 3 en adelante (recordatorios de racha, hábitos pendientes).
- **Hosting**: Vercel (frontend) + Railway/Render/Fly.io (backend) para empezar barato y escalar después.

---

## 5. Modelo de datos (entidades clave — borrador inicial)

- **User**: id, email, username, avatar, fecha_registro, nivel, xp_total, hp_actual, hp_max, racha_actual, racha_maxima, coins (moneda in-app cosmética).
- **Habit**: id, user_id (o global si es de biblioteca), nombre, descripción, tipo_evidencia (foto/video/texto/checkbox), criterio_de_éxito, frecuencia (diario/semanal/custom), activo (bool).
- **HabitLog**: id, habit_id, user_id, fecha, evidencia_url, estado (pendiente/aprobado/rechazado), xp_otorgado, timestamp.
- **Clan** (Fase 3): id, nombre, descripción, miembros (relación N:M con User), fecha_creación.
- **Challenge** (reto entre amigos, Fase 3): id, tipo, participantes, duración, estado, criterio_de_éxito.
- **Season/League** (Fase 3): id, nombre, fecha_inicio, fecha_fin, umbral_de_liga.
- **Notification** (Fase 3+): id, user_id, tipo, contenido, leído (bool).

---

## 6. Mecánica de juego (detalle)

### XP y niveles
- Cada hábito completado con evidencia aprobada otorga XP (valor configurable por hábito o fijo, a decidir).
- 50 niveles distribuidos en ligas (patrón probado y efectivo: Bronce, Plata, Oro, Platino, Diamante, por ejemplo).

### HP (puntos de vida)
- Empieza en un máximo (ej. 1000).
- Cada hábito fallado en el día resta HP (ej. -5 por hábito, o -X según regla que se defina).
- Al llegar a 0, la cuenta se "bloquea" (limita funciones) hasta que el usuario haga una acción de recuperación (completar un mini-reto, esperar X días, o similar — a definir sin fricción excesiva para no espantar usuarios).

### Racha
- Días consecutivos cumpliendo el mínimo de hábitos configurados por el usuario.
- Opcional: "escudo de racha" (protege 1 fallo) como recompensa por logros o compra con coins cosméticos.

### Evidencia y validación (evolución por fases)
- **MVP**: el usuario sube evidencia, se autoaprueba (o aprobación simple sin IA/pares) — prioridad es lanzar rápido y validar retención.
- **Fase 3**: validación por pares dentro del clan (anónima, tipo "jurado" de 2-3 miembros) + primera capa de moderación automática (detectar imágenes duplicadas/reusadas).
- **Fase 4**: verificación de plausibilidad con un modelo de visión, tras consentimiento explícito y sin poder rechazar nada por su cuenta (ADR-026).

---

## 7. Fases de desarrollo

> Cada fase debe cerrarse con una app funcional y desplegable, no features a medias. El objetivo es poder lanzar un MVP usable ya en la Fase 2.

---

### **FASE 0 — Setup y arquitectura base**
**Objetivo**: dejar el proyecto listo para desarrollar features sin fricción técnica.

**Tareas**:
1. Inicializar repositorio (frontend + backend, monorepo o repos separados — decidir y documentar la elección).
2. Configurar Next.js + TypeScript + Tailwind en frontend.
3. Configurar FastAPI + estructura de carpetas (routers, models, schemas, services) en backend.
4. Configurar PostgreSQL local (Docker Compose) y conexión vía SQLAlchemy/SQLModel + Alembic para migraciones.
5. Configurar linting/formatting (ESLint+Prettier en frontend, Ruff/Black en backend).
6. Configurar CI básico (GitHub Actions: lint + tests en cada PR).
7. Definir estructura de variables de entorno (.env.example) y documentar cómo levantar el proyecto localmente.
8. Elegir y montar solución de autenticación (JWT propio vs Clerk/Auth0) — documentar decisión con pros/contras.
9. Configurar almacenamiento de archivos (S3/R2) con bucket de desarrollo.

**Entregable**: repo funcional, "Hola mundo" full-stack desplegado (frontend hablando con backend, backend hablando con DB), pipeline de CI en verde.

---

### **FASE 1 — Auth, perfil y hábitos personalizables**
**Objetivo**: usuario puede registrarse, crear su perfil y configurar sus hábitos.

**Tareas**:
1. Registro/login (email+password mínimo; OAuth Google como stretch goal).
2. Modelo de perfil de usuario (avatar, username, datos básicos).
3. CRUD de hábitos: biblioteca de hábitos predefinidos (salud, social, lectura, dopamina/pantalla, meta personal, sueño, alimentación...) + opción de crear hábito custom (nombre, criterio de éxito, tipo de evidencia).
4. Selector de 3-5 hábitos activos por usuario (límite configurable).
5. Pantalla de perfil/dashboard básico (sin XP todavía, solo estructura visual).
6. Diseño del sistema visual (design tokens, paleta, tipografía) — coherente con identidad de marca a definir.

**Entregable**: usuario puede crear cuenta, elegir/crear sus hábitos y verlos en su perfil.

---

### **FASE 2 — Núcleo del juego: evidencia, XP, HP, racha (MVP lanzable)**
**Objetivo**: cerrar el loop principal de la app. Esta fase termina en un MVP que ya se puede lanzar a usuarios reales.

**Tareas**:
1. Flujo de "completar hábito hoy": subir evidencia (foto/video/texto según tipo definido).
2. Lógica de aprobación simple (auto-aprobación en MVP, con posibilidad de moderación manual básica desde un panel admin mínimo).
3. Cálculo de XP por hábito aprobado y actualización de nivel del usuario.
4. Sistema de HP: resta por hábito fallado, bloqueo en 0, pantalla de "cuenta bloqueada" con camino de recuperación simple.
5. Cálculo y visualización de racha (días consecutivos).
6. HUD principal (barra superior con nivel, HP, racha, coins) — visible y siempre presente en la interfaz.
7. Vista de "boleta"/resumen de progreso: estadísticas acumuladas en 30 días (minutos de ejercicio, páginas leídas, etc., si aplica al tipo de hábito).
8. Notificación in-app simple de "hábito pendiente hoy" (sin push todavía).
9. Panel admin mínimo para moderar evidencia reportada/dudosa.
10. Testing end-to-end del loop completo (crear hábito → completar → ganar XP → subir de nivel → fallar → perder HP).
11. Despliegue a producción (dominio, hosting, monitorización básica de errores — Sentry o similar).
    **PENDIENTE (1 de septiembre de 2026).** Es lo único de la Fase 2 sin cerrar y no es un
    olvido: exige una base de datos gestionada y un hosting de pago, y la decisión fue no
    contratar nada por ahora. Todo lo demás está listo para pulsar el botón —`render.yaml`
    revisado, runbook en [DEPLOY.md](DEPLOY.md), Sentry inerte a la espera de DSN—, y el
    frontend está desplegado en Vercel sin API detrás, así que hoy enseña pantallas que no
    pueden hacer login.

**Entregable**: **MVP público**. Un usuario puede registrarse, elegir hábitos, completar el ciclo diario con evidencia, ver su progreso (XP, nivel, HP, racha) y su boleta de estadísticas.

---

### **FASE 3 — Comunidad y competición social (motor de retención)**
**Objetivo**: construir mecánicas sociales que sean el verdadero motor de retención, sin depender de dinero de por medio.

**Tareas**:
1. Clanes/escuadras: crear/unirse a un clan de 3-6 personas, ver evidencia y progreso de compañeros de clan.
2. Validación por pares: sistema de "jurado" donde miembros del clan aprueban/rechazan evidencia ajena (anónimo o no, a decidir con tests A/B).
3. Ligas por temporada: subir/bajar de liga según XP semanal/mensual, sin premio en metálico, solo estatus (ej. Bronce → Plata → Oro...).
4. Retos entre amigos: invitar a un amigo a un reto de X días en un hábito concreto, con progreso compartido.
5. Sistema de logros/insignias cosméticas (sin valor monetario, solo estatus/coleccionable).
6. "Boleta" compartible en redes sociales (imagen generada automáticamente con estadísticas de 30 días) — canal de crecimiento orgánico.
7. Notificaciones push (recordatorios de hábito, actividad de clan, cambios de liga).
8. Chat básico dentro del clan (opcional, evaluar complejidad vs valor).

**Entregable**: la app pasa de ser individual a tener una capa social real que impulsa retención y crecimiento orgánico.

**COMPLETADA (1 de septiembre de 2026).** Las ocho tareas, con estas decisiones que conviene
conocer antes de tocarlas:

1. **Clanes** de 3 a 6 personas, por enlace y sin buscador: un directorio convertiría en
   superficie de acoso un sitio donde se comparten fotos personales.
2. **Validación por pares** detrás de un interruptor por clan y apagada por defecto
   ([ADR-020](ARCHITECTURE.md#adr-020--la-validación-por-pares-vive-detrás-de-un-interruptor-por-clan)).
   Deciden dos votos; a las 48 horas se aprueba sola, porque el silencio del clan no puede
   ser un veredicto.
3. **Ligas semanales** por XP de la semana, cinco divisiones, sin premio en metálico. Sube
   el 30% y baja el 20%, y con menos de tres personas no se mueve nadie.
4. **Retos** de 3 a 30 días, uno a la vez, cada cual con su propio hábito. El plazo arranca
   el día siguiente a aceptar
   ([ADR-042](ARCHITECTURE.md#adr-042--el-reto-empieza-el-día-siguiente-a-aceptarlo)) y
   abandonar cuenta como perder.
5. **Catorce insignias** que no dan nada: se conceden mirando el estado y nunca se retiran.
6. **Boleta compartible** con imagen para redes, como copia congelada y solo con agregados
   ([ADR-021](ARCHITECTURE.md#adr-021--la-boleta-compartida-es-una-copia-no-una-consulta)).
7. **Push** por Web Push con VAPID, sin servicio contratado
   ([ADR-022](ARCHITECTURE.md#adr-022--el-push-es-web-push-con-vapid-sin-servicio-contratado)).
   Solo se empuja lo que caduca.
8. **Tablón del clan** en vez del chat que pedía la tarea, que estaba marcada como "evaluar
   complejidad vs valor". La evaluación: un chat completo entre seis personas que comparten
   fotos trae moderación de mensajería privada, historial que exportar en un RGPD y una
   superficie de acoso que el resto del producto evita. Lo que hacía falta —avisar de una
   lesión antes de que lo lean como abandono— cabe en un tablón.

El OAuth de Google que la Fase 2 dejó apuntado para esta fase **sigue pendiente**: no
estaba entre las ocho tareas y no se puede probar sin credenciales de Google.

---

### **FASE 4 — Personalización avanzada e integraciones**
**Objetivo**: profundizar en adaptabilidad real y verificación automática.

**Tareas**:
1. Dificultad adaptativa: el sistema ajusta el reto sugerido según histórico del usuario (ej. si lleva 60 días corriendo 30 min, sugerir subir a 45 min).
2. Integraciones con wearables/apps de salud: Apple Health, Google Fit, Strava — verificación automática de hábitos de ejercicio sin depender de foto manual.
3. Dashboard de analítica avanzada: gráficas de tendencia, exportación de datos (CSV/PDF).
4. Exploración de IA para verificación de plausibilidad de evidencia (ej. detectar si una foto de "leyendo" es coherente, sin ser invasivo con la privacidad).
5. Biblioteca de hábitos ampliada + posibilidad de que la comunidad proponga/vote nuevos hábitos predefinidos.
6. Modo "sin evidencia obligatoria" opcional para hábitos de bajo riesgo de trampa (a evaluar si mantiene la integridad del sistema).

**Entregable**: app significativamente más inteligente y conectada al ecosistema de salud/productividad del usuario.

**COMPLETADA (2 de septiembre de 2026).** Las seis tareas, con estas decisiones que
conviene conocer antes de tocarlas:

1. **Dificultad adaptativa que propone y no aplica**
   ([ADR-023](ARCHITECTURE.md#adr-023--la-dificultad-adaptativa-propone-aplicar-lo-decide-la-persona)).
   Mira 21 días: por encima del 90% de cumplimiento propone subir el listón, por debajo del
   40% bajarlo, y en medio no dice nada. Si el hábito mide algo mueve la meta —que no toca
   el balance—; si no, la dificultad, que sí, y siempre un escalón. Tres frenos: una
   propuesta pendiente por hábito, 21 días de espera y una pasada semanal.
2. **Wearables: Strava y solo Strava**
   ([ADR-024](ARCHITECTURE.md#adr-024--wearables-strava-sí-apple-health-y-google-fit-no-todavía)).
   Apple Health no tiene API de servidor y las Fit APIs de Google están retiradas: las dos
   solo se leen desde el dispositivo, así que su sitio es la Fase 6. La actividad importada
   es evidencia de pleno derecho —da el XP de siempre, porque su autor no puede
   fabricarla— y nunca marca un hábito en silencio.
3. **Analítica con comparación** y PDF impreso por el navegador
   ([ADR-025](ARCHITECTURE.md#adr-025--el-pdf-lo-imprime-el-navegador-no-lo-genera-el-servidor)):
   tendencia semanal, calendario, día de la semana que se cae y hábito a hábito, cada
   periodo contra el anterior. Sin librería de gráficos y sin generador de PDF en el
   servidor.
4. **IA de plausibilidad con cuatro reglas**
   ([ADR-026](ARCHITECTURE.md#adr-026--la-ia-juzga-plausibilidad-no-identidad-y-nunca-decide-sola)):
   consentimiento aparte y apagado por defecto, solo viajan la foto y el criterio, la IA no
   rechaza nada —manda a revisión humana y el día sigue contando— y ante la duda, plausible.
   Corre en el worker, no en la subida.
5. **Catálogo de 28 a 49 hábitos**, todos con su meta, y propuestas de la comunidad donde
   **el voto ordena la cola pero aprobar es humano**
   ([ADR-027](ARCHITECTURE.md#adr-027--el-voto-ordena-la-cola-del-catálogo-aprobar-es-una-decisión-humana)).
   Una propuesta abierta por persona y rechazo con motivo.
6. **Modo sin evidencia, evaluado y acotado**
   ([ADR-028](ARCHITECTURE.md#adr-028--el-modo-sin-evidencia-existe-cuesta-la-mitad-y-no-sale-de-tu-lista)):
   la tarea pedía evaluar si mantiene la integridad del sistema, y la respuesta es que sí
   con tres condiciones —uno solo, la mitad de XP y fuera de retos, jurado e insignias—.
   El HP y la racha no cambian, y el día marcado sin prueba se enseña como tal.

Sigue **pendiente el OAuth de Google**, por tercera fase consecutiva: no ha estado entre
las tareas de ninguna y no se puede probar sin credenciales de Google.

---

### **FASE 5 — Monetización (premium, sin apuestas)**
**Objetivo**: introducir ingresos sostenibles sin modelo de apuestas ni prize pool.

**Tareas**:
1. Definir tier premium: candidatos a incluir — clanes ilimitados/más grandes, analítica avanzada, escudos de racha extra, personalización visual (skins/temas), soporte prioritario.
2. Integración de pasarela de pago (Stripe).
3. Panel de gestión de suscripción para el usuario (upgrade/downgrade/cancelación).
4. Métricas de conversión free→premium y ajuste de la propuesta según datos reales de uso de Fases 2-4.

**Entregable**: modelo de negocio sostenible sin fricción regulatoria de apuestas/loterías.

**COMPLETADA (3 de septiembre de 2026).** Las cuatro tareas, con estas decisiones que
conviene conocer antes de tocarlas:

1. **Premium no compra ventaja de juego**
   ([ADR-029](ARCHITECTURE.md#adr-029--premium-no-compra-ventaja-de-juego)). Ni XP, ni HP,
   ni racha, ni puesto en la liga, ni insignias. Lo que queda es corto y decirlo corto es
   parte de la decisión: la analítica de 90 días y de un año —el mes es de todos—, cuatro
   temas de color y un distintivo que ven los compañeros de clan. De los cinco candidatos
   que proponía esta fase, cuatro tocaban el juego y están **rechazados con su motivo, a la
   vista en la propia pantalla**: escudos de racha (sería pagar por no fallar), clanes más
   grandes (lo compraría uno para cambiárselo a los otros cinco), más hábitos o retos a la
   vez (más XP con otro nombre) y soporte prioritario (vender una cola que no existe).
   Exportar los datos y conservar las fotos más tiempo tampoco: lo primero es un derecho
   del RGPD y lo segundo invierte la retención de 90 días en lugar de respetarla.
2. **El pago ocurre en Stripe y el precio lo dice Stripe**
   ([ADR-030](ARCHITECTURE.md#adr-030--el-pago-ocurre-en-stripe-y-el-precio-lo-dice-stripe)).
   Checkout y el portal de facturación, los dos alojados: ni un número de tarjeta pasa por
   este servidor. El importe no se escribe en ninguna variable nuestra —dos sitios donde
   escribir un precio son dos sitios que pueden discrepar—.
3. **El webhook es lo único que enciende premium**
   ([ADR-031](ARCHITECTURE.md#adr-031--el-webhook-es-la-única-fuente-que-enciende-premium)).
   Volver de Checkout significa que el navegador volvió, no que el cobro saliera bien.
   Firma, idempotencia y aplicación, en ese orden. Un cobro fallido no es una baja: se
   conserva el acceso hasta el final del periodo pagado.
4. **La gestión, dentro de la app; la tarjeta, fuera.** Apagar y encender la renovación se
   hace desde `/premium` porque cancelar tiene que costar lo mismo que suscribirse; el
   plan, la tarjeta y los datos fiscales van al portal de Stripe, que sabe prorratear. Las
   facturas se listan dentro.
5. **La conversión se mide dos veces**
   ([ADR-032](ARCHITECTURE.md#adr-032--la-conversión-se-mide-contra-la-base-de-datos-además-de-en-posthog)):
   el camino en PostHog y el estado en la base de datos, porque la analítica está apagada
   por defecto. Dos tasas y no una: sobre el total y sobre las cuentas activas, que es la
   honesta.

**Lo que esta fase no ha podido cerrar** es la segunda mitad de la tarea 4 —ajustar la
propuesta según datos reales de uso—, y no por olvido: **no hay usuarios reales**, porque
el despliegue a producción sigue pendiente desde la Fase 2. Lo que sí se entrega son los
umbrales que dispararán ese ajuste, escritos ahora que no hay ninguna cifra que justificar.
Falta también **el precio concreto**, que no se escribe en el código a propósito: lo fija
Stripe, y decidirlo exige la misma conversación que no se puede tener sin usuarios.

Sigue **pendiente el OAuth de Google**, por cuarta fase consecutiva, por el mismo motivo de
siempre: no ha estado entre las tareas de ninguna y no se puede probar sin credenciales de
Google.

---

### **FASE 6 — App móvil nativa (a evaluar tras validar la web)**
**Objetivo**: llevar la experiencia a móvil nativo si la retención web lo justifica.

**Tareas**:
1. Evaluación técnica: React Native (reuso de lógica de negocio) vs Flutter vs PWA reforzada.
2. Port de las features clave: HUD, completar hábito con evidencia (cámara nativa), notificaciones push nativas.
3. Publicación en App Store / Google Play.

**Entregable**: app móvil publicada, con paridad de features respecto a la web en el núcleo del juego.

**COMPLETADA (4 de septiembre de 2026), con una salvedad que va primero porque cambia lo
que significa "completada": la tarea 3 pide publicar en las tiendas y no se puede
ejecutar.** Hace falta la web en producción —pendiente desde la Fase 2—, dos cuentas de
pago y semanas de calendario de revisión. Lo que se entrega en su lugar es el camino entero
escrito y la única pieza de código que la web debe aportar. Las decisiones:

1. **La app móvil es esta misma web instalada**
   ([ADR-033](ARCHITECTURE.md#adr-033--la-app-móvil-es-la-web-instalada-no-una-segunda-base-de-código)).
   La evaluación que pedía la tarea 1 se hizo contra lo que hay: el "reuso de lógica de
   negocio" que este documento daba por hecho al apuntar a React Native no existe, porque
   la aritmética del juego está en el backend y el frontend son Server Components, Server
   Actions y sesión en cookies. A React Native no viaja nada de eso salvo los tipos; a
   Flutter, ni los tipos. Se decide **PWA reforzada**, y **carcasa, no reescritura**, el
   día que haga falta plataforma nativa. Con tres disparadores escritos que obligarían a
   revisarlo, ahora que no hay ninguna cifra que justificar.
2. **Lo que la tarea 2 llama "port" no era un port.** La cámara ya se abre desde el
   formulario de evidencia, el push es Web Push desde la Fase 3 y el HUD es la misma
   pantalla. Lo que faltaba era que la aplicación se instalara y se comportara como
   instalada: manifiesto con identidad, ámbito, accesos directos e icono recortable; icono
   de Apple, sin el cual iOS pone en la pantalla de inicio una captura de la página; zonas
   seguras para la muesca y el indicador de inicio; y un sitio desde el que instalar, en la
   pantalla de avisos y no en el perfil, porque **en iPhone instalar es el requisito para
   que el push exista**.
3. **Una pantalla para cuando no hay red**
   ([ADR-034](ARCHITECTURE.md#adr-034--el-service-worker-guarda-una-pantalla-y-ninguna-más)).
   Instalada no hay barra de direcciones: un fallo de red dejaba una ventana sin salida. El
   service worker sigue sin guardar ni una pantalla del producto —una copia del HUD enseña
   el día de ayer— y ahora se registra al cargar, no al activar los avisos. **Sigue sin
   haber modo sin conexión**, y es deliberado: una cola de registros pendientes chocaría
   con que un día se cierra una vez y no se reabre.
4. **Google Play sí, App Store no** ([MOVIL.md](MOVIL.md)). Play acepta la web envuelta en
   una TWA, y para eso la web tiene que declarar la huella del certificado en
   `/.well-known/assetlinks.json`: está escrito e inerte hasta que existan las variables.
   El App Store rechaza por su directriz 4.2 una app que solo envuelve un sitio, así que
   iOS espera al puente de HealthKit que dejó abierto
   [ADR-024](ARCHITECTURE.md#adr-024--wearables-strava-sí-apple-health-y-google-fit-no-todavía)
   — que es, a la vez, la funcionalidad que la justificaría ante la revisión de Apple.
5. **La suscripción no cabe en la tienda tal cual está.** La política de pagos de Play
   obliga a vender los bienes digitales con su facturación, y Kaizu cobra por Stripe. Hay
   tres salidas y una recomendación: que la app de Play no venda nada y premium se contrate
   en la web. Es una decisión de negocio, depende del precio —que tampoco está fijado— y
   por eso queda escrita y no implementada.

**El "entregable: app móvil publicada" de esta fase no se ha cumplido y no podía
cumplirse.** Lo que sí está es todo lo que depende de este repositorio: la aplicación se
instala hoy en Android y en iPhone, con avisos, cámara y pantalla completa, y el camino a
Play es un runbook de una tarde el día que haya dominio y cuenta.

Sigue **pendiente el OAuth de Google**, por quinta fase consecutiva y por el mismo motivo
de siempre: no ha estado entre las tareas de ninguna y no se puede probar sin credenciales
de Google. **Es lo que hace la Fase 7.**

---

### **FASE 7 — Entrar con Google**
**Objetivo**: cerrar la única deuda de código que este documento nombra y ninguna fase
recogió.

> **Esta fase no estaba en el plan original, y conviene decir por qué está.** Las seis
> anteriores eran producto: qué hace la app. Al cerrar la Fase 6 no quedaba ninguna fase
> siguiente, y sí dos pendientes escritos: el **despliegue a producción** —que no depende
> de este repositorio sino de contratar hosting, y sigue exactamente donde lo dejó la Fase
> 2— y el **OAuth de Google**, aplazado cinco fases seguidas por el mismo motivo cada vez:
> no estaba entre las tareas de ninguna. De los dos, este es el que se puede hacer aquí
> dentro. El modelo lo esperaba desde la primera migración: `User.password_hash` es
> nullable a propósito, con un comentario que decía "el login con Google crea usuarios sin
> contraseña".

**Tareas**:
1. Verificación de la identidad de Google (OpenID Connect) y las reglas de qué pasa con
   cada cuenta: la que ya existe, la que existe con ese correo y la que no existe.
2. El botón y las pantallas: entrar, terminar de registrarse, y gestionar las formas de
   acceso desde el perfil.
3. Runbook de la consola de Google y documentación.

**Entregable**: se entra con Google en cualquier servidor que tenga las dos credenciales
configuradas, y en el que no las tenga la aplicación funciona exactamente igual que antes.

**COMPLETADA (5 de septiembre de 2026).** Las decisiones, en
[ADR-035](ARCHITECTURE.md#adr-035--entrar-con-google-solo-identidad-y-la-cuenta-sigue-siendo-de-kaizu):

1. **Solo identidad.** Se piden `openid email profile` y nada más, no se pide token de
   refresco y **no se guarda ninguna credencial de Google**: se canjea el código, se lee
   quién es la persona y se tira. Es la diferencia con Strava, donde el token se conserva
   cifrado porque hay que volver a preguntar cada hora; aquí no hay nada que volver a
   preguntar, así que no hay nada que cifrar ni que rotar.
2. **La cuenta sigue siendo de Kaizu.** Se guarda el `sub` del `id_token` y no el correo
   —el correo de una cuenta de Google puede cambiar, el `sub` no— en una columna de
   `user_account`, con el disparador escrito de cuándo eso tendría que convertirse en una
   tabla: el día que haya un segundo proveedor.
3. **Una cuenta nueva no se crea sola, y es lo que más forma le da al flujo.** Google no
   dice la edad ni acepta los términos por nadie, y Kaizu exige las dos cosas
   ([DECISIONS.md §6.1](DECISIONS.md)). Así que el vaivén no termina en una sesión sino en
   un token de registro de vida corta, y la persona rellena lo que falta. El correo va
   firmado dentro de ese token y no en el formulario: si viajara en el formulario,
   cualquiera podría darse de alta con la dirección de otro.
4. **Si el correo ya tiene cuenta, se vincula en vez de fallar.** No abre ninguna puerta
   nueva —quien controla ese buzón ya podía entrar pidiendo un restablecimiento— y evita
   una pantalla sin salida delante de alguien que acaba de demostrar que el correo es
   suyo. Un correo que Google **no** ha confirmado, en cambio, no entra.
5. **Desvincular exige tener contraseña**, y por eso se puede poner la primera desde el
   perfil. Sin ella, quitar Google es cerrarse la puerta desde dentro, y el botón ni se
   pinta.

**Inerte sin credenciales**, como Sentry sin DSN, la pasarela sin claves de Stripe o el
push sin VAPID: sin `GOOGLE_CLIENT_ID` y `GOOGLE_CLIENT_SECRET` el botón no se pinta —lo
decide el backend, no una variable del frontend— y la aplicación funciona exactamente como
antes. Falta, por tanto, **crear el cliente de OAuth en la consola de Google**, que no se
puede hacer sin dominio: las URIs de redirección se declaran una a una y exactas. El
runbook está en [DEPLOY.md §6 quater](DEPLOY.md).

**Sigue pendiente el despliegue a producción**, desde la Fase 2 y por el mismo motivo:
exige una base de datos gestionada y un hosting de pago, y la decisión fue no contratar
nada por ahora. Es lo que bloquea casi todo lo que queda — con una excepción, que es lo
que hace la Fase 8: hay trabajo que **hay que tener hecho antes** de desplegar, no después.

---

### **FASE 8 — Endurecer para producción**
**Objetivo**: cerrar lo que hace imprudente abrir esto al público, y que no depende de
contratar nada.

> **Por qué existe esta fase.** Al cerrar la Fase 7 todo lo pendiente que este documento
> nombraba estaba bloqueado por lo mismo: hosting, Stripe, credenciales de Google, cuenta
> de Play. Pero revisando el repositorio aparecieron tres cosas que no estaban en ninguna
> lista y que no esperan a nadie. El backend no tenía **ningún** límite de peticiones: los
> frenos escritos desde la Fase 3 cuentan contra una fila de la base de datos y suponen que
> hay sesión detrás, y los endpoints que más importa proteger son justo los que no la
> tienen. No había **ninguna cabecera de seguridad**, ni en la API ni en la web. Y la Fase 7
> había dejado, sin que nadie lo notara, un derecho del RGPD detrás de un trámite: borrar
> la cuenta exigía contraseña, y una cuenta abierta con Google no tiene ninguna.

**Tareas**:
1. Límite de peticiones en el borde: por IP en lo que se llama sin credenciales, por
   dirección donde lo que se raciona es el correo, y por cuenta en lo que cuesta dinero.
2. Cabeceras de seguridad en las dos mitades, con una política de contenido con nonce.
3. El borrado de cuenta que la Fase 7 dejó sin salida para quien entra con Google.

**Entregable**: la aplicación se puede abrir al público sin que la primera persona con un
script se lleve por delante el buzón de alguien, el servidor de correo o la reputación del
remitente; y quien entró con Google puede borrarse sin inventarse una credencial.

**COMPLETADA (7 de septiembre de 2026).** Las decisiones, en
[ADR-036](ARCHITECTURE.md#adr-036--el-límite-de-peticiones-se-cuenta-en-memoria-por-ip-y-solo-por-correo-donde-el-daño-es-el-correo),
[ADR-037](ARCHITECTURE.md#adr-037--las-cabeceras-de-seguridad-y-una-csp-con-nonce-que-se-genera-en-el-proxy)
y [ADR-038](ARCHITECTURE.md#adr-038--borrar-la-cuenta-se-confirma-con-la-credencial-que-esa-cuenta-tenga):

1. **El contador vive en memoria del proceso, no en Redis**, con la consecuencia dicha en
   voz alta: con varias réplicas el límite efectivo se multiplica por el número de
   procesos. Sirve igual para lo que se pone, y la interfaz está lista para cambiarlo.
2. **Se cuenta por IP y no por cuenta.** Limitar el login por dirección de correo parece
   más fino y es peor: le regala a cualquiera la forma de dejar fuera de su cuenta a otra
   persona fallando su contraseña unas cuantas veces. La excepción es
   `forgot-password`, donde lo que se raciona no es el acceso de nadie sino cuántos
   mensajes provoca un extraño hacia un buzón ajeno.
3. **`X-Forwarded-For` solo se lee contando saltos desde la derecha**, y por defecto no se
   lee en absoluto: esa cabecera la escribe cualquiera, y creérsela sin proxy propio
   delante es tanto como no tener límite.
4. **La política de contenido se genera con nonce en el proxy**, el único punto por el que
   pasan todas las navegaciones. Verificada contra el build de producción: el nonce de la
   cabecera es el mismo que llevan los scripts, y no queda ninguno inline sin él.
5. **Borrar la cuenta acepta la prueba que esa cuenta tenga** —contraseña, o pasar otra vez
   por Google— y la decide la cuenta, no quien pide el borrado: si se pudiera elegir, quien
   tuviera las dos se saltaría la que no conoce.

**Lo que esta fase deja escrito y hay que ajustar el día del despliegue**: dos variables
cuyo valor no se puede saber desde aquí, `TRUSTED_PROXY_HOPS` y `NEXT_PUBLIC_MEDIA_ORIGIN`.
Ninguna de las dos da error si está mal — simplemente deja de proteger. Están en
[DEPLOY.md §6 pre](DEPLOY.md) con cómo comprobarlas ya desplegado.

**La deuda que queda, y no depende de contratar nada**: el frontend no tiene ninguna suite
de tests, ni unitaria ni de navegador, frente a las cuarenta y pico del backend. La CSP y
el vaivén de borrado de esta fase se han verificado a mano contra el build. Es la
candidata natural a Fase 9. *(Hecho: la Fase 9 es exactamente eso.)*

**Sigue pendiente el despliegue a producción**, desde la Fase 2 y por el mismo motivo de
siempre. Lo que ya no es cierto es que abrirlo fuera imprudente por lo que faltaba dentro
del repositorio.

---

### **FASE 9 — La suite de tests que le faltaba al frontend**
**Objetivo**: dejar de comprobar a mano lo que falla en silencio.

> **Por qué existe esta fase.** La cerró la Fase 8 nombrándola: el frontend no tenía
> ninguna suite de tests, ni unitaria ni de navegador, frente a las cuarenta y pico del
> backend. Y no era una deuda abstracta. Las dos piezas más delicadas escritas hasta
> entonces —la política de contenido con nonce y el vaivén de borrado de cuenta— quedaron
> verificadas **a mano contra el build**, y las dos fallan sin hacer ruido: una CSP rota
> deja la aplicación en blanco solo en producción, y una relajada funciona exactamente
> igual que una que protege. Cualquier refactor futuro las rompería sin que nadie se
> enterara hasta tener usuarios delante.

**Tareas**:
1. Montar la suite: Vitest con dos entornos —Node para lo que corre en el servidor, jsdom
   para los componentes— y Playwright para lo que solo se ve en un navegador de verdad.
2. Cubrir lo que falla en silencio: la política de contenido, el proxy, la sesión en
   cookies, el cliente de la API, el acceso a datos y las acciones de identidad y perfil.
3. Automatizar en un navegador lo que la Fase 8 dejó verificado a mano: que la CSP deja
   ejecutar los scripts de Next y no lo inyectado, y los dos caminos del borrado de cuenta.
4. Enchufarlo a CI y al `Makefile`, para que deje de ser algo que hay que acordarse de
   correr.

**Entregable**: `npm test` y `npm run test:e2e` en verde, ejecutándose en cada PR, y la
comprobación manual del despliegue reducida a lo que de verdad depende del entorno.

**COMPLETADA (8 de septiembre de 2026).** 188 tests: 159 en Vitest y 29 en navegador. La
decisión, en [ADR-039](ARCHITECTURE.md#adr-039--la-suite-del-frontend-dos-entornos-en-vitest-y-un-navegador-de-verdad-para-lo-que-solo-se-ve-ahí):

1. **Dos entornos y no uno.** El proxy, el cliente de la API y la sesión corren en Node en
   producción; probarlos dentro de jsdom es probarlos contra otras implementaciones de las
   mismas interfaces, y lo que se afirma entonces es que el test pasa, no que el código
   funciona.
2. **Los tests de navegador corren contra el build de producción**, nunca contra `next
   dev`: en desarrollo la política lleva `unsafe-eval` y `strict-dynamic` no aprieta, así
   que una CSP rota pasaría el test sin enterarse.
3. **Un backend de mentira en un puerto**, no interceptación desde el navegador. Es
   consecuencia de guardar la sesión en cookies `httpOnly`: el frontend habla con la API
   desde el servidor, y lo que Playwright puede interceptar es solo lo que sale del
   navegador.
4. **Ese doble no imita las reglas de negocio.** Qué contraseña vale o cuánta vida se
   pierde son preguntas del backend y ya tienen sus suites allí. Duplicarlas sería
   mantener dos versiones de lo mismo, y la de mentira siempre acaba discrepando.
5. **No se prueba que un componente pinte el `div` que pinta.** Se prueba lo que no se ve
   en una captura y un refactor de estilos rompe sin ruido: que la etiqueta esté atada al
   campo, que un error se anuncie con `alert` y un aviso con `status`, que las barras del
   HUD digan su valor y no solo un ancho en porcentaje.

**Lo que esta fase encontró de paso**: nada roto. Los 188 tests pasaron sobre el código tal
y como estaba, lo que era el resultado más probable y no el único posible. Lo que sí
cambió es que ahora la CSP, el vaivén de borrado y la renovación de sesión están sujetos
por algo que no depende de que alguien se acuerde de mirar.

**La deuda que queda, y es menor que la anterior**: las pantallas de comunidad,
integraciones y premium no tienen tests propios. Se cubren cuando se toquen, no de golpe:
una suite escrita a posteriori sobre código que nadie va a tocar es trabajo que envejece
sin haberse usado nunca.

**El despliegue a producción ya no está pendiente.** Kaizu está en
[kaizuapp.vercel.app](https://kaizuapp.vercel.app) desde el 8 de septiembre de 2026: el
frontend en Vercel, la API en Render (plan gratuito, Frankfurt) y Postgres en Neon
(gratuito permanente, Frankfurt). Se puede crear una cuenta y entrar. Lo que **no** está
funcionando y hay que resolver antes de que lo use alguien de verdad está en
[DEPLOY.md §6 quinquies](DEPLOY.md): no hay worker, así que el cierre de día no corre y el
juego no avanza; no hay bucket, así que no se puede subir evidencia; y no hay correo, así
que no se puede recuperar una contraseña.

---

## 8. Métricas de éxito a trackear desde la Fase 2

- Retención D1 / D7 / D30.
- % de usuarios que completan al menos 3 de sus hábitos configurados por día.
- Racha media y distribución de rachas (para calibrar dificultad del HP).
- Tasa de creación de hábitos custom vs uso de biblioteca predefinida.
- (Fase 3+) Tasa de unión a clanes y su correlación con retención.
- (Fase 5+) Conversión free → premium. **Instrumentada** desde la Fase 5, en PostHog y en
  `/admin/conversion`; sin datos hasta que haya despliegue.

---

## 9. Riesgos y decisiones abiertas

- **Definir criterio de moderación de evidencia** antes de escalar (evitar que el sistema se llene de evidencia falsa desde el principio, aunque no haya dinero de por medio — la integridad del juego importa igual para la retención).
- **Elegir entre monorepo o repos separados** frontend/backend en Fase 0.
- **Decidir proveedor de autenticación** (propio vs Clerk/Auth0) según velocidad de desarrollo deseada.
- **Nombre y marca del proyecto**: **Kaizu** (evoca "Kaizen", mejora continua). No hay competencia directa en el nicho de apps de hábitos/productividad. A tener en cuenta antes de registrar marca/dominio: "Kaizu" es el nombre real de una ciudad japonesa (海津市, Gifu), existe una marca de moda masculina activa en kaizu.co, y una cadena de restaurantes japoneses con el mismo nombre — ninguna es competencia directa, pero pueden generar ruido en búsquedas y los handles @kaizu en redes sociales están ocupados por particulares (usar variantes tipo @kaizu.app o @getkaizu). Revisar disponibilidad real de dominio (.com/.app/.io) y viabilidad de registro de marca antes de Fase 1.
- **Política de privacidad de evidencia**: fotos/videos personales requieren tratamiento de datos cuidadoso (RGPD, al estar en España/UE) — revisar antes de Fase 2 en producción.

---

## 10. Notas para Claude Code

- Cada fase debe implementarse en ramas separadas y con PRs revisables, no todo de golpe.
- Priorizar que la Fase 2 quede desplegable y usable cuanto antes — es el MVP real, todo lo anterior es preparación.
- Mantener el código modular pensando en que Fase 3 (social) y Fase 4 (integraciones) se añadirán sin reescribir el núcleo.
- Documentar decisiones de arquitectura relevantes en un `ARCHITECTURE.md` separado a medida que se tomen.
- Preguntar antes de asumir decisiones de producto no cubiertas aquí (ej. valores exactos de XP/HP) — dejar constantes configurables en vez de hardcodear.
