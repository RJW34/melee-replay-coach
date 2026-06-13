"""Configuration loading and management."""

import logging
from pathlib import Path
from typing import Literal, Optional

import yaml
from pydantic import BaseModel, Field


class LoggingConfig(BaseModel):
    """Logging configuration."""

    level: str = "INFO"
    format: str = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"


class AnalysisConfig(BaseModel):
    """Analysis-specific configuration."""

    default_character: str = "fox"
    key_moments_only: bool = True
    ai_confidence_threshold: float = 0.7
    divergence_threshold: float = 0.5


class OutputConfig(BaseModel):
    """Output configuration."""

    format: str = "json"
    include_timestamps: bool = True
    include_frame_numbers: bool = True


class CalculatorConfig(BaseModel):
    """Calculator backend configuration."""

    backend: Literal["browser", "native", "stub"] = "browser"
    native_pal_version: bool = False


class Config(BaseModel):
    """Main configuration model."""

    knowledge_dir: Path = Field(default=Path("knowledge"))
    logging: LoggingConfig = Field(default_factory=LoggingConfig)
    analysis: AnalysisConfig = Field(default_factory=AnalysisConfig)
    output: OutputConfig = Field(default_factory=OutputConfig)
    calculator: CalculatorConfig = Field(default_factory=CalculatorConfig)


def load_config(path: Optional[Path] = None) -> Config:
    """Load configuration from YAML file or return defaults."""
    if path is None:
        return Config()

    if not path.exists():
        logging.warning(f"Config file not found: {path}, using defaults")
        return Config()

    with open(path) as f:
        data = yaml.safe_load(f)

    return Config.model_validate(data or {})


def setup_logging(config: LoggingConfig) -> None:
    """Configure logging based on config."""
    logging.basicConfig(
        level=getattr(logging, config.level.upper()),
        format=config.format,
    )
