"""Frame data loading and management."""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, Any
import yaml


@dataclass
class MoveFrameData:
    """Frame data for a single move."""
    name: str
    startup: int
    active_frames: str = ""
    total_frames: int = 0
    landing_lag: int = 0
    l_cancel_lag: int = 0
    damage: Any = None  # Can be int, float, or dict with clean/late
    properties: list[str] = field(default_factory=list)
    applications: dict[str, str] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    frame_advantage: dict[str, Any] = field(default_factory=dict)


@dataclass
class CharacterFrameData:
    """Complete frame data for a character."""
    character: str
    weight: int = 0
    fall_speed: float = 0.0
    jumpsquat: int = 3

    # Move categories
    aerials: dict[str, MoveFrameData] = field(default_factory=dict)
    ground_attacks: dict[str, MoveFrameData] = field(default_factory=dict)
    smash_attacks: dict[str, MoveFrameData] = field(default_factory=dict)
    specials: dict[str, MoveFrameData] = field(default_factory=dict)
    grabs: dict[str, Any] = field(default_factory=dict)
    throws: dict[str, Any] = field(default_factory=dict)

    # Out of shield options
    oos_options: dict[str, Any] = field(default_factory=dict)

    # Defensive options
    defensive: dict[str, Any] = field(default_factory=dict)

    # Reaction time context
    reaction_context: dict[str, Any] = field(default_factory=dict)

    # Matchup-specific data
    matchup_data: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_yaml(cls, data: dict) -> "CharacterFrameData":
        """Load character frame data from parsed YAML data."""
        aerials = {}
        for move_id, move_data in data.get("aerials", {}).items():
            if isinstance(move_data, dict):
                aerials[move_id] = MoveFrameData(
                    name=move_data.get("name", move_id),
                    startup=move_data.get("startup", 0),
                    active_frames=str(move_data.get("active_frames", "")),
                    total_frames=move_data.get("total_frames", 0),
                    landing_lag=move_data.get("landing_lag", 0),
                    l_cancel_lag=move_data.get("l_cancel_lag", 0),
                    damage=move_data.get("damage"),
                    properties=move_data.get("properties", []),
                    applications=move_data.get("applications", {}),
                    warnings=move_data.get("warnings", []),
                    frame_advantage=move_data.get("frame_advantage", {}),
                )

        ground_attacks = {}
        for move_id, move_data in data.get("ground_attacks", {}).items():
            if isinstance(move_data, dict):
                ground_attacks[move_id] = MoveFrameData(
                    name=move_data.get("name", move_id),
                    startup=move_data.get("startup", 0),
                    active_frames=str(move_data.get("active_frames", "")),
                    total_frames=move_data.get("total_frames", 0),
                    damage=move_data.get("damage"),
                    properties=move_data.get("properties", []),
                    applications=move_data.get("applications", {}),
                    warnings=move_data.get("warnings", []),
                    frame_advantage=move_data.get("frame_advantage", {}),
                )

        smash_attacks = {}
        for move_id, move_data in data.get("smash_attacks", {}).items():
            if isinstance(move_data, dict):
                smash_attacks[move_id] = MoveFrameData(
                    name=move_data.get("name", move_id),
                    startup=move_data.get("startup", 0),
                    active_frames=str(move_data.get("active_frames", "")),
                    total_frames=move_data.get("total_frames", 0),
                    damage=move_data.get("damage"),
                    properties=move_data.get("properties", []),
                    applications=move_data.get("applications", {}),
                )

        specials = {}
        for move_id, move_data in data.get("specials", {}).items():
            if isinstance(move_data, dict):
                specials[move_id] = MoveFrameData(
                    name=move_data.get("name", move_id),
                    startup=move_data.get("startup", 0),
                    active_frames=str(move_data.get("active_frames", "")),
                    total_frames=move_data.get("total_frames", 0),
                    damage=move_data.get("damage"),
                    properties=move_data.get("properties", []),
                    applications=move_data.get("applications", {}),
                    warnings=move_data.get("warnings", []),
                    frame_advantage=move_data.get("frame_data", {}),
                )

        # Handle matchup-specific data (e.g., vs_jigglypuff)
        matchup_data = {}
        for key, value in data.items():
            if key.startswith("vs_"):
                matchup_data[key] = value

        return cls(
            character=data.get("character", "Unknown"),
            weight=data.get("weight", 0),
            fall_speed=data.get("fall_speed", 0.0),
            jumpsquat=data.get("jumpsquat", 3),
            aerials=aerials,
            ground_attacks=ground_attacks,
            smash_attacks=smash_attacks,
            specials=specials,
            grabs=data.get("grab", {}),
            throws=data.get("throws", {}),
            oos_options=data.get("oos_options", {}),
            defensive=data.get("defensive", {}),
            reaction_context=data.get("reaction_context", {}),
            matchup_data=matchup_data,
        )


@dataclass
class DecisionTree:
    """A decision tree for a specific game situation."""
    name: str
    category: str  # buffer, reactable, anticipate, commit
    description: str = ""
    options: dict[str, Any] = field(default_factory=dict)
    common_mistakes: dict[str, Any] = field(default_factory=dict)
    training_drills: dict[str, list[str]] = field(default_factory=dict)


class FrameDataLoader:
    """Loads and manages frame data from knowledge base."""

    def __init__(self, knowledge_dir: Optional[Path] = None):
        if knowledge_dir is None:
            import sys
            if getattr(sys, 'frozen', False):
                base_path = Path(sys._MEIPASS)
            else:
                base_path = Path(__file__).parent.parent.parent
            knowledge_dir = base_path / "knowledge"
        self.knowledge_dir = knowledge_dir
        self.frame_data_dir = self.knowledge_dir / "frame_data"
        self._character_data: dict[str, CharacterFrameData] = {}
        self._decision_trees: dict[str, Any] = {}
        self._loaded = False

    def _load_all(self) -> None:
        """Load all frame data files."""
        if self._loaded:
            return

        if not self.frame_data_dir.exists():
            self._loaded = True
            return

        # Load character frame data
        for yaml_file in self.frame_data_dir.glob("*.yaml"):
            if yaml_file.stem == "decision_trees":
                # Load decision trees separately
                try:
                    with open(yaml_file, "r", encoding="utf-8") as f:
                        self._decision_trees = yaml.safe_load(f) or {}
                except Exception as e:
                    print(f"Warning: Failed to load decision trees: {e}")
            else:
                try:
                    with open(yaml_file, "r", encoding="utf-8") as f:
                        data = yaml.safe_load(f)
                    if data and "character" in data:
                        char_data = CharacterFrameData.from_yaml(data)
                        self._character_data[char_data.character.lower()] = char_data
                except Exception as e:
                    print(f"Warning: Failed to load frame data {yaml_file}: {e}")

        self._loaded = True

    def get_character_data(self, character: str) -> Optional[CharacterFrameData]:
        """Get frame data for a character."""
        self._load_all()
        return self._character_data.get(character.lower())

    def get_decision_trees(self) -> dict[str, Any]:
        """Get all decision trees."""
        self._load_all()
        return self._decision_trees

    def get_move_data(self, character: str, move_name: str) -> Optional[MoveFrameData]:
        """Get frame data for a specific move."""
        char_data = self.get_character_data(character)
        if not char_data:
            return None

        # Search through all move categories
        for moves in [char_data.aerials, char_data.ground_attacks,
                      char_data.smash_attacks, char_data.specials]:
            if move_name.lower() in moves:
                return moves[move_name.lower()]
        return None

    def get_oos_options(self, character: str) -> dict[str, Any]:
        """Get out of shield options for a character."""
        char_data = self.get_character_data(character)
        if not char_data:
            return {}
        return char_data.oos_options

    def get_matchup_data(self, character: str, opponent: str) -> Optional[dict]:
        """Get matchup-specific data."""
        char_data = self.get_character_data(character)
        if not char_data:
            return None
        key = f"vs_{opponent.lower()}"
        return char_data.matchup_data.get(key)

    def list_available_characters(self) -> list[str]:
        """List all characters with frame data."""
        self._load_all()
        return sorted(self._character_data.keys())


def load_frame_data(character: str, knowledge_dir: Optional[Path] = None) -> Optional[CharacterFrameData]:
    """Convenience function to load frame data for a character."""
    loader = FrameDataLoader(knowledge_dir)
    return loader.get_character_data(character)
