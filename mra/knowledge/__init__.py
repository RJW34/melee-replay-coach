"""Knowledge base loading and validation."""

from mra.knowledge.loader import KnowledgeBase
from mra.knowledge.schemas import CharacterConfig, MistakeConfig, SituationConfig
from mra.knowledge.players import (
    MatchupAdvice,
    PlayerProfile,
    PlayerProfileLoader,
    PlaystyleTendencies,
    load_player_profile,
)

__all__ = [
    "KnowledgeBase",
    "CharacterConfig",
    "MistakeConfig",
    "SituationConfig",
    # Player profiles (optional enhancement)
    "MatchupAdvice",
    "PlayerProfile",
    "PlayerProfileLoader",
    "PlaystyleTendencies",
    "load_player_profile",
]
