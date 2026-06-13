"""Inference layer for AI model predictions.

This module provides:
- Abstract model interface for action predictions
- Mock implementation for testing
- SlippiAI model wrapper (when available)
"""

from mra.inference.types import (
    ActionPrediction,
    ButtonProbabilities,
    DivergenceEvent,
    PredictedAction,
)
from mra.inference.model import (
    BaseModel,
    MockModel,
    SlippiAIModel,
    load_model,
)

__all__ = [
    # Types
    "ActionPrediction",
    "ButtonProbabilities",
    "DivergenceEvent",
    "PredictedAction",
    # Models
    "BaseModel",
    "MockModel",
    "SlippiAIModel",
    "load_model",
]
