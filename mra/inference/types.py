"""Type definitions for AI inference layer."""

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class ButtonProbabilities:
    """Probability distribution over button presses."""

    A: float = 0.0
    B: float = 0.0
    X: float = 0.0
    Y: float = 0.0
    Z: float = 0.0
    L: float = 0.0
    R: float = 0.0
    START: float = 0.0

    def max_button(self) -> tuple[str, float]:
        """Return the button with highest probability."""
        buttons = {
            "A": self.A,
            "B": self.B,
            "X": self.X,
            "Y": self.Y,
            "Z": self.Z,
            "L": self.L,
            "R": self.R,
        }
        max_btn = max(buttons.items(), key=lambda x: x[1])
        return max_btn

    def entropy(self) -> float:
        """Calculate entropy of button distribution (lower = more confident)."""
        import math

        probs = [self.A, self.B, self.X, self.Y, self.Z, self.L, self.R]
        # Filter out zero probabilities to avoid log(0)
        probs = [p for p in probs if p > 0]
        if not probs:
            return 0.0
        return -sum(p * math.log2(p) for p in probs)


@dataclass
class PredictedAction:
    """Predicted controller action from AI model."""

    # Analog stick predictions (normalized -1 to 1)
    stick_x: float = 0.0
    stick_y: float = 0.0
    cstick_x: float = 0.0
    cstick_y: float = 0.0

    # Button probabilities
    buttons: ButtonProbabilities = field(default_factory=ButtonProbabilities)

    # Trigger values (0 to 1)
    trigger_l: float = 0.0
    trigger_r: float = 0.0

    def describe(self) -> str:
        """Generate human-readable description of the predicted action."""
        parts = []

        # Describe stick
        if abs(self.stick_x) > 0.3 or abs(self.stick_y) > 0.3:
            direction = _direction_name(self.stick_x, self.stick_y)
            parts.append(f"stick {direction}")

        # Describe c-stick
        if abs(self.cstick_x) > 0.3 or abs(self.cstick_y) > 0.3:
            direction = _direction_name(self.cstick_x, self.cstick_y)
            parts.append(f"c-stick {direction}")

        # Describe buttons
        max_btn, prob = self.buttons.max_button()
        if prob > 0.3:
            parts.append(f"{max_btn} ({prob:.0%})")

        # Describe triggers
        if self.trigger_l > 0.3:
            parts.append("L trigger")
        if self.trigger_r > 0.3:
            parts.append("R trigger")

        return ", ".join(parts) if parts else "neutral"


def _direction_name(x: float, y: float) -> str:
    """Convert stick coordinates to direction name."""
    threshold = 0.3

    if abs(x) < threshold and abs(y) < threshold:
        return "neutral"

    # Cardinal directions
    if abs(x) > abs(y):
        return "right" if x > 0 else "left"
    else:
        return "up" if y > 0 else "down"


@dataclass
class ActionPrediction:
    """Complete prediction for a single frame."""

    frame: int
    predicted_action: PredictedAction
    confidence: float  # 0.0 to 1.0, derived from entropy or top-k

    # Optional: alternative predictions
    alternatives: list[tuple[PredictedAction, float]] = field(default_factory=list)

    # Context about why this prediction was made
    situation_context: Optional[str] = None

    def is_high_confidence(self, threshold: float = 0.7) -> bool:
        """Check if prediction meets confidence threshold."""
        return self.confidence >= threshold


@dataclass
class DivergenceEvent:
    """A detected divergence between user action and AI prediction."""

    frame: int
    situation: str  # Game situation at this frame

    # What the user actually did
    user_action: str
    user_stick_x: float
    user_stick_y: float
    user_buttons: list[str]

    # What AI predicted
    ai_action: str
    ai_confidence: float
    ai_prediction: PredictedAction

    # Outcome analysis
    outcome: Optional[str] = None  # What happened after
    severity: float = 0.5  # How significant the divergence was (0-1)

    # Analysis notes
    analysis_note: Optional[str] = None

    def to_timestamp(self) -> str:
        """Convert frame to timestamp string."""
        if self.frame < 0:
            return "countdown"
        total_seconds = self.frame / 60.0
        minutes = int(total_seconds // 60)
        seconds = total_seconds % 60
        return f"{minutes}:{seconds:05.2f}"
