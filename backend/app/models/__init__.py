"""Modelos de datos.

Este paquete importa todos los modelos. Es deliberado: las relaciones de SQLAlchemy se
declaran por nombre (`Relationship(back_populates=...)` con `"User"` entre comillas) y
solo se resuelven cuando la clase referida ya está registrada. Sin esto, un script que
importe solo `app.models.habit` revienta al primer `select`, y el fallo aparece lejos de
su causa. Importando aquí, tocar cualquier modelo los registra todos.
"""

from app.models.achievement import UserAchievement
from app.models.billing_event import BillingEvent
from app.models.buddy import Buddy
from app.models.challenge import Challenge
from app.models.clan import Clan, ClanMember
from app.models.day_close import DayClose
from app.models.habit import Habit, HabitTemplate
from app.models.habit_log import HabitLog
from app.models.integration import ExternalActivity, IntegrationAccount
from app.models.message import ClanMessage
from app.models.notification import Notification
from app.models.peer_vote import PeerVote
from app.models.proposal import HabitProposal, ProposalVote
from app.models.push import PushSubscription
from app.models.reaction import Reaction
from app.models.report import EvidenceReport
from app.models.rest import RestPeriod
from app.models.scheduler_run import SchedulerRun
from app.models.season import Season, SeasonEntry
from app.models.shared_card import SharedCard
from app.models.subscription import Subscription
from app.models.suggestion import HabitSuggestion
from app.models.token import OneTimeToken, RefreshToken
from app.models.user import User

__all__ = [
    "BillingEvent",
    "Buddy",
    "UserAchievement",
    "Challenge",
    "Clan",
    "ClanMember",
    "ClanMessage",
    "DayClose",
    "EvidenceReport",
    "ExternalActivity",
    "Habit",
    "HabitLog",
    "HabitProposal",
    "HabitSuggestion",
    "HabitTemplate",
    "IntegrationAccount",
    "Notification",
    "PeerVote",
    "ProposalVote",
    "PushSubscription",
    "OneTimeToken",
    "Reaction",
    "RefreshToken",
    "RestPeriod",
    "Season",
    "SeasonEntry",
    "SharedCard",
    "Subscription",
    "SchedulerRun",
    "User",
]
