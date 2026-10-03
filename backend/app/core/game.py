"""Constantes de las reglas que quedan (DECISIONS.md §2).

Se centralizan aquí, y no repartidas por los servicios, para poder recalibrarlas sin
tocar lógica. Ninguna de estas cifras debe aparecer literal en otro módulo.

El nombre es de cuando Kaizu era un juego. Las cifras del juego —vida, XP, niveles,
ligas, rachas, retos, dificultad— se retiraron en ADR-046; lo que queda son reglas de la
lista de hábitos, de los clanes y de la integridad de la evidencia.
"""

from typing import Final

# --- Hábitos activos (§2.4) ---
# Cuánto hay que esperar para volver a activar o desactivar un hábito. Nació para que no
# se cambiara el difícil por uno fácil a última hora; sin juego, lo que protege es que la
# lista del día no cambie mientras el día está en marcha (ADR-046).
HABIT_CHANGE_COOLDOWN_DAYS: Final[int] = 7

# --- Clanes (Fase 3, PROJECT.md §7) ---
# 3-6 personas. El mínimo no se impone al crear —un clan nace con una— sino que marca
# cuándo el grupo tiene masa crítica para que valga la pena: con dos miembros no hay
# grupo, hay una pareja, y para eso está el compañero.
CLAN_MIN_MIEMBROS: Final[int] = 3
CLAN_MAX_MIEMBROS: Final[int] = 6

# --- Tablón del clan (Fase 3, PROJECT.md §7 tarea 8) ---
# Un mensaje corto: es un tablón para avisar de algo, no una mensajería. El límite marca
# la diferencia mejor que cualquier explicación en la interfaz.
CLAN_MESSAGE_MAX_CHARS: Final[int] = 500
# Cuántos mensajes se pueden mandar por hora y persona. Freno anti-inundación: seis
# personas y ningún límite bastan para que el tablón deje de leerse.
CLAN_MESSAGES_PER_HOUR: Final[int] = 20

# --- Cierre de día (§2.3) ---
# Cuántos días de retraso recupera el worker como máximo en una sola pasada. El cierre
# solo anota cuántas tareas tocaban y cuántas se hicieron; más allá de un mes, recorrer
# cientos de días por persona para anotar ceros no le sirve a nadie.
MAX_DAY_CLOSE_BACKLOG_DAYS: Final[int] = 30

# --- Detección de evidencia reutilizada (DECISIONS.md §4.4) ---
# Distancia de Hamming máxima entre dos pHash para considerarlos la misma imagen. 64 bits
# de hash: 0 es idéntica, ≤10 tolera recortes y recompresiones sin marcar fotos distintas.
PHASH_DUPLICATE_DISTANCE: Final[int] = 10

# --- Modo sin evidencia (Fase 4, PROJECT.md §7 tarea 6) ---
# Cuántos hábitos activos pueden marcarse sin demostrar nada. Uno, se lleven los que se
# lleven: es la válvula para lo que no se puede fotografiar sin teatro, y dos ya convierten
# el producto en una lista de tareas (ADR-028).
MAX_ACTIVE_SIN_EVIDENCIA: Final[int] = 1
