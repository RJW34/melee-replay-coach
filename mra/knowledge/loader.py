"""Knowledge base loading and management."""

import logging
from pathlib import Path
from typing import Optional

import yaml

from mra.knowledge.schemas import (
    CharacterConfig,
    FeedbackTemplates,
    MistakeDefinitions,
    PunishTrees,
    SituationTaxonomy,
)

logger = logging.getLogger(__name__)


class KnowledgeBase:
    """Loader and container for all knowledge base data."""

    def __init__(self, base_path: Path):
        """Initialize knowledge base from directory.

        Args:
            base_path: Path to knowledge/ directory
        """
        self.base_path = base_path
        self._characters: dict[str, CharacterConfig] = {}
        self._situations: Optional[SituationTaxonomy] = None
        self._mistakes: dict[str, MistakeDefinitions] = {}
        self._templates: Optional[FeedbackTemplates] = None
        self._punish_trees: dict[str, PunishTrees] = {}

    def load_all(self) -> None:
        """Load all knowledge base files."""
        self._load_situations()
        self._load_mistakes()
        self._load_templates()
        self._load_characters()

    def _load_yaml(self, path: Path) -> dict:
        """Load a YAML file safely."""
        if not path.exists():
            logger.warning(f"Knowledge file not found: {path}")
            return {}

        with open(path, encoding="utf-8") as f:
            data = yaml.safe_load(f)
            return data if data else {}

    def _load_situations(self) -> None:
        """Load situation taxonomy."""
        path = self.base_path / "situations" / "taxonomy.yaml"
        data = self._load_yaml(path)
        if data:
            self._situations = SituationTaxonomy.model_validate(data)

    def _load_mistakes(self) -> None:
        """Load mistake definitions."""
        mistakes_dir = self.base_path / "mistakes"
        if not mistakes_dir.exists():
            return

        for yaml_file in mistakes_dir.glob("*.yaml"):
            data = self._load_yaml(yaml_file)
            if data:
                name = yaml_file.stem
                self._mistakes[name] = MistakeDefinitions.model_validate(data)

    def _load_templates(self) -> None:
        """Load feedback templates."""
        path = self.base_path / "templates" / "feedback.yaml"
        data = self._load_yaml(path)
        if data:
            self._templates = FeedbackTemplates.model_validate(data)

    def _load_characters(self) -> None:
        """Load character configurations."""
        chars_dir = self.base_path / "characters"
        if not chars_dir.exists():
            return

        for char_dir in chars_dir.iterdir():
            if not char_dir.is_dir():
                continue

            char_name = char_dir.name

            # Load frame data
            frame_data_path = char_dir / "frame_data.yaml"
            frame_data = self._load_yaml(frame_data_path)

            if frame_data:
                self._characters[char_name] = CharacterConfig.model_validate(frame_data)

            # Load punish trees
            punish_path = char_dir / "punish_trees.yaml"
            punish_data = self._load_yaml(punish_path)

            if punish_data:
                self._punish_trees[char_name] = PunishTrees.model_validate(punish_data)

    def get_character(self, name: str) -> Optional[CharacterConfig]:
        """Get character configuration by name."""
        return self._characters.get(name.lower())

    def get_situations(self) -> Optional[SituationTaxonomy]:
        """Get situation taxonomy."""
        return self._situations

    def get_mistakes(self, category: str = "universal") -> Optional[MistakeDefinitions]:
        """Get mistake definitions by category."""
        return self._mistakes.get(category)

    def get_all_mistakes(self) -> dict[str, MistakeDefinitions]:
        """Get all mistake definitions."""
        return self._mistakes

    def get_templates(self) -> Optional[FeedbackTemplates]:
        """Get feedback templates."""
        return self._templates

    def get_punish_trees(self, character: str) -> Optional[PunishTrees]:
        """Get punish trees for a character."""
        return self._punish_trees.get(character.lower())

    def validate(self) -> list[str]:
        """Validate knowledge base and return list of errors."""
        errors: list[str] = []

        # Check required directories
        required_dirs = ["characters", "situations", "mistakes", "templates"]
        for dirname in required_dirs:
            dirpath = self.base_path / dirname
            if not dirpath.exists():
                errors.append(f"Missing directory: {dirname}/")

        # Check required files
        required_files = [
            "situations/taxonomy.yaml",
            "mistakes/universal.yaml",
            "templates/feedback.yaml",
        ]
        for filepath in required_files:
            if not (self.base_path / filepath).exists():
                errors.append(f"Missing file: {filepath}")

        return errors
