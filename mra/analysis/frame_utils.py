"""Frame analysis utilities for state transitions and event detection.

This module provides the core utilities needed by Phase 2 detectors:
- State transition detection
- Aerial tracking
- L-cancel detection helpers
- Combo/hitstun tracking
"""

from dataclasses import dataclass, field
from typing import Iterator, Optional

from mra.parsing.action_states import (
    AERIAL_ATTACK_STATES,
    HITSTUN_STATES,
    LANDING_LAG_STATES,
    LEDGE_STATES,
    MISSED_TECH_STATES,
    TUMBLE_STATES,
    get_aerial_name,
    is_actionable,
)
from mra.parsing.stages import STAGE_GEOMETRY, StageGeometry, calculate_distance
from mra.parsing.types import FrameData, ParsedGame, PlayerState


@dataclass
class StateTransition:
    """Represents a state transition between frames."""
    frame: int
    from_state: int
    to_state: int
    player: str  # "player" or "opponent"

    @property
    def is_landing(self) -> bool:
        """Check if this is a landing transition."""
        return self.to_state in LANDING_LAG_STATES

    @property
    def is_entering_hitstun(self) -> bool:
        """Check if this transition enters hitstun."""
        return self.to_state in HITSTUN_STATES and self.from_state not in HITSTUN_STATES

    @property
    def is_exiting_hitstun(self) -> bool:
        """Check if this transition exits hitstun."""
        return self.from_state in HITSTUN_STATES and self.to_state not in HITSTUN_STATES


@dataclass
class AerialEvent:
    """Tracks an aerial attack from start to landing."""
    aerial_state: int
    aerial_name: str
    start_frame: int
    end_frame: Optional[int] = None
    landing_frame: Optional[int] = None
    landing_lag_state: Optional[int] = None
    landing_lag_frames: int = 0
    was_lcanceled: bool = False
    autocancel: bool = False


@dataclass
class LCancelResult:
    """Result of L-cancel detection."""
    frame: int
    aerial_name: str
    was_successful: bool
    expected_lag: int  # Expected L-cancelled lag
    actual_lag: int  # Actual landing lag
    extra_lag: int  # Frames wasted (0 if successful)


@dataclass
class TechEvent:
    """Tracks a tech or missed tech situation."""
    frame: int
    was_successful: bool
    tech_type: Optional[str] = None  # "neutral", "forward", "backward", "missed"
    followup_damage: float = 0.0  # Damage taken after missed tech


@dataclass
class ComboHit:
    """A single hit within a combo sequence."""
    frame: int
    move_name: str
    damage: float
    knockback_angle: Optional[float] = None
    # DI the receiving player used (if tracking defense)
    di_x: Optional[float] = None
    di_y: Optional[float] = None
    di_quality: Optional[str] = None  # "optimal", "good", "weak", "none"
    # Was SDI used?
    sdi_inputs: int = 0


@dataclass
class ComboSequence:
    """Tracks a combo/punish sequence (conversion).

    Can represent either:
    - Offensive combo (player hitting opponent)
    - Defensive combo (player being hit) - useful for DI/escape analysis

    Follows slippi-js convention where combo data belongs to the player being hit.
    Uses 45-frame escape rule from slippi-js for combo ending detection.
    """
    start_frame: int
    end_frame: Optional[int] = None
    total_damage: float = 0.0
    hit_count: int = 0
    opener: Optional[str] = None
    killed: bool = False
    # Starting percent when combo began
    start_percent: float = 0.0
    # Ending percent when combo ended
    end_percent: float = 0.0
    # Whether this is tracking defensive (being hit) or offensive (hitting)
    is_defensive: bool = False

    # Rich move tracking
    hits: list[ComboHit] = field(default_factory=list)

    # Stage position context
    started_center_stage: bool = True
    ended_offstage: bool = False
    involved_edgeguard: bool = False

    # Escape analysis (for defensive combos)
    escape_frame: Optional[int] = None  # When combo state ended
    escape_method: Optional[str] = None  # "landed", "hitstun_ended", "grabbed_ledge", "died"

    # Quality metrics
    was_true_combo: bool = False  # No escapable gaps
    longest_gap: int = 0  # Longest gap between hits (frames)

    # Internal tracking for combo escape detection (45-frame rule)
    grace_frames: int = 0

    @property
    def duration_frames(self) -> int:
        """Get combo duration in frames."""
        if self.end_frame is None:
            return 0
        return self.end_frame - self.start_frame

    @property
    def damage_per_hit(self) -> float:
        """Get average damage per hit."""
        if self.hit_count == 0:
            return 0.0
        return self.total_damage / self.hit_count

    @property
    def move_sequence(self) -> list[str]:
        """Get the sequence of moves used in this combo."""
        return [hit.move_name for hit in self.hits]

    def to_notation(self) -> str:
        """Get combo notation string (e.g., 'grab -> uthrow -> uair -> uair')."""
        if not self.hits:
            return self.opener or "unknown"
        return " -> ".join(self.move_sequence)


@dataclass
class FrameContext:
    """Context for a single frame including previous frame data."""
    current: FrameData
    previous: Optional[FrameData]
    stage_geometry: StageGeometry

    # Tracked state
    player_aerial: Optional[AerialEvent] = None
    opponent_aerial: Optional[AerialEvent] = None
    player_combo: Optional[ComboSequence] = None
    opponent_combo: Optional[ComboSequence] = None

    @property
    def player(self) -> PlayerState:
        return self.current.player

    @property
    def opponent(self) -> PlayerState:
        return self.current.opponent

    @property
    def prev_player(self) -> Optional[PlayerState]:
        return self.previous.player if self.previous else None

    @property
    def prev_opponent(self) -> Optional[PlayerState]:
        return self.previous.opponent if self.previous else None

    @property
    def player_distance(self) -> float:
        """Distance between players."""
        return calculate_distance(
            self.player.position_x, self.player.position_y,
            self.opponent.position_x, self.opponent.position_y
        )

    @property
    def player_offstage(self) -> bool:
        """True if player is offstage."""
        return self.stage_geometry.is_offstage(
            self.player.position_x, self.player.position_y
        )

    @property
    def opponent_offstage(self) -> bool:
        """True if opponent is offstage."""
        return self.stage_geometry.is_offstage(
            self.opponent.position_x, self.opponent.position_y
        )

    @property
    def player_on_ledge(self) -> bool:
        """True if player is on ledge."""
        return self.player.action_state in LEDGE_STATES

    @property
    def opponent_on_ledge(self) -> bool:
        """True if opponent is on ledge."""
        return self.opponent.action_state in LEDGE_STATES

    def player_state_changed(self) -> bool:
        """Check if player action state changed from previous frame."""
        if not self.prev_player:
            return False
        return self.player.action_state != self.prev_player.action_state

    def opponent_state_changed(self) -> bool:
        """Check if opponent action state changed from previous frame."""
        if not self.prev_opponent:
            return False
        return self.opponent.action_state != self.prev_opponent.action_state


class FrameAnalyzer:
    """Analyzes a parsed game frame by frame.

    Tracks state transitions, aerials, combos, and provides utilities
    for detecting specific events.
    """

    def __init__(self, game: ParsedGame):
        self.game = game
        self.stage_geometry = STAGE_GEOMETRY.get(game.metadata.stage)

        # Tracking state
        self._player_aerial: Optional[AerialEvent] = None
        self._opponent_aerial: Optional[AerialEvent] = None
        self._player_combo: Optional[ComboSequence] = None  # Player hitting opponent
        self._opponent_combo: Optional[ComboSequence] = None  # Player being hit (defensive)

        # Collected events
        self.transitions: list[StateTransition] = []
        self.lcancel_results: list[LCancelResult] = []
        self.tech_events: list[TechEvent] = []
        self.combos: list[ComboSequence] = []  # Offensive combos (player hitting)
        self.combo_defense: list[ComboSequence] = []  # Combos received (player being hit)
        self.aerial_events: list[AerialEvent] = []

    def analyze(self) -> None:
        """Run full analysis on the game."""
        self._reset()

        for i, frame in enumerate(self.game.frames):
            prev_frame = self.game.frames[i - 1] if i > 0 else None
            context = FrameContext(
                current=frame,
                previous=prev_frame,
                stage_geometry=self.stage_geometry,
                player_aerial=self._player_aerial,
                opponent_aerial=self._opponent_aerial,
                player_combo=self._player_combo,
                opponent_combo=self._opponent_combo,
            )
            self._analyze_frame(context)

    def _reset(self) -> None:
        """Reset analysis state."""
        self._player_aerial = None
        self._opponent_aerial = None
        self._player_combo = None
        self._opponent_combo = None
        self.transitions = []
        self.lcancel_results = []
        self.tech_events = []
        self.combos = []
        self.combo_defense = []
        self.aerial_events = []

    def _analyze_frame(self, ctx: FrameContext) -> None:
        """Analyze a single frame."""
        self._track_state_transitions(ctx)
        self._track_aerials(ctx)
        self._track_techs(ctx)
        self._track_combos(ctx)

    def _track_state_transitions(self, ctx: FrameContext) -> None:
        """Track all state transitions."""
        if ctx.player_state_changed() and ctx.prev_player:
            self.transitions.append(StateTransition(
                frame=ctx.current.frame,
                from_state=ctx.prev_player.action_state,
                to_state=ctx.player.action_state,
                player="player",
            ))

        if ctx.opponent_state_changed() and ctx.prev_opponent:
            self.transitions.append(StateTransition(
                frame=ctx.current.frame,
                from_state=ctx.prev_opponent.action_state,
                to_state=ctx.opponent.action_state,
                player="opponent",
            ))

    def _track_aerials(self, ctx: FrameContext) -> None:
        """Track aerial attacks and their landings."""
        # Track player aerials
        self._track_player_aerial(ctx, "player", ctx.player, ctx.prev_player)
        self._track_player_aerial(ctx, "opponent", ctx.opponent, ctx.prev_opponent)

    def _track_player_aerial(
        self,
        ctx: FrameContext,
        who: str,
        current: PlayerState,
        previous: Optional[PlayerState],
    ) -> None:
        """Track aerial for one player."""
        aerial = self._player_aerial if who == "player" else self._opponent_aerial

        # Starting new aerial?
        if current.action_state in AERIAL_ATTACK_STATES:
            if not aerial or aerial.aerial_state != current.action_state:
                name = get_aerial_name(current.action_state) or "unknown"
                new_aerial = AerialEvent(
                    aerial_state=current.action_state,
                    aerial_name=name,
                    start_frame=ctx.current.frame,
                )
                if who == "player":
                    self._player_aerial = new_aerial
                else:
                    self._opponent_aerial = new_aerial

        # Landed with lag?
        elif current.action_state in LANDING_LAG_STATES:
            aerial = self._player_aerial if who == "player" else self._opponent_aerial
            if aerial and not aerial.landing_frame:
                aerial.landing_frame = ctx.current.frame
                aerial.landing_lag_state = current.action_state

        # Count landing lag frames
        elif previous and previous.action_state in LANDING_LAG_STATES:
            aerial = self._player_aerial if who == "player" else self._opponent_aerial
            if aerial and aerial.landing_frame:
                # Aerial ended, calculate lag
                aerial.end_frame = ctx.current.frame
                aerial.landing_lag_frames = ctx.current.frame - aerial.landing_frame

                # Detect L-cancel (rough heuristic: < 50% normal lag = L-cancelled)
                # This will be refined with character-specific data in Phase 2
                self.aerial_events.append(aerial)

                if who == "player":
                    self._player_aerial = None
                else:
                    self._opponent_aerial = None

    def _track_techs(self, ctx: FrameContext) -> None:
        """Track tech attempts and misses."""
        if not ctx.prev_player:
            return

        prev_state = ctx.prev_player.action_state
        curr_state = ctx.player.action_state

        # Check for missed tech (tumble -> bounce)
        if prev_state in TUMBLE_STATES and curr_state in MISSED_TECH_STATES:
            self.tech_events.append(TechEvent(
                frame=ctx.current.frame,
                was_successful=False,
                tech_type="missed",
            ))

    def _track_combos(self, ctx: FrameContext) -> None:
        """Track combo sequences (conversions).

        Follows slippi-js convention:
        - Opening: hit opponent putting them into hitstun
        - Escape: opponent lands, becomes actionable, avoids hits for 45 frames
        """
        # Slippi standard: 45 frames to escape a punish
        COMBO_ESCAPE_FRAMES = 45

        # Start combo when opponent enters hitstun
        if ctx.opponent_state_changed() and ctx.prev_opponent:
            if ctx.opponent.action_state in HITSTUN_STATES and \
               ctx.prev_opponent.action_state not in HITSTUN_STATES:
                if not self._player_combo:
                    self._player_combo = ComboSequence(
                        start_frame=ctx.current.frame,
                    )
                self._player_combo.hit_count += 1

        # Track damage during combo
        if self._player_combo and ctx.prev_opponent:
            damage_dealt = ctx.opponent.percent - ctx.prev_opponent.percent
            if damage_dealt > 0:
                self._player_combo.total_damage += damage_dealt

            # Check for stock loss (kill)
            if ctx.opponent.stock_count < ctx.prev_opponent.stock_count:
                self._player_combo.killed = True

        # End combo when opponent becomes actionable and grounded
        if self._player_combo and is_actionable(ctx.opponent.action_state):
            if ctx.opponent.action_state not in HITSTUN_STATES:
                # Must be grounded to start escape timer (per slippi definition)
                if ctx.opponent.is_grounded:
                    self._player_combo.grace_frames += 1

                    if self._player_combo.grace_frames >= COMBO_ESCAPE_FRAMES:
                        self._player_combo.end_frame = ctx.current.frame
                        self.combos.append(self._player_combo)
                        self._player_combo = None
        elif self._player_combo:
            # Reset grace frames if opponent is back in hitstun
            self._player_combo.grace_frames = 0

        # === DEFENSIVE COMBO TRACKING (player being hit) ===
        # Track when player is being comboed - useful for DI/escape analysis

        # Start defensive combo when player enters hitstun
        if ctx.player_state_changed() and ctx.prev_player:
            if ctx.player.action_state in HITSTUN_STATES and \
               ctx.prev_player.action_state not in HITSTUN_STATES:
                if not self._opponent_combo:
                    self._opponent_combo = ComboSequence(
                        start_frame=ctx.current.frame,
                        start_percent=ctx.player.percent,
                        is_defensive=True,
                    )
                self._opponent_combo.hit_count += 1

        # Track damage taken during defensive combo
        if self._opponent_combo and ctx.prev_player:
            damage_taken = ctx.player.percent - ctx.prev_player.percent
            if damage_taken > 0:
                self._opponent_combo.total_damage += damage_taken

            # Check if player died
            if ctx.player.stock_count < ctx.prev_player.stock_count:
                self._opponent_combo.killed = True

        # End defensive combo when player escapes
        if self._opponent_combo and is_actionable(ctx.player.action_state):
            if ctx.player.action_state not in HITSTUN_STATES:
                if ctx.player.is_grounded:
                    self._opponent_combo.grace_frames += 1

                    if self._opponent_combo.grace_frames >= COMBO_ESCAPE_FRAMES:
                        self._opponent_combo.end_frame = ctx.current.frame
                        self._opponent_combo.end_percent = ctx.player.percent
                        self.combo_defense.append(self._opponent_combo)
                        self._opponent_combo = None
        elif self._opponent_combo:
            self._opponent_combo.grace_frames = 0

    def get_transitions_between(
        self,
        from_states: set[int],
        to_states: set[int],
        player: str = "player",
    ) -> list[StateTransition]:
        """Get all transitions from one set of states to another."""
        return [
            t for t in self.transitions
            if t.player == player
            and t.from_state in from_states
            and t.to_state in to_states
        ]

    def get_state_at_frame(self, frame: int, player: str = "player") -> Optional[int]:
        """Get action state at a specific frame."""
        frame_data = self.game.get_frame(frame)
        if not frame_data:
            return None
        state = frame_data.player if player == "player" else frame_data.opponent
        return state.action_state

    def frames_in_state(
        self,
        state: int,
        player: str = "player",
        start_frame: Optional[int] = None,
        end_frame: Optional[int] = None,
    ) -> int:
        """Count frames spent in a particular state."""
        count = 0
        for frame in self.game.frames:
            if start_frame and frame.frame < start_frame:
                continue
            if end_frame and frame.frame > end_frame:
                break
            target = frame.player if player == "player" else frame.opponent
            if target.action_state == state:
                count += 1
        return count

    def iterate_frames(self) -> Iterator[FrameContext]:
        """Iterate through frames with context."""
        for i, frame in enumerate(self.game.frames):
            prev_frame = self.game.frames[i - 1] if i > 0 else None
            yield FrameContext(
                current=frame,
                previous=prev_frame,
                stage_geometry=self.stage_geometry,
            )


def detect_lcancels(
    game: ParsedGame,
    character_data: dict,
) -> list[LCancelResult]:
    """Detect L-cancel success/failure for all aerials in a game.

    Args:
        game: Parsed game data
        character_data: Character frame data with move landing lags

    Returns:
        List of L-cancel results for each aerial that landed
    """
    results = []
    analyzer = FrameAnalyzer(game)
    analyzer.analyze()

    for aerial in analyzer.aerial_events:
        if not aerial.landing_frame:
            continue

        # Get expected lags from character data
        move_data = character_data.get("moves", {}).get(aerial.aerial_name, {})
        normal_lag = move_data.get("landing_lag", 10)
        lcancel_lag = move_data.get("lcanceled_lag", normal_lag // 2)

        # Determine if L-cancelled based on actual lag
        # Successful L-cancel = lag <= lcanceled_lag + 1 (small tolerance)
        was_successful = aerial.landing_lag_frames <= lcancel_lag + 1

        results.append(LCancelResult(
            frame=aerial.landing_frame,
            aerial_name=aerial.aerial_name,
            was_successful=was_successful,
            expected_lag=lcancel_lag,
            actual_lag=aerial.landing_lag_frames,
            extra_lag=max(0, aerial.landing_lag_frames - lcancel_lag),
        ))

    return results


def detect_missed_techs(game: ParsedGame) -> list[TechEvent]:
    """Detect all missed techs in a game."""
    analyzer = FrameAnalyzer(game)
    analyzer.analyze()
    return [e for e in analyzer.tech_events if not e.was_successful]


def calculate_lcancel_rate(lcancel_results: list[LCancelResult]) -> float:
    """Calculate L-cancel success rate as a percentage."""
    if not lcancel_results:
        return 0.0
    successful = sum(1 for r in lcancel_results if r.was_successful)
    return (successful / len(lcancel_results)) * 100
