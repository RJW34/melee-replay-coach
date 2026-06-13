"""Tests for mistake detectors."""

import pytest

from mra.analysis.frame_utils import AerialEvent, ComboSequence, FrameAnalyzer, TechEvent
from mra.analysis.mistakes import (
    DetectorRegistry,
    DroppedComboDetector,
    DroppedEdgeguardDetector,
    DroppedPunishDetector,
    LCancelDetector,
    MissedTechDetector,
    MistakeEvent,
    MistakeSeverity,
    MistakeType,
    NoDIDetector,
    PanicOptionDetector,
    PredictableRecoveryDetector,
    create_default_registry,
)
from mra.analysis.situations import Situation, SituationFrame
from mra.parsing.action_states import ActionState
from mra.parsing.types import (
    Character,
    ControllerState,
    FrameData,
    GameMetadata,
    ParsedGame,
    PlayerState,
    Stage,
)


def make_player_state(
    x: float = 0.0,
    y: float = 0.0,
    action_state: int = ActionState.WAIT,
    stick_x: float = 0.0,
    stick_y: float = 0.0,
    **kwargs,
) -> PlayerState:
    """Helper to create PlayerState with defaults."""
    return PlayerState(
        position_x=x,
        position_y=y,
        percent=kwargs.get("percent", 0.0),
        stock_count=kwargs.get("stock_count", 4),
        action_state=action_state,
        action_frame=kwargs.get("action_frame", 0.0),
        facing_direction=kwargs.get("facing_direction", 1),
        is_grounded=kwargs.get("is_grounded", True),
        controller=ControllerState(stick_x=stick_x, stick_y=stick_y),
    )


def make_frame(
    frame: int,
    player_state: int = ActionState.WAIT,
    opponent_state: int = ActionState.WAIT,
    player_x: float = -20.0,
    opponent_x: float = 20.0,
    player_y: float = 0.0,
    opponent_y: float = 0.0,
    stick_x: float = 0.0,
    stick_y: float = 0.0,
    player_percent: float = 0.0,
    opponent_percent: float = 0.0,
    player_stocks: int = 4,
    opponent_stocks: int = 4,
    player_grounded: bool = True,
    opponent_grounded: bool = True,
) -> FrameData:
    """Helper to create FrameData."""
    return FrameData(
        frame=frame,
        player=make_player_state(
            x=player_x,
            y=player_y,
            action_state=player_state,
            stick_x=stick_x,
            stick_y=stick_y,
            percent=player_percent,
            stock_count=player_stocks,
            is_grounded=player_grounded,
        ),
        opponent=make_player_state(
            x=opponent_x,
            y=opponent_y,
            action_state=opponent_state,
            percent=opponent_percent,
            stock_count=opponent_stocks,
            is_grounded=opponent_grounded,
        ),
        stage=Stage.BATTLEFIELD,
    )


def make_game(frames: list[FrameData]) -> ParsedGame:
    """Helper to create ParsedGame."""
    return ParsedGame(
        metadata=GameMetadata(
            replay_path="test.slp",
            player_character=Character.FOX,
            opponent_character=Character.MARTH,
            stage=Stage.BATTLEFIELD,
            player_port=1,
            opponent_port=2,
            duration_frames=len(frames),
        ),
        frames=frames,
    )


class TestMistakeEvent:
    """Tests for MistakeEvent dataclass."""

    def test_create_mistake(self):
        """Test creating a mistake event."""
        mistake = MistakeEvent(
            type=MistakeType.MISSED_LCANCEL,
            frame=100,
            severity=0.3,
            description="Missed L-cancel on nair",
            aerial_name="nair",
            extra_lag=8,
        )
        assert mistake.type == MistakeType.MISSED_LCANCEL
        assert mistake.severity == 0.3

    def test_to_timestamp(self):
        """Test frame to timestamp conversion."""
        mistake = MistakeEvent(
            type=MistakeType.MISSED_LCANCEL,
            frame=3600,
            severity=0.3,
            description="Test",
        )
        assert mistake.to_timestamp() == "1:00.00"

    def test_to_timestamp_countdown(self):
        """Test countdown timestamp."""
        mistake = MistakeEvent(
            type=MistakeType.MISSED_LCANCEL,
            frame=-10,
            severity=0.3,
            description="Test",
        )
        assert mistake.to_timestamp() == "countdown"


class TestLCancelDetector:
    """Tests for LCancelDetector."""

    def test_detect_missed_lcancel(self):
        """Test detecting missed L-cancel."""
        detector = LCancelDetector()

        # Create a mock analyzer with aerial events
        frames = [make_frame(i) for i in range(100)]
        game = make_game(frames)
        analyzer = FrameAnalyzer(game)

        # Manually add an aerial event with landing lag > expected
        aerial = AerialEvent(
            aerial_state=ActionState.ATTACK_AIR_N,
            aerial_name="nair",
            start_frame=10,
            landing_frame=25,
            landing_lag_frames=15,  # Full lag, not L-cancelled
        )
        analyzer.aerial_events = [aerial]

        mistakes = detector.detect(game, analyzer)

        assert len(mistakes) == 1
        assert mistakes[0].type == MistakeType.MISSED_LCANCEL
        assert mistakes[0].aerial_name == "nair"
        assert mistakes[0].extra_lag == 8  # 15 - 7 (expected L-cancel lag)

    def test_no_mistake_when_lcancelled(self):
        """Test no mistake when properly L-cancelled."""
        detector = LCancelDetector()

        frames = [make_frame(i) for i in range(100)]
        game = make_game(frames)
        analyzer = FrameAnalyzer(game)

        # Aerial with proper L-cancel
        aerial = AerialEvent(
            aerial_state=ActionState.ATTACK_AIR_N,
            aerial_name="nair",
            start_frame=10,
            landing_frame=25,
            landing_lag_frames=7,  # L-cancelled lag
        )
        analyzer.aerial_events = [aerial]

        mistakes = detector.detect(game, analyzer)
        assert len(mistakes) == 0


class TestMissedTechDetector:
    """Tests for MissedTechDetector."""

    def test_detect_missed_tech(self):
        """Test detecting missed tech."""
        detector = MissedTechDetector()

        frames = [make_frame(i) for i in range(100)]
        game = make_game(frames)
        analyzer = FrameAnalyzer(game)

        # Add a missed tech event
        tech = TechEvent(
            frame=50,
            was_successful=False,
            tech_type="missed",
        )
        analyzer.tech_events = [tech]

        mistakes = detector.detect(game, analyzer)

        assert len(mistakes) == 1
        assert mistakes[0].type == MistakeType.MISSED_TECH
        assert mistakes[0].frame == 50

    def test_no_mistake_when_tech_successful(self):
        """Test no mistake when tech is successful."""
        detector = MissedTechDetector()

        frames = [make_frame(i) for i in range(100)]
        game = make_game(frames)
        analyzer = FrameAnalyzer(game)

        tech = TechEvent(
            frame=50,
            was_successful=True,
            tech_type="neutral",
        )
        analyzer.tech_events = [tech]

        mistakes = detector.detect(game, analyzer)
        assert len(mistakes) == 0


class TestNoDIDetector:
    """Tests for NoDIDetector."""

    def test_detect_no_di(self):
        """Test detecting no DI during hitstun."""
        detector = NoDIDetector()

        # Create frames with hitstun and no stick input
        frames = [
            make_frame(0),  # Normal
            make_frame(1, player_state=ActionState.DAMAGE_HI_1, stick_x=0.0, stick_y=0.0),
            make_frame(2, player_state=ActionState.DAMAGE_HI_2, stick_x=0.1, stick_y=0.0),
            make_frame(3),  # Exit hitstun
        ]
        game = make_game(frames)
        analyzer = FrameAnalyzer(game)
        analyzer.analyze()

        mistakes = detector.detect(game, analyzer)

        assert len(mistakes) == 1
        assert mistakes[0].type == MistakeType.NO_DI

    def test_no_mistake_when_di_present(self):
        """Test no mistake when DI is present."""
        detector = NoDIDetector()

        frames = [
            make_frame(0),
            make_frame(1, player_state=ActionState.DAMAGE_HI_1, stick_x=0.8, stick_y=0.5),
            make_frame(2, player_state=ActionState.DAMAGE_HI_2, stick_x=0.8, stick_y=0.5),
            make_frame(3),
        ]
        game = make_game(frames)
        analyzer = FrameAnalyzer(game)
        analyzer.analyze()

        mistakes = detector.detect(game, analyzer)
        assert len(mistakes) == 0


class TestDetectorRegistry:
    """Tests for DetectorRegistry."""

    def test_register_and_get(self):
        """Test registering and getting detectors."""
        registry = DetectorRegistry()
        detector = LCancelDetector()

        registry.register(detector)

        assert registry.get("missed_lcancel") is detector
        assert registry.get("nonexistent") is None

    def test_get_all(self):
        """Test getting all detectors."""
        registry = DetectorRegistry()
        registry.register(LCancelDetector())
        registry.register(MissedTechDetector())

        all_detectors = registry.get_all()
        assert len(all_detectors) == 2

    def test_create_default_registry(self):
        """Test creating default registry."""
        registry = create_default_registry()

        assert registry.get("missed_lcancel") is not None
        assert registry.get("missed_tech") is not None
        assert registry.get("no_di") is not None
        assert registry.get("panic_option") is not None


class TestMistakeSeverity:
    """Tests for MistakeSeverity enum."""

    def test_severity_values(self):
        """Test severity values are in expected range."""
        assert MistakeSeverity.MINOR == 0.2
        assert MistakeSeverity.MODERATE == 0.4
        assert MistakeSeverity.SIGNIFICANT == 0.6
        assert MistakeSeverity.MAJOR == 0.8
        assert MistakeSeverity.CRITICAL == 1.0

    def test_severity_ordering(self):
        """Test severities are properly ordered."""
        assert MistakeSeverity.MINOR < MistakeSeverity.MODERATE
        assert MistakeSeverity.MODERATE < MistakeSeverity.SIGNIFICANT
        assert MistakeSeverity.SIGNIFICANT < MistakeSeverity.MAJOR
        assert MistakeSeverity.MAJOR < MistakeSeverity.CRITICAL


class TestPanicOptionDetector:
    """Tests for PanicOptionDetector."""

    def test_detect_panic_roll(self):
        """Test detecting panic roll after hitstun when opponent is far."""
        detector = PanicOptionDetector()

        # Create sequence: hitstun -> exit hitstun -> roll (with opponent far away)
        # Use single hitstun frame to avoid duplicate detection
        frames = [
            make_frame(0),
            # Single hitstun frame
            make_frame(1, player_state=ActionState.DAMAGE_HI_1, player_x=0.0, opponent_x=50.0),
            # Exit hitstun
            make_frame(2, player_state=ActionState.WAIT, player_x=0.0, opponent_x=50.0),
            # Panic roll while opponent is far (>30 units)
            make_frame(3, player_state=ActionState.ESCAPE_F, player_x=0.0, opponent_x=50.0),
            make_frame(4, player_state=ActionState.ESCAPE_F, player_x=0.0, opponent_x=50.0),
            make_frame(5, player_state=ActionState.WAIT, player_x=0.0, opponent_x=50.0),
        ]
        game = make_game(frames)
        analyzer = FrameAnalyzer(game)
        analyzer.analyze()

        mistakes = detector.detect(game, analyzer)

        assert len(mistakes) >= 1
        panic_rolls = [m for m in mistakes if m.type == MistakeType.PANIC_OPTION and "roll" in m.description.lower()]
        assert len(panic_rolls) >= 1

    def test_detect_panic_spotdodge(self):
        """Test detecting panic spot dodge after hitstun."""
        detector = PanicOptionDetector()

        # Use single hitstun frame to avoid duplicate detection
        frames = [
            make_frame(0),
            make_frame(1, player_state=ActionState.DAMAGE_HI_1, player_x=0.0, opponent_x=50.0),
            make_frame(2, player_state=ActionState.WAIT, player_x=0.0, opponent_x=50.0),
            # Panic spot dodge
            make_frame(3, player_state=ActionState.ESCAPE, player_x=0.0, opponent_x=50.0),
            make_frame(4, player_state=ActionState.ESCAPE, player_x=0.0, opponent_x=50.0),
            make_frame(5, player_state=ActionState.WAIT, player_x=0.0, opponent_x=50.0),
        ]
        game = make_game(frames)
        analyzer = FrameAnalyzer(game)
        analyzer.analyze()

        mistakes = detector.detect(game, analyzer)

        assert len(mistakes) >= 1
        panic_spotdodges = [m for m in mistakes if m.type == MistakeType.PANIC_OPTION and "spot dodge" in m.description.lower()]
        assert len(panic_spotdodges) >= 1

    def test_no_panic_when_opponent_close(self):
        """Test no panic option detected when opponent is threatening (close)."""
        detector = PanicOptionDetector()

        frames = [
            make_frame(0),
            make_frame(1, player_state=ActionState.DAMAGE_HI_1, player_x=0.0, opponent_x=10.0),
            make_frame(2, player_state=ActionState.DAMAGE_HI_2, player_x=0.0, opponent_x=10.0),
            make_frame(3, player_state=ActionState.WAIT, player_x=0.0, opponent_x=10.0),
            # Roll when opponent is close - this is reasonable
            make_frame(4, player_state=ActionState.ESCAPE_F, player_x=0.0, opponent_x=10.0),
            make_frame(5, player_state=ActionState.WAIT, player_x=0.0, opponent_x=10.0),
        ]
        game = make_game(frames)
        analyzer = FrameAnalyzer(game)
        analyzer.analyze()

        mistakes = detector.detect(game, analyzer)
        assert len(mistakes) == 0


class TestDroppedPunishDetector:
    """Tests for DroppedPunishDetector."""

    def test_detect_dropped_punish(self):
        """Test detecting dropped punish with low damage ratio."""
        detector = DroppedPunishDetector()

        frames = [make_frame(i) for i in range(100)]
        game = make_game(frames)
        analyzer = FrameAnalyzer(game)

        # Create a combo with low damage compared to expected
        combo = ComboSequence(
            start_frame=10,
            end_frame=50,
            total_damage=8.0,  # Only 8% damage
            hit_count=2,
            opener="grab",  # Expected ~25% from grab
        )
        analyzer.combos = [combo]

        mistakes = detector.detect(game, analyzer)

        assert len(mistakes) == 1
        assert mistakes[0].type == MistakeType.DROPPED_PUNISH
        assert mistakes[0].frame == 10

    def test_no_mistake_when_good_damage(self):
        """Test no mistake when punish deals good damage."""
        detector = DroppedPunishDetector()

        frames = [make_frame(i) for i in range(100)]
        game = make_game(frames)
        analyzer = FrameAnalyzer(game)

        # Create a combo with good damage
        combo = ComboSequence(
            start_frame=10,
            end_frame=50,
            total_damage=22.0,  # Good damage from grab
            hit_count=3,
            opener="grab",  # Expected ~25%
        )
        analyzer.combos = [combo]

        mistakes = detector.detect(game, analyzer)
        assert len(mistakes) == 0

    def test_ignore_low_damage_interactions(self):
        """Test that very short interactions are ignored."""
        detector = DroppedPunishDetector()

        frames = [make_frame(i) for i in range(100)]
        game = make_game(frames)
        analyzer = FrameAnalyzer(game)

        # Create a very short interaction
        combo = ComboSequence(
            start_frame=10,
            end_frame=20,
            total_damage=3.0,  # Too little to be considered
            hit_count=1,
            opener="nair",
        )
        analyzer.combos = [combo]

        mistakes = detector.detect(game, analyzer)
        assert len(mistakes) == 0


class TestDroppedEdgeguardDetector:
    """Tests for DroppedEdgeguardDetector."""

    def test_detect_dropped_edgeguard(self):
        """Test detecting when opponent recovers for free at high percent."""
        detector = DroppedEdgeguardDetector()

        # Create frames: player onstage, opponent offstage then recovers
        frames = []
        # Frames 0-40: Opponent offstage (edgeguard situation)
        for i in range(41):
            frames.append(make_frame(
                i,
                player_x=0.0,
                opponent_x=-80.0,  # Offstage
                opponent_y=-20.0,
                opponent_percent=80.0,  # High percent
            ))
        # Frames 41+: Opponent back on stage
        for i in range(41, 60):
            frames.append(make_frame(
                i,
                player_x=0.0,
                opponent_x=-20.0,  # Back on stage
                opponent_percent=80.0,
            ))

        game = make_game(frames)
        analyzer = FrameAnalyzer(game)
        analyzer.analyze()

        # Create situation frames for edgeguard
        situations = []
        for i in range(41):
            situations.append(SituationFrame(
                frame=i,
                situation=Situation.ADVANTAGE_EDGEGUARD,
                player_percent=0.0,
                opponent_percent=80.0,
                player_stocks=4,
                opponent_stocks=4,
            ))
        for i in range(41, 60):
            situations.append(SituationFrame(
                frame=i,
                situation=Situation.NEUTRAL,
                player_percent=0.0,
                opponent_percent=80.0,
                player_stocks=4,
                opponent_stocks=4,
            ))

        mistakes = detector.detect(game, analyzer, situations)

        assert len(mistakes) == 1
        assert mistakes[0].type == MistakeType.DROPPED_EDGEGUARD
        assert mistakes[0].edgeguard_context is not None
        assert mistakes[0].edgeguard_context.opponent_percent == 80.0

    def test_no_mistake_at_low_percent(self):
        """Test no mistake when opponent is at low percent."""
        detector = DroppedEdgeguardDetector()

        frames = []
        for i in range(41):
            frames.append(make_frame(
                i,
                player_x=0.0,
                opponent_x=-80.0,
                opponent_y=-20.0,
                opponent_percent=20.0,  # Low percent - not expected to kill
            ))
        for i in range(41, 60):
            frames.append(make_frame(
                i,
                player_x=0.0,
                opponent_x=-20.0,
                opponent_percent=20.0,
            ))

        game = make_game(frames)
        analyzer = FrameAnalyzer(game)
        analyzer.analyze()

        situations = []
        for i in range(41):
            situations.append(SituationFrame(
                frame=i,
                situation=Situation.ADVANTAGE_EDGEGUARD,
                player_percent=0.0,
                opponent_percent=20.0,
                player_stocks=4,
                opponent_stocks=4,
            ))
        for i in range(41, 60):
            situations.append(SituationFrame(
                frame=i,
                situation=Situation.NEUTRAL,
                player_percent=0.0,
                opponent_percent=20.0,
                player_stocks=4,
                opponent_stocks=4,
            ))

        mistakes = detector.detect(game, analyzer, situations)
        assert len(mistakes) == 0


class TestDroppedComboDetector:
    """Tests for DroppedComboDetector."""

    def test_detect_dropped_combo(self):
        """Test detecting combo that ends at low percent."""
        detector = DroppedComboDetector()

        # Create frames where opponent ends at low percent
        frames = []
        for i in range(100):
            frames.append(make_frame(i, opponent_percent=40.0))

        game = make_game(frames)
        analyzer = FrameAnalyzer(game)

        # Create a combo that ends at low percent
        combo = ComboSequence(
            start_frame=10,
            end_frame=50,
            total_damage=15.0,
            hit_count=3,
            killed=False,
        )
        analyzer.combos = [combo]

        mistakes = detector.detect(game, analyzer)

        assert len(mistakes) == 1
        assert mistakes[0].type == MistakeType.DROPPED_COMBO
        assert mistakes[0].frame == 50

    def test_no_mistake_when_combo_kills(self):
        """Test no mistake when combo results in kill."""
        detector = DroppedComboDetector()

        frames = [make_frame(i, opponent_percent=120.0) for i in range(100)]
        game = make_game(frames)
        analyzer = FrameAnalyzer(game)

        combo = ComboSequence(
            start_frame=10,
            end_frame=50,
            total_damage=40.0,
            hit_count=5,
            killed=True,  # Combo killed
        )
        analyzer.combos = [combo]

        mistakes = detector.detect(game, analyzer)
        assert len(mistakes) == 0

    def test_no_mistake_at_high_percent(self):
        """Test no mistake when opponent is at high percent (not comboable)."""
        detector = DroppedComboDetector()

        frames = []
        for i in range(100):
            frames.append(make_frame(i, opponent_percent=100.0))

        game = make_game(frames)
        analyzer = FrameAnalyzer(game)

        combo = ComboSequence(
            start_frame=10,
            end_frame=50,
            total_damage=20.0,
            hit_count=3,
            killed=False,
        )
        analyzer.combos = [combo]

        mistakes = detector.detect(game, analyzer)
        # At 100%, opponent is past COMBO_PERCENT_THRESHOLD (80%)
        assert len(mistakes) == 0

    def test_ignore_single_hits(self):
        """Test that single hit interactions are not flagged."""
        detector = DroppedComboDetector()

        frames = [make_frame(i, opponent_percent=30.0) for i in range(100)]
        game = make_game(frames)
        analyzer = FrameAnalyzer(game)

        combo = ComboSequence(
            start_frame=10,
            end_frame=20,
            total_damage=12.0,
            hit_count=1,  # Single hit - not really a combo
            killed=False,
        )
        analyzer.combos = [combo]

        mistakes = detector.detect(game, analyzer)
        assert len(mistakes) == 0


class TestPredictableRecoveryDetector:
    """Tests for PredictableRecoveryDetector."""

    def test_detect_predictable_recovery(self):
        """Test detecting predictable recovery pattern."""
        detector = PredictableRecoveryDetector()

        # Create a game with multiple recovery situations
        frames = [make_frame(i) for i in range(200)]
        game = make_game(frames)
        analyzer = FrameAnalyzer(game)
        analyzer.analyze()

        # Create situation frames with multiple offstage -> onstage transitions
        situations = []

        # Recovery 1: frames 0-20 offstage, then onstage
        for i in range(21):
            situations.append(SituationFrame(
                frame=i,
                situation=Situation.DISADVANTAGE_OFFSTAGE,
                player_percent=50.0, opponent_percent=0.0,
                player_stocks=4, opponent_stocks=4,
            ))
        for i in range(21, 50):
            situations.append(SituationFrame(
                frame=i,
                situation=Situation.NEUTRAL,
                player_percent=50.0, opponent_percent=0.0,
                player_stocks=4, opponent_stocks=4,
            ))

        # Recovery 2: frames 50-70 offstage
        for i in range(50, 71):
            situations.append(SituationFrame(
                frame=i,
                situation=Situation.DISADVANTAGE_OFFSTAGE,
                player_percent=50.0, opponent_percent=0.0,
                player_stocks=4, opponent_stocks=4,
            ))
        for i in range(71, 100):
            situations.append(SituationFrame(
                frame=i,
                situation=Situation.NEUTRAL,
                player_percent=50.0, opponent_percent=0.0,
                player_stocks=4, opponent_stocks=4,
            ))

        # Recovery 3: frames 100-120 offstage
        for i in range(100, 121):
            situations.append(SituationFrame(
                frame=i,
                situation=Situation.DISADVANTAGE_OFFSTAGE,
                player_percent=50.0, opponent_percent=0.0,
                player_stocks=4, opponent_stocks=4,
            ))
        for i in range(121, 150):
            situations.append(SituationFrame(
                frame=i,
                situation=Situation.NEUTRAL,
                player_percent=50.0, opponent_percent=0.0,
                player_stocks=4, opponent_stocks=4,
            ))

        # Recovery 4: frames 150-170 offstage
        for i in range(150, 171):
            situations.append(SituationFrame(
                frame=i,
                situation=Situation.DISADVANTAGE_OFFSTAGE,
                player_percent=50.0, opponent_percent=0.0,
                player_stocks=4, opponent_stocks=4,
            ))
        for i in range(171, 200):
            situations.append(SituationFrame(
                frame=i,
                situation=Situation.NEUTRAL,
                player_percent=50.0, opponent_percent=0.0,
                player_stocks=4, opponent_stocks=4,
            ))

        # Add transitions that indicate same recovery option used
        # Simulate using up-b every time by adding FALL_SPECIAL transitions
        from mra.analysis.frame_utils import StateTransition
        analyzer.transitions = [
            # Recovery 1
            StateTransition(frame=15, from_state=ActionState.JUMP_F, to_state=ActionState.FALL_SPECIAL, player="player"),
            # Recovery 2
            StateTransition(frame=65, from_state=ActionState.JUMP_F, to_state=ActionState.FALL_SPECIAL, player="player"),
            # Recovery 3
            StateTransition(frame=115, from_state=ActionState.JUMP_F, to_state=ActionState.FALL_SPECIAL, player="player"),
            # Recovery 4
            StateTransition(frame=165, from_state=ActionState.JUMP_F, to_state=ActionState.FALL_SPECIAL, player="player"),
        ]

        mistakes = detector.detect(game, analyzer, situations)

        # Should detect predictable pattern (4 up-b recoveries = 100% same option)
        assert len(mistakes) == 1
        assert mistakes[0].type == MistakeType.PREDICTABLE_RECOVERY
        assert mistakes[0].recovery_context is not None
        assert "up-b" in mistakes[0].recovery_context.pattern_description

    def test_no_mistake_with_varied_recovery(self):
        """Test no mistake when recovery is varied."""
        detector = PredictableRecoveryDetector()

        frames = [make_frame(i) for i in range(200)]
        game = make_game(frames)
        analyzer = FrameAnalyzer(game)
        analyzer.analyze()

        # Create situation frames with offstage situations
        situations = []
        for i in range(21):
            situations.append(SituationFrame(
                frame=i, situation=Situation.DISADVANTAGE_OFFSTAGE,
                player_percent=50.0, opponent_percent=0.0,
                player_stocks=4, opponent_stocks=4,
            ))
        for i in range(21, 50):
            situations.append(SituationFrame(
                frame=i, situation=Situation.NEUTRAL,
                player_percent=50.0, opponent_percent=0.0,
                player_stocks=4, opponent_stocks=4,
            ))
        for i in range(50, 71):
            situations.append(SituationFrame(
                frame=i, situation=Situation.DISADVANTAGE_OFFSTAGE,
                player_percent=50.0, opponent_percent=0.0,
                player_stocks=4, opponent_stocks=4,
            ))
        for i in range(71, 100):
            situations.append(SituationFrame(
                frame=i, situation=Situation.NEUTRAL,
                player_percent=50.0, opponent_percent=0.0,
                player_stocks=4, opponent_stocks=4,
            ))
        for i in range(100, 121):
            situations.append(SituationFrame(
                frame=i, situation=Situation.DISADVANTAGE_OFFSTAGE,
                player_percent=50.0, opponent_percent=0.0,
                player_stocks=4, opponent_stocks=4,
            ))
        for i in range(121, 200):
            situations.append(SituationFrame(
                frame=i, situation=Situation.NEUTRAL,
                player_percent=50.0, opponent_percent=0.0,
                player_stocks=4, opponent_stocks=4,
            ))

        # Add varied recovery transitions
        from mra.analysis.frame_utils import StateTransition
        analyzer.transitions = [
            # Different recovery options each time
            StateTransition(frame=15, from_state=ActionState.JUMP_F, to_state=ActionState.FALL_SPECIAL, player="player"),  # up-b
            StateTransition(frame=65, from_state=ActionState.FALL, to_state=ActionState.CLIFF_CATCH, player="player"),  # ledge
            StateTransition(frame=115, from_state=ActionState.FALL, to_state=ActionState.JUMP_AERIAL_F, player="player"),  # double jump
        ]

        mistakes = detector.detect(game, analyzer, situations)

        # With varied recovery, should not trigger (no single option > 80%)
        assert len(mistakes) == 0

    def test_no_mistake_with_few_recoveries(self):
        """Test no mistake when there aren't enough recoveries to analyze."""
        detector = PredictableRecoveryDetector()

        frames = [make_frame(i) for i in range(100)]
        game = make_game(frames)
        analyzer = FrameAnalyzer(game)
        analyzer.analyze()

        # Only 2 recovery situations (below MIN_RECOVERY_COUNT of 3)
        situations = []
        for i in range(21):
            situations.append(SituationFrame(
                frame=i, situation=Situation.DISADVANTAGE_OFFSTAGE,
                player_percent=50.0, opponent_percent=0.0,
                player_stocks=4, opponent_stocks=4,
            ))
        for i in range(21, 50):
            situations.append(SituationFrame(
                frame=i, situation=Situation.NEUTRAL,
                player_percent=50.0, opponent_percent=0.0,
                player_stocks=4, opponent_stocks=4,
            ))
        for i in range(50, 71):
            situations.append(SituationFrame(
                frame=i, situation=Situation.DISADVANTAGE_OFFSTAGE,
                player_percent=50.0, opponent_percent=0.0,
                player_stocks=4, opponent_stocks=4,
            ))
        for i in range(71, 100):
            situations.append(SituationFrame(
                frame=i, situation=Situation.NEUTRAL,
                player_percent=50.0, opponent_percent=0.0,
                player_stocks=4, opponent_stocks=4,
            ))

        from mra.analysis.frame_utils import StateTransition
        analyzer.transitions = [
            StateTransition(frame=15, from_state=ActionState.JUMP_F, to_state=ActionState.FALL_SPECIAL, player="player"),
            StateTransition(frame=65, from_state=ActionState.JUMP_F, to_state=ActionState.FALL_SPECIAL, player="player"),
        ]

        mistakes = detector.detect(game, analyzer, situations)

        # Only 2 recoveries, need at least 3
        assert len(mistakes) == 0
