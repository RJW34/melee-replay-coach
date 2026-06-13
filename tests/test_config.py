"""Tests for configuration loading."""

import tempfile
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from mra.config import AnalysisConfig, CalculatorConfig, Config, LoggingConfig, OutputConfig, load_config


class TestConfig:
    """Tests for Config model."""

    def test_default_config(self):
        """Test default configuration values."""
        config = Config()
        assert config.knowledge_dir == Path("knowledge")
        assert config.logging.level == "INFO"
        assert config.analysis.default_character == "fox"
        assert config.output.format == "json"
        assert config.calculator.backend == "browser"
        assert config.calculator.native_pal_version is False

    def test_custom_config(self):
        """Test custom configuration."""
        config = Config(
            knowledge_dir=Path("/custom/path"),
            analysis=AnalysisConfig(default_character="falco"),
            calculator=CalculatorConfig(backend="native", native_pal_version=True),
        )
        assert config.knowledge_dir == Path("/custom/path")
        assert config.analysis.default_character == "falco"
        assert config.calculator.backend == "native"
        assert config.calculator.native_pal_version is True

    def test_invalid_calculator_backend_rejected(self):
        """Test calculator backend config only accepts public backends."""
        with pytest.raises(ValidationError):
            CalculatorConfig(backend="local-ikneedata-copy")


class TestLoadConfig:
    """Tests for load_config function."""

    def test_load_missing_file(self):
        """Test loading non-existent config returns defaults."""
        config = load_config(Path("/nonexistent/config.yaml"))
        assert config.logging.level == "INFO"

    def test_load_none_returns_defaults(self):
        """Test loading None returns defaults."""
        config = load_config(None)
        assert isinstance(config, Config)

    def test_load_valid_yaml(self):
        """Test loading valid YAML config."""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            yaml.dump({
                "knowledge_dir": "/test/knowledge",
                "logging": {"level": "DEBUG"},
                "analysis": {"default_character": "marth"},
                "calculator": {"backend": "native", "native_pal_version": True},
            }, f)
            f.flush()

            config = load_config(Path(f.name))
            assert config.knowledge_dir == Path("/test/knowledge")
            assert config.logging.level == "DEBUG"
            assert config.analysis.default_character == "marth"
            assert config.calculator.backend == "native"
            assert config.calculator.native_pal_version is True

    def test_load_empty_yaml(self):
        """Test loading empty YAML returns defaults."""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            f.write("")
            f.flush()

            config = load_config(Path(f.name))
            assert config.logging.level == "INFO"
