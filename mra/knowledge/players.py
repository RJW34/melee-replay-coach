"""Player profile loading and management."""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional
import yaml


@dataclass
class MatchupAdvice:
    """Matchup-specific advice for playing against this opponent."""
    general: list[str] = field(default_factory=list)
    neutral_tips: list[str] = field(default_factory=list)
    punish_tips: list[str] = field(default_factory=list)
    avoid: list[str] = field(default_factory=list)
    mental_notes: list[str] = field(default_factory=list)


@dataclass
class PlaystyleTendencies:
    """Opponent's tendencies in different game states."""
    neutral: list[str] = field(default_factory=list)
    punish: list[str] = field(default_factory=list)
    defense: list[str] = field(default_factory=list)
    recovery: list[str] = field(default_factory=list)


@dataclass
class PlayerProfile:
    """Profile of a known player with playstyle information."""
    tag: str
    main_character: str
    aliases: list[str] = field(default_factory=list)
    region: str = ""
    active_years: str = ""
    ranking_peak: str = ""

    # Playstyle info
    playstyle_description: str = ""
    strengths: list[str] = field(default_factory=list)
    tendencies: PlaystyleTendencies = field(default_factory=PlaystyleTendencies)

    # Matchup-specific advice keyed by character name (e.g., "FOX", "MARTH")
    matchup_advice: dict[str, MatchupAdvice] = field(default_factory=dict)

    # Connect codes for potential auto-detection
    connect_codes: list[str] = field(default_factory=list)

    @classmethod
    def from_yaml(cls, data: dict) -> "PlayerProfile":
        """Load a player profile from parsed YAML data."""
        player_data = data.get("player", {})
        playstyle_data = data.get("playstyle", {})
        tendencies_data = playstyle_data.get("tendencies", {})
        matchup_data = data.get("matchup_advice", {})

        # Parse tendencies
        tendencies = PlaystyleTendencies(
            neutral=tendencies_data.get("neutral", []),
            punish=tendencies_data.get("punish", []),
            defense=tendencies_data.get("defense", []),
            recovery=tendencies_data.get("recovery", []),
        )

        # Parse matchup advice
        matchup_advice = {}
        for char, advice_data in matchup_data.items():
            matchup_advice[char.upper()] = MatchupAdvice(
                general=advice_data.get("general", []),
                neutral_tips=advice_data.get("neutral_tips", []),
                punish_tips=advice_data.get("punish_tips", []),
                avoid=advice_data.get("avoid", []),
                mental_notes=advice_data.get("mental_notes", []),
            )

        return cls(
            tag=player_data.get("tag", "Unknown"),
            main_character=player_data.get("main_character", ""),
            aliases=player_data.get("aliases", []),
            region=player_data.get("region", ""),
            active_years=player_data.get("active_years", ""),
            ranking_peak=player_data.get("ranking_peak", ""),
            playstyle_description=playstyle_data.get("description", ""),
            strengths=playstyle_data.get("strengths", []),
            tendencies=tendencies,
            matchup_advice=matchup_advice,
            connect_codes=data.get("connect_codes", []),
        )


class PlayerProfileLoader:
    """Loads and manages player profiles from knowledge base."""

    def __init__(self, knowledge_dir: Optional[Path] = None):
        if knowledge_dir is None:
            # Handle frozen executable vs normal Python
            import sys
            if getattr(sys, 'frozen', False):
                # Running as compiled executable
                base_path = Path(sys._MEIPASS)
            else:
                # Running as script
                base_path = Path(__file__).parent.parent.parent
            knowledge_dir = base_path / "knowledge"
        self.knowledge_dir = knowledge_dir
        self.players_dir = self.knowledge_dir / "players"
        self._profiles: dict[str, PlayerProfile] = {}
        self._loaded = False

    def _load_all_profiles(self) -> None:
        """Load all player profiles from the players directory."""
        if self._loaded:
            return

        if not self.players_dir.exists():
            self._loaded = True
            return

        for yaml_file in self.players_dir.glob("*.yaml"):
            try:
                with open(yaml_file, "r", encoding="utf-8") as f:
                    data = yaml.safe_load(f)
                if data:
                    profile = PlayerProfile.from_yaml(data)
                    # Index by tag (lowercase for case-insensitive lookup)
                    self._profiles[profile.tag.lower()] = profile
                    # Also index by aliases
                    for alias in profile.aliases:
                        self._profiles[alias.lower()] = profile
            except Exception as e:
                print(f"Warning: Failed to load player profile {yaml_file}: {e}")

        self._loaded = True

    def get_profile(self, name_or_tag: str) -> Optional[PlayerProfile]:
        """Get a player profile by name, tag, or alias."""
        self._load_all_profiles()
        return self._profiles.get(name_or_tag.lower())

    def get_profile_by_connect_code(self, connect_code: str) -> Optional[PlayerProfile]:
        """Get a player profile by their connect code."""
        self._load_all_profiles()
        connect_code_upper = connect_code.upper()
        for profile in set(self._profiles.values()):
            if connect_code_upper in [c.upper() for c in profile.connect_codes]:
                return profile
        return None

    def list_available_profiles(self) -> list[str]:
        """List all available player profile tags."""
        self._load_all_profiles()
        # Return unique tags only
        return sorted(set(p.tag for p in self._profiles.values()))

    def get_matchup_advice(
        self,
        opponent_name: str,
        player_character: str
    ) -> Optional[MatchupAdvice]:
        """Get matchup-specific advice for playing a character against this opponent."""
        profile = self.get_profile(opponent_name)
        if profile is None:
            return None
        return profile.matchup_advice.get(player_character.upper())


def load_player_profile(name: str, knowledge_dir: Optional[Path] = None) -> Optional[PlayerProfile]:
    """Convenience function to load a single player profile."""
    loader = PlayerProfileLoader(knowledge_dir)
    return loader.get_profile(name)
