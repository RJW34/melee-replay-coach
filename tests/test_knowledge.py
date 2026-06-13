"""Tests for knowledge base loading."""

import tempfile
from pathlib import Path

import pytest
import yaml

from mra.knowledge.loader import KnowledgeBase
from mra.knowledge.schemas import (
    CharacterConfig,
    MistakeConfig,
    MistakeDefinitions,
    MistakeDetectionConfig,
    DetectionType,
    SituationConfig,
    SituationTaxonomy,
)


class TestSchemas:
    """Tests for knowledge base schemas."""

    def test_situation_config(self):
        """Test SituationConfig validation."""
        config = SituationConfig(
            description="Test situation",
            detection=[],
            priority=10,
        )
        assert config.description == "Test situation"
        assert config.priority == 10

    def test_mistake_config(self):
        """Test MistakeConfig validation."""
        config = MistakeConfig(
            description="Missed L-cancel",
            severity=0.3,
            detection=MistakeDetectionConfig(
                type=DetectionType.FRAME_COMPARISON,
                condition="test condition",
            ),
            feedback_template="missed_lcancel",
        )
        assert config.severity == 0.3
        assert config.detection.type == DetectionType.FRAME_COMPARISON

    def test_severity_bounds(self):
        """Test severity must be between 0 and 1."""
        with pytest.raises(ValueError):
            MistakeConfig(
                description="Test",
                severity=1.5,
                detection=MistakeDetectionConfig(type=DetectionType.FRAME_COMPARISON),
                feedback_template="test",
            )


class TestKnowledgeBase:
    """Tests for KnowledgeBase loader."""

    def test_validate_missing_dirs(self):
        """Test validation catches missing directories."""
        with tempfile.TemporaryDirectory() as tmpdir:
            kb = KnowledgeBase(Path(tmpdir))
            errors = kb.validate()

            assert "Missing directory: characters/" in errors
            assert "Missing directory: situations/" in errors
            assert "Missing directory: mistakes/" in errors
            assert "Missing directory: templates/" in errors

    def test_load_situations(self):
        """Test loading situation taxonomy."""
        with tempfile.TemporaryDirectory() as tmpdir:
            base = Path(tmpdir)
            (base / "situations").mkdir()

            taxonomy = {
                "situations": {
                    "neutral": {
                        "description": "Neither player has advantage",
                        "detection": [],
                        "priority": 0,
                    },
                    "advantage": {
                        "description": "Player has advantage",
                        "detection": [],
                        "priority": 10,
                    },
                }
            }

            with open(base / "situations" / "taxonomy.yaml", "w") as f:
                yaml.dump(taxonomy, f)

            kb = KnowledgeBase(base)
            kb._load_situations()

            situations = kb.get_situations()
            assert situations is not None
            assert "neutral" in situations.situations
            assert situations.situations["neutral"].priority == 0

    def test_load_mistakes(self):
        """Test loading mistake definitions."""
        with tempfile.TemporaryDirectory() as tmpdir:
            base = Path(tmpdir)
            (base / "mistakes").mkdir()

            mistakes = {
                "mistakes": {
                    "missed_lcancel": {
                        "description": "Missed L-cancel",
                        "severity": 0.2,
                        "detection": {
                            "type": "frame_comparison",
                        },
                        "feedback_template": "missed_lcancel",
                    }
                }
            }

            with open(base / "mistakes" / "universal.yaml", "w") as f:
                yaml.dump(mistakes, f)

            kb = KnowledgeBase(base)
            kb._load_mistakes()

            universal = kb.get_mistakes("universal")
            assert universal is not None
            assert "missed_lcancel" in universal.mistakes
