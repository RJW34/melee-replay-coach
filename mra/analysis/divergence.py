"""Divergence analyzer - compares user actions to AI predictions.

This module identifies frames where the player's actions significantly
diverged from what the AI model predicted, focusing on key moments
where these differences are most meaningful.
"""

import math
from dataclasses import dataclass
from typing import Optional

from mra.inference.types import ActionPrediction, DivergenceEvent, PredictedAction
from mra.inference.model import BaseModel
from mra.analysis.situations import SituationFrame
from mra.parsing.action_states import (
    LEDGE_STATES,
    is_actionable,
    is_in_hitstun,
)
from mra.parsing.types import ControllerState, FrameData, ParsedGame


@dataclass
class DivergenceConfig:
    """Configuration for divergence analysis."""

    # Minimum confidence threshold for AI predictions to consider
    min_confidence: float = 0.6

    # Threshold for stick divergence (Euclidean distance)
    stick_divergence_threshold: float = 0.5

    # Threshold for button probability difference
    button_divergence_threshold: float = 0.4

    # Only analyze key moments
    key_moments_only: bool = True

    # Frames to look ahead for outcome analysis
    outcome_lookahead: int = 60

    # Minimum severity to report
    min_severity: float = 0.3


@dataclass
class KeyMomentDetector:
    """Detects key decision points in a game."""

    # Frames after exiting hitstun to consider key
    post_hitstun_window: int = 10

    # Frames after situation transition to consider key
    post_transition_window: int = 5

    def is_key_moment(
        self,
        frame_idx: int,
        game: ParsedGame,
        situations: list[SituationFrame],
    ) -> tuple[bool, str]:
        """Check if a frame is a key decision point.

        Returns:
            Tuple of (is_key_moment, reason)
        """
        if frame_idx >= len(game.frames):
            return False, ""

        frame = game.frames[frame_idx]
        player = frame.player
        opponent = frame.opponent

        # 1. Just exited hitstun
        if frame_idx > 0:
            prev_player = game.frames[frame_idx - 1].player
            if (
                is_in_hitstun(prev_player.action_state)
                and not is_in_hitstun(player.action_state)
            ):
                return True, "exited_hitstun"

        # 2. Opponent is in hitstun (combo opportunity)
        if is_in_hitstun(opponent.action_state) and is_actionable(player.action_state):
            return True, "combo_opportunity"

        # 3. Opponent on ledge (ledgetrap opportunity)
        if opponent.action_state in LEDGE_STATES and is_actionable(player.action_state):
            return True, "ledgetrap_opportunity"

        # 4. Situation transition
        if frame_idx > 0 and frame_idx < len(situations):
            current_sit = situations[frame_idx].situation
            prev_sit = situations[frame_idx - 1].situation
            if current_sit != prev_sit:
                return True, f"transition_to_{current_sit.value}"

        # 5. Player on ledge (recovery decision)
        if player.action_state in LEDGE_STATES:
            return True, "ledge_decision"

        # 6. Player actionable after landing
        if frame_idx > 0:
            prev_player = game.frames[frame_idx - 1].player
            if not prev_player.is_grounded and player.is_grounded and is_actionable(player.action_state):
                return True, "post_landing"

        return False, ""


class DivergenceAnalyzer:
    """Compares user actions to AI predictions."""

    def __init__(
        self,
        model: BaseModel,
        config: Optional[DivergenceConfig] = None,
    ):
        """Initialize divergence analyzer.

        Args:
            model: AI model for predictions
            config: Configuration options
        """
        self.model = model
        self.config = config or DivergenceConfig()
        self.key_moment_detector = KeyMomentDetector()

    def analyze(
        self,
        game: ParsedGame,
        situations: list[SituationFrame],
        predictions: Optional[list[ActionPrediction]] = None,
    ) -> list[DivergenceEvent]:
        """Analyze divergence between user actions and AI predictions.

        Args:
            game: Parsed game data
            situations: Situation classification for each frame
            predictions: Pre-computed predictions (optional, will generate if not provided)

        Returns:
            List of significant divergence events
        """
        # Get predictions if not provided
        if predictions is None:
            if self.config.key_moments_only:
                # Only predict key moments
                key_indices = self._find_key_moment_indices(game, situations)
                predictions = self.model.predict_batch(game, key_indices)
            else:
                predictions = self.model.predict_batch(game)

        # Build frame -> prediction map
        prediction_map = {p.frame: p for p in predictions}

        divergences: list[DivergenceEvent] = []

        for frame_idx, frame in enumerate(game.frames):
            frame_num = frame.frame

            # Skip if no prediction for this frame
            if frame_num not in prediction_map:
                continue

            prediction = prediction_map[frame_num]

            # Skip low-confidence predictions
            if prediction.confidence < self.config.min_confidence:
                continue

            # Check for key moment
            is_key, reason = self.key_moment_detector.is_key_moment(
                frame_idx, game, situations
            )
            if self.config.key_moments_only and not is_key:
                continue

            # Calculate divergence
            divergence = self._calculate_divergence(
                frame.player.controller,
                prediction.predicted_action,
            )

            if divergence < self.config.min_severity:
                continue

            # Analyze outcome
            outcome = self._analyze_outcome(game, frame_idx)

            # Get situation
            situation = (
                situations[frame_idx].situation.value
                if frame_idx < len(situations)
                else "unknown"
            )

            # Create divergence event
            event = DivergenceEvent(
                frame=frame_num,
                situation=situation,
                user_action=self._describe_user_action(frame.player.controller),
                user_stick_x=frame.player.controller.stick_x,
                user_stick_y=frame.player.controller.stick_y,
                user_buttons=self._get_pressed_buttons(frame.player.controller),
                ai_action=prediction.predicted_action.describe(),
                ai_confidence=prediction.confidence,
                ai_prediction=prediction.predicted_action,
                outcome=outcome,
                severity=divergence,
                analysis_note=self._generate_analysis_note(
                    frame, prediction, divergence, reason
                ),
            )
            divergences.append(event)

        return divergences

    def _find_key_moment_indices(
        self,
        game: ParsedGame,
        situations: list[SituationFrame],
    ) -> list[int]:
        """Find indices of key decision moments."""
        indices = []
        for idx in range(len(game.frames)):
            is_key, _ = self.key_moment_detector.is_key_moment(idx, game, situations)
            if is_key:
                indices.append(idx)
        return indices

    def _calculate_divergence(
        self,
        user_action: ControllerState,
        ai_action: PredictedAction,
    ) -> float:
        """Calculate divergence score between user and AI actions.

        Returns:
            Score from 0.0 (identical) to 1.0 (completely different)
        """
        scores = []

        # Stick divergence (Euclidean distance, normalized to 0-1)
        stick_dist = math.sqrt(
            (user_action.stick_x - ai_action.stick_x) ** 2
            + (user_action.stick_y - ai_action.stick_y) ** 2
        )
        # Max possible distance is 2*sqrt(2) ≈ 2.83
        stick_score = min(1.0, stick_dist / 2.0)
        scores.append(stick_score)

        # Button divergence
        user_buttons = self._get_pressed_buttons(user_action)
        ai_buttons = ai_action.buttons

        # Check if user pressed a different button than AI predicted
        max_ai_button, max_ai_prob = ai_buttons.max_button()

        if max_ai_prob > 0.5:  # AI was confident about a button
            if max_ai_button not in user_buttons:
                # User didn't press the expected button
                scores.append(max_ai_prob)
            else:
                scores.append(0.0)

        # Check for unexpected button presses
        for btn in user_buttons:
            btn_prob = getattr(ai_buttons, btn, 0.0)
            if btn_prob < 0.2:  # Low probability for this button
                scores.append(0.5)

        # Average all divergence scores
        return sum(scores) / len(scores) if scores else 0.0

    def _describe_user_action(self, controller: ControllerState) -> str:
        """Generate human-readable description of user's action."""
        parts = []

        # Stick direction
        if abs(controller.stick_x) > 0.3 or abs(controller.stick_y) > 0.3:
            direction = self._direction_name(controller.stick_x, controller.stick_y)
            parts.append(f"stick {direction}")

        # Buttons
        buttons = self._get_pressed_buttons(controller)
        if buttons:
            parts.append("+".join(buttons))

        return ", ".join(parts) if parts else "neutral"

    def _direction_name(self, x: float, y: float) -> str:
        """Convert stick to direction name."""
        if abs(x) < 0.3 and abs(y) < 0.3:
            return "neutral"
        if abs(x) > abs(y):
            return "right" if x > 0 else "left"
        return "up" if y > 0 else "down"

    def _get_pressed_buttons(self, controller: ControllerState) -> list[str]:
        """Get list of pressed button names."""
        buttons = []
        if controller.button_a:
            buttons.append("A")
        if controller.button_b:
            buttons.append("B")
        if controller.button_x:
            buttons.append("X")
        if controller.button_y:
            buttons.append("Y")
        if controller.button_z:
            buttons.append("Z")
        if controller.button_l or controller.trigger_l > 0.5:
            buttons.append("L")
        if controller.button_r or controller.trigger_r > 0.5:
            buttons.append("R")
        return buttons

    def _analyze_outcome(self, game: ParsedGame, frame_idx: int) -> str:
        """Analyze what happened after this frame."""
        lookahead = self.config.outcome_lookahead
        end_idx = min(frame_idx + lookahead, len(game.frames) - 1)

        if end_idx <= frame_idx:
            return "game_ended"

        start_frame = game.frames[frame_idx]
        end_frame = game.frames[end_idx]

        # Check for stock changes
        player_stock_lost = (
            end_frame.player.stock_count < start_frame.player.stock_count
        )
        opponent_stock_lost = (
            end_frame.opponent.stock_count < start_frame.opponent.stock_count
        )

        if player_stock_lost:
            return "player_lost_stock"
        if opponent_stock_lost:
            return "opponent_lost_stock"

        # Check for significant damage
        player_damage = end_frame.player.percent - start_frame.player.percent
        opponent_damage = end_frame.opponent.percent - start_frame.opponent.percent

        if opponent_damage > 30:
            return f"dealt_{opponent_damage:.0f}%_damage"
        if player_damage > 30:
            return f"took_{player_damage:.0f}%_damage"

        # Check for position changes
        if is_in_hitstun(end_frame.opponent.action_state):
            return "opponent_in_hitstun"
        if is_in_hitstun(end_frame.player.action_state):
            return "player_in_hitstun"

        return "neutral_exchange"

    def _generate_analysis_note(
        self,
        frame: FrameData,
        prediction: ActionPrediction,
        divergence: float,
        reason: str,
    ) -> str:
        """Generate analysis note for the divergence."""
        notes = []

        if reason:
            notes.append(f"Key moment: {reason.replace('_', ' ')}")

        if divergence > 0.7:
            notes.append("Significant divergence from expected action")
        elif divergence > 0.5:
            notes.append("Moderate divergence from expected action")

        if prediction.confidence > 0.8:
            notes.append("AI was highly confident in its prediction")

        return "; ".join(notes) if notes else ""


def analyze_divergence(
    game: ParsedGame,
    situations: list[SituationFrame],
    model: Optional[BaseModel] = None,
    config: Optional[DivergenceConfig] = None,
) -> list[DivergenceEvent]:
    """Convenience function to analyze divergence.

    Args:
        game: Parsed game data
        situations: Situation classification for each frame
        model: AI model (uses MockModel if not provided)
        config: Analysis configuration

    Returns:
        List of divergence events
    """
    if model is None:
        from mra.inference.model import MockModel
        model = MockModel()

    analyzer = DivergenceAnalyzer(model, config)
    return analyzer.analyze(game, situations)
