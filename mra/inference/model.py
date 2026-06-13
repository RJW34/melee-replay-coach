"""AI model interface and implementations.

This module provides:
- BaseModel: Abstract interface for action prediction models
- MockModel: Simple heuristic-based mock for testing
- SlippiAIModel: Wrapper for slippi-ai trained models (when available)
"""

import logging
import math
import random
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Optional

from mra.inference.types import (
    ActionPrediction,
    ButtonProbabilities,
    PredictedAction,
)
from mra.parsing.action_states import (
    AERIAL_ATTACK_STATES,
    LEDGE_STATES,
    TUMBLE_STATES,
    ActionState,
    is_actionable,
    is_in_hitstun,
)
from mra.parsing.types import FrameData, ParsedGame

logger = logging.getLogger(__name__)


class BaseModel(ABC):
    """Abstract base class for action prediction models."""

    @abstractmethod
    def predict(self, game: ParsedGame, frame_idx: int) -> ActionPrediction:
        """Generate action prediction for a single frame.

        Args:
            game: The parsed game data
            frame_idx: Index into game.frames

        Returns:
            ActionPrediction with predicted action and confidence
        """
        pass

    @abstractmethod
    def predict_batch(
        self,
        game: ParsedGame,
        frame_indices: Optional[list[int]] = None,
    ) -> list[ActionPrediction]:
        """Generate predictions for multiple frames.

        Args:
            game: The parsed game data
            frame_indices: Specific frame indices to predict.
                          If None, predicts all frames.

        Returns:
            List of ActionPredictions
        """
        pass

    @property
    @abstractmethod
    def name(self) -> str:
        """Model name/identifier."""
        pass

    @property
    @abstractmethod
    def supports_character(self) -> list[str]:
        """Characters this model supports."""
        pass


class MockModel(BaseModel):
    """Mock model using heuristics for testing.

    This model doesn't use ML - it uses simple game-state heuristics
    to generate plausible predictions. Useful for:
    - Testing the divergence analyzer
    - Development without GPU/model setup
    - Baseline comparisons
    """

    def __init__(self, randomness: float = 0.1):
        """Initialize mock model.

        Args:
            randomness: Amount of randomness in predictions (0-1)
        """
        self.randomness = randomness

    @property
    def name(self) -> str:
        return "mock-heuristic-v1"

    @property
    def supports_character(self) -> list[str]:
        return ["all"]

    def predict(self, game: ParsedGame, frame_idx: int) -> ActionPrediction:
        """Generate heuristic-based prediction."""
        if frame_idx < 0 or frame_idx >= len(game.frames):
            raise IndexError(f"Frame index {frame_idx} out of range")

        frame = game.frames[frame_idx]
        prev_frame = game.frames[frame_idx - 1] if frame_idx > 0 else None

        # Generate prediction based on game state
        action, confidence = self._heuristic_prediction(frame, prev_frame)

        return ActionPrediction(
            frame=frame.frame,
            predicted_action=action,
            confidence=confidence,
            situation_context=self._get_situation_context(frame),
        )

    def predict_batch(
        self,
        game: ParsedGame,
        frame_indices: Optional[list[int]] = None,
    ) -> list[ActionPrediction]:
        """Generate predictions for multiple frames."""
        if frame_indices is None:
            frame_indices = list(range(len(game.frames)))

        return [self.predict(game, idx) for idx in frame_indices]

    def _heuristic_prediction(
        self,
        frame: FrameData,
        prev_frame: Optional[FrameData],
    ) -> tuple[PredictedAction, float]:
        """Generate prediction using game-state heuristics."""
        player = frame.player
        opponent = frame.opponent

        # Start with neutral prediction
        stick_x, stick_y = 0.0, 0.0
        cstick_x, cstick_y = 0.0, 0.0
        buttons = ButtonProbabilities()
        confidence = 0.5

        # Calculate distance to opponent
        dx = opponent.position_x - player.position_x
        dy = opponent.position_y - player.position_y
        distance = math.sqrt(dx * dx + dy * dy)

        # Situation-based predictions
        if is_in_hitstun(player.action_state):
            # In hitstun: predict DI
            # Survival DI: away from opponent horizontally, up if launched
            if dy > 10:  # Launched upward
                stick_x = -0.8 if dx > 0 else 0.8  # DI away
                stick_y = 0.0  # Horizontal DI
            else:
                stick_x = -0.8 if dx > 0 else 0.8  # DI away
                stick_y = 0.5  # Slight upward
            confidence = 0.8  # DI is important
            buttons.L = 0.3  # Might want to tech

        elif player.action_state in TUMBLE_STATES:
            # In tumble: predict tech or DI
            if not player.is_grounded and player.position_y < 10:
                # About to land - should tech
                buttons.L = 0.9
                buttons.R = 0.1
                confidence = 0.85

        elif player.action_state in LEDGE_STATES:
            # On ledge: predict ledge option
            if player.action_state == ActionState.CLIFF_WAIT:
                # Waiting on ledge - predict action
                buttons.A = 0.2  # Ledge attack
                buttons.Y = 0.3  # Ledge jump
                buttons.R = 0.2  # Ledge roll
                stick_y = 0.4  # Neutral getup tendency
                confidence = 0.6

        elif is_actionable(player.action_state):
            # Actionable: predict based on opponent state and distance

            if is_in_hitstun(opponent.action_state):
                # Advantage: predict followup
                if distance < 30:
                    # Close - attack
                    buttons.A = 0.6
                    buttons.B = 0.2
                    stick_x = 0.5 if dx > 0 else -0.5  # Toward opponent
                    confidence = 0.75
                else:
                    # Far - approach
                    stick_x = 0.8 if dx > 0 else -0.8
                    buttons.Y = 0.3  # Might jump
                    confidence = 0.65

            elif opponent.action_state in LEDGE_STATES:
                # Opponent on ledge - predict edgeguard/trap
                stick_x = 0.3 if dx > 0 else -0.3  # Position near ledge
                buttons.A = 0.4
                confidence = 0.6

            elif distance < 20:
                # Neutral close range
                buttons.A = 0.3  # Attack
                buttons.B = 0.2  # Special
                buttons.L = 0.2  # Shield
                confidence = 0.55

            elif distance < 50:
                # Neutral mid range - approach or poke
                stick_x = 0.6 if dx > 0 else -0.6
                buttons.A = 0.2
                buttons.Y = 0.2  # Might jump approach
                confidence = 0.5

            else:
                # Far - approach
                stick_x = 0.7 if dx > 0 else -0.7
                buttons.Y = 0.2
                confidence = 0.45

        elif player.action_state in AERIAL_ATTACK_STATES:
            # In aerial attack - predict L-cancel
            if player.position_y < 20 and not player.is_grounded:
                buttons.L = 0.9  # Should L-cancel
                confidence = 0.9

        # Add randomness
        if self.randomness > 0:
            stick_x += random.uniform(-self.randomness, self.randomness)
            stick_y += random.uniform(-self.randomness, self.randomness)
            stick_x = max(-1, min(1, stick_x))
            stick_y = max(-1, min(1, stick_y))

        action = PredictedAction(
            stick_x=stick_x,
            stick_y=stick_y,
            cstick_x=cstick_x,
            cstick_y=cstick_y,
            buttons=buttons,
        )

        return action, confidence

    def _get_situation_context(self, frame: FrameData) -> str:
        """Get a description of the current situation."""
        player = frame.player
        opponent = frame.opponent

        if is_in_hitstun(player.action_state):
            return "disadvantage:hitstun"
        elif player.action_state in TUMBLE_STATES:
            return "disadvantage:tumble"
        elif player.action_state in LEDGE_STATES:
            return "disadvantage:ledge"
        elif is_in_hitstun(opponent.action_state):
            return "advantage:combo"
        elif opponent.action_state in LEDGE_STATES:
            return "advantage:ledgetrap"
        else:
            return "neutral"


class SlippiAIModel(BaseModel):
    """Wrapper for slippi-ai trained models.

    This requires slippi-ai to be installed with a trained model.
    Falls back to MockModel if not available.
    """

    def __init__(
        self,
        model_path: Optional[Path] = None,
        device: str = "cuda",
    ):
        """Initialize slippi-ai model.

        Args:
            model_path: Path to trained model checkpoint
            device: Device to run on ("cuda" or "cpu")
        """
        self.model_path = model_path
        self.device = device
        self._model = None
        self._loaded = False
        self._fallback = MockModel()

        if model_path:
            self._try_load_model()

    def _try_load_model(self) -> bool:
        """Attempt to load the slippi-ai model."""
        try:
            # Try to import slippi-ai
            # Note: This is placeholder - actual import depends on slippi-ai structure
            # import slippi_ai
            # self._model = slippi_ai.load_model(self.model_path, device=self.device)
            # self._loaded = True
            logger.warning(
                "slippi-ai model loading not yet implemented. "
                "Using mock model as fallback."
            )
            return False
        except ImportError:
            logger.warning(
                "slippi-ai not installed. Using mock model as fallback. "
                "Install from: https://github.com/vladfi1/slippi-ai"
            )
            return False
        except Exception as e:
            logger.error(f"Failed to load slippi-ai model: {e}")
            return False

    @property
    def name(self) -> str:
        if self._loaded:
            return f"slippi-ai-{self.model_path.stem if self.model_path else 'default'}"
        return self._fallback.name

    @property
    def supports_character(self) -> list[str]:
        # Slippi-AI is typically trained on specific characters
        # This would be loaded from model metadata
        return ["fox"]  # Default assumption

    def predict(self, game: ParsedGame, frame_idx: int) -> ActionPrediction:
        """Generate prediction using slippi-ai or fallback."""
        if not self._loaded:
            return self._fallback.predict(game, frame_idx)

        # Actual slippi-ai inference would go here
        # This is placeholder for when the model is available
        raise NotImplementedError("slippi-ai inference not yet implemented")

    def predict_batch(
        self,
        game: ParsedGame,
        frame_indices: Optional[list[int]] = None,
    ) -> list[ActionPrediction]:
        """Generate batch predictions."""
        if not self._loaded:
            return self._fallback.predict_batch(game, frame_indices)

        # Batch inference would be more efficient with actual model
        raise NotImplementedError("slippi-ai inference not yet implemented")


def load_model(
    model_type: str = "mock",
    model_path: Optional[Path] = None,
    **kwargs,
) -> BaseModel:
    """Factory function to load appropriate model.

    Args:
        model_type: Type of model ("mock", "slippi-ai")
        model_path: Path to model checkpoint (for slippi-ai)
        **kwargs: Additional arguments passed to model constructor

    Returns:
        Loaded model instance
    """
    if model_type == "mock":
        return MockModel(**kwargs)
    elif model_type == "slippi-ai":
        return SlippiAIModel(model_path=model_path, **kwargs)
    else:
        raise ValueError(f"Unknown model type: {model_type}")
