"""Eventos de producto (DECISIONS.md §7).

Instrumentar es trivial ahora y doloroso después: el catálogo de eventos se fija en
Fase 0 aunque los emisores lleguen en fases posteriores. Los nombres son contrato —
cambiarlos rompe los embudos ya construidos en PostHog.
"""

from enum import StrEnum


class Event(StrEnum):
    SIGNUP = "signup"
    HABIT_CREATED = "habit_created"
    EVIDENCE_SUBMITTED = "evidence_submitted"
    DAY_CLOSED = "day_closed"
    HP_ZERO = "hp_zero"
    STREAK_BROKEN = "streak_broken"
    BUDDY_INVITED = "buddy_invited"
    BUDDY_ACCEPTED = "buddy_accepted"
    CLAN_CREATED = "clan_created"
    CLAN_JOINED = "clan_joined"
    CLAN_LEFT = "clan_left"
    JURY_VOTE = "jury_vote"
    JURY_RESOLVED = "jury_resolved"
    SEASON_CLOSED = "season_closed"
    CHALLENGE_CREATED = "challenge_created"
    CHALLENGE_ACCEPTED = "challenge_accepted"
    CHALLENGE_FINISHED = "challenge_finished"
    ACHIEVEMENT_UNLOCKED = "achievement_unlocked"
    CARD_SHARED = "card_shared"
    # --- Fase 5: el embudo de conversión (PROJECT.md §7 tarea 4) ---
    PREMIUM_VISTO = "premium_viewed"
    # Alguien ha pedido una ventana de analítica que no le corresponde. Es la señal de
    # demanda más honesta que hay: no "ha visto la oferta" sino "ha querido usarlo".
    PREMIUM_MURO = "premium_wall_hit"
    PREMIUM_CHECKOUT = "premium_checkout_started"
    PREMIUM_ALTA = "premium_started"
    PREMIUM_BAJA = "premium_ended"
    PREMIUM_PAGO_FALLIDO = "premium_payment_failed"
    # La baja pedida y la vuelta atrás son eventos distintos de la baja efectiva
    # (`premium_ended`): entre una y otra pasa un mes, y son la señal de que algo se ha
    # roto mientras todavía se puede arreglar.
    PREMIUM_BAJA_PROGRAMADA = "premium_cancel_scheduled"
    PREMIUM_REANUDADA = "premium_resumed"
