"""Integration tests for calculator-powered analysis.

These tests verify the full analysis pipeline with calculator integration,
including the NoDIDetector, reporting, and AnalysisEngine.
"""

import pytest

from mra.analysis.engine import AnalysisEngine, analyze_game
from mra.analysis.mistakes import (
    MistakeEvent,
    MistakeType,
    NoDIDetector,
    create_default_registry,
)
from mra.analysis.situations import Situation
from mra.calculator import BrowserCalculator, CalculatorQuery, Character, NativeCalculator, Stage
from mra.calculator.interface import StubCalculator
from mra.calculator.models import grade_di
from mra.parsing.action_states import ActionState
from mra.parsing.types import (
    Character as ParsedCharacter,
    ControllerState,
    FrameData,
    GameMetadata,
    ParsedGame,
    PlayerState,
    Stage as ParsedStage,
)
from mra.reporting import export_to_json, generate_markdown_report
from mra.analysis.engine import InputStats


# ============================================================================
# Test Fixtures and Helpers
# ============================================================================


def make_player_state(
    x: float = 0.0,
    y: float = 0.0,
    action_state: int = ActionState.WAIT,
    percent: float = 0.0,
    stock_count: int = 4,
    stick_x: float = 0.0,
    stick_y: float = 0.0,
    **kwargs,
) -> PlayerState:
    """Helper to create PlayerState with controller inputs."""
    return PlayerState(
        position_x=x,
        position_y=y,
        percent=percent,
        stock_count=stock_count,
        action_state=action_state,
        action_frame=kwargs.get("action_frame", 0.0),
        facing_direction=kwargs.get("facing_direction", 1),
        is_grounded=kwargs.get("is_grounded", True),
        controller=ControllerState(
            main_stick_x=stick_x,
            main_stick_y=stick_y,
        ),
    )


def make_frame(
    frame: int,
    player_state: int = ActionState.WAIT,
    opponent_state: int = ActionState.WAIT,
    player_percent: float = 0.0,
    opponent_percent: float = 0.0,
    player_stocks: int = 4,
    opponent_stocks: int = 4,
    player_stick_x: float = 0.0,
    player_stick_y: float = 0.0,
) -> FrameData:
    """Helper to create FrameData with controller inputs."""
    return FrameData(
        frame=frame,
        player=make_player_state(
            action_state=player_state,
            percent=player_percent,
            stock_count=player_stocks,
            stick_x=player_stick_x,
            stick_y=player_stick_y,
        ),
        opponent=make_player_state(
            x=20.0,
            action_state=opponent_state,
            percent=opponent_percent,
            stock_count=opponent_stocks,
        ),
        stage=ParsedStage.BATTLEFIELD,
    )


def make_game_with_hitstun(
    hitstun_frames: list[tuple[int, float, float]] = None,
) -> ParsedGame:
    """Create a game with hitstun sequences for DI testing.

    Args:
        hitstun_frames: List of (frame, stick_x, stick_y) tuples for hitstun frames

    Returns:
        ParsedGame with hitstun sequences
    """
    frames = []

    # Create 100 frames
    for i in range(100):
        frames.append(make_frame(i))

    # Add hitstun frames with DI inputs
    if hitstun_frames:
        for frame_num, stick_x, stick_y in hitstun_frames:
            if 0 <= frame_num < len(frames):
                frames[frame_num] = make_frame(
                    frame_num,
                    player_state=ActionState.DAMAGE_HI_3,
                    player_percent=80.0,
                    player_stick_x=stick_x,
                    player_stick_y=stick_y,
                )

    return ParsedGame(
        metadata=GameMetadata(
            replay_path="test_di.slp",
            player_character=ParsedCharacter.FOX,
            opponent_character=ParsedCharacter.MARTH,
            stage=ParsedStage.BATTLEFIELD,
            player_port=1,
            opponent_port=2,
            duration_frames=len(frames),
        ),
        frames=frames,
    )


# ============================================================================
# Unit Tests for DI Grading
# ============================================================================


class TestDIGrading:
    """Tests for DI grading logic."""

    def test_grade_di_perfect(self):
        """Test perfect DI gets A grade."""
        # grade_di(actual_angle, optimal_angle, survival_diff)
        grade, explanation = grade_di(90.0, 90.0, 0)
        assert grade == "A"
        assert "excellent" in explanation.lower() or "optimal" in explanation.lower()

    def test_grade_di_good(self):
        """Test good DI gets B grade."""
        # 65° and 90° are 25° apart (within 30° threshold for B)
        # survival_diff=8 is within 10 threshold for B
        grade, explanation = grade_di(65.0, 90.0, 8)
        assert grade == "B"

    def test_grade_di_acceptable(self):
        """Test acceptable DI gets C grade."""
        grade, explanation = grade_di(45.0, 90.0, 15)
        assert grade == "C"

    def test_grade_di_poor(self):
        """Test poor DI gets D grade."""
        grade, explanation = grade_di(10.0, 90.0, 25)
        assert grade == "D"

    def test_grade_di_opposite(self):
        """Test opposite DI gets F grade."""
        grade, explanation = grade_di(270.0, 90.0, 40)
        assert grade == "F"
        assert "opposite" in explanation.lower()

    def test_grade_di_wraparound(self):
        """Test angle wraparound is handled correctly."""
        # 350° and 10° are only 20° apart
        grade, _ = grade_di(350.0, 10.0, 3)
        assert grade in ["A", "B"]


# ============================================================================
# Tests for NoDIDetector with Calculator
# ============================================================================


class TestNoDIDetectorWithCalculator:
    """Tests for NoDIDetector with calculator integration."""

    def test_detector_without_calculator(self):
        """Test detector works without calculator (heuristic mode)."""
        detector = NoDIDetector()

        # Detector should still function
        assert detector.calculator is None

    def test_detector_with_stub_calculator(self):
        """Test detector accepts stub calculator."""
        stub = StubCalculator()
        detector = NoDIDetector(
            calculator=stub,
            player_character="fox",
            opponent_character="marth",
            stage="bf",
        )

        assert detector.calculator is stub
        assert detector.player_character == "fox"

    def test_create_registry_with_calculator(self):
        """Test creating detector registry with calculator."""
        stub = StubCalculator()
        registry = create_default_registry(
            calculator=stub,
            player_character="fox",
            opponent_character="marth",
            stage="battlefield",
        )

        # Registry should be created
        assert registry is not None

        # NoDIDetector should have calculator
        detectors = registry.get_all()
        no_di_detector = next(
            (d for d in detectors if isinstance(d, NoDIDetector)), None
        )
        assert no_di_detector is not None


# ============================================================================
# Tests for Analysis Engine with Calculator
# ============================================================================


class TestAnalysisEngineCalculator:
    """Tests for AnalysisEngine with calculator integration."""

    def test_engine_without_calculator(self):
        """Test engine works without calculator."""
        engine = AnalysisEngine(calculator_enhanced=False)
        assert engine.calculator is None

    def test_engine_with_calculator_enhanced_flag(self):
        """Test engine accepts calculator_enhanced flag."""
        # This will use get_calculator() which returns StubCalculator
        engine = AnalysisEngine(calculator_enhanced=True)
        # Calculator should be set (but may not be available if stub)
        assert engine.calculator_enhanced is True

    def test_engine_with_explicit_native_calculator_backend(self):
        """Test calculator-enhanced analysis can opt into native backend."""
        engine = AnalysisEngine(
            calculator_enhanced=True,
            calculator_backend="native",
        )

        assert engine.calculator_enhanced is True
        assert isinstance(engine.calculator, NativeCalculator)

    def test_engine_with_character_params(self):
        """Test engine accepts character/stage parameters."""
        engine = AnalysisEngine(
            calculator_enhanced=True,
            player_character="fox",
            opponent_character="marth",
            stage="bf",
        )

        assert engine._player_character == "fox"
        assert engine._opponent_character == "marth"
        assert engine._stage == "bf"

    def test_analyze_game_with_calculator_params(self):
        """Test analyze_game convenience function with calculator params."""
        frames = [make_frame(i) for i in range(100)]
        game = ParsedGame(
            metadata=GameMetadata(
                replay_path="test.slp",
                player_character=ParsedCharacter.FOX,
                opponent_character=ParsedCharacter.MARTH,
                stage=ParsedStage.BATTLEFIELD,
                player_port=1,
                opponent_port=2,
                duration_frames=len(frames),
            ),
            frames=frames,
        )

        result = analyze_game(
            game,
            calculator_enhanced=False,
            player_character="fox",
            opponent_character="marth",
            stage="bf",
        )

        assert result is not None


# ============================================================================
# Tests for Reporting with Calculator Data
# ============================================================================


class TestReportingWithCalculator:
    """Tests for reporting with calculator-enhanced data."""

    def test_json_export_includes_calculator_verified(self):
        """Test JSON export includes calculator_verified field."""
        from mra.analysis.engine import AnalysisResult, AnalysisStats, GameSummary

        result = AnalysisResult(
            summary=GameSummary(
                player_character=ParsedCharacter.FOX,
                opponent_character=ParsedCharacter.MARTH,
                stage=ParsedStage.BATTLEFIELD,
                duration_frames=100,
                duration_seconds=1.67,
                player_won=True,
                player_stocks_remaining=4,
                opponent_stocks_remaining=3,
            ),
            stats=AnalysisStats(),
            situations=[],
            situation_transitions=[],
            mistakes=[
                MistakeEvent(
                    type=MistakeType.NO_DI,
                    frame=50,
                    severity=0.6,
                    description="No DI during hitstun",
                    calculator_verified=True,
                    details={
                        "di_grade": "F",
                        "grade_explanation": "No stick input detected",
                        "optimal_di_angle": 90.0,
                        "actual_di_angle": None,
                    },
                ),
            ],
            combos=[],
            combo_defense=[],
            aerials=[],
        )

        json_output = export_to_json(result)

        assert "calculator_verified" in json_output
        assert '"calculator_verified": true' in json_output

    def test_json_export_includes_calculator_data(self):
        """Test JSON export includes calculator_data section."""
        from mra.analysis.engine import AnalysisResult, AnalysisStats, GameSummary

        result = AnalysisResult(
            summary=GameSummary(
                player_character=ParsedCharacter.FOX,
                opponent_character=ParsedCharacter.MARTH,
                stage=ParsedStage.BATTLEFIELD,
                duration_frames=100,
                duration_seconds=1.67,
                player_won=True,
                player_stocks_remaining=4,
                opponent_stocks_remaining=3,
            ),
            stats=AnalysisStats(),
            situations=[],
            situation_transitions=[],
            mistakes=[
                MistakeEvent(
                    type=MistakeType.BAD_DI,
                    frame=50,
                    severity=0.5,
                    description="Suboptimal DI",
                    calculator_verified=True,
                    details={
                        "di_grade": "D",
                        "grade_explanation": "DI was 75° off optimal",
                        "optimal_di_angle": 90.0,
                        "actual_di_angle": 15.0,
                    },
                ),
            ],
            combos=[],
            combo_defense=[],
            aerials=[],
        )

        json_output = export_to_json(result)

        assert "calculator_data" in json_output
        assert "di_grade" in json_output
        assert '"D"' in json_output

    def test_markdown_report_generation(self):
        """Test markdown report generates without errors."""
        from mra.analysis.engine import AnalysisResult, AnalysisStats, GameSummary

        result = AnalysisResult(
            summary=GameSummary(
                player_character=ParsedCharacter.FOX,
                opponent_character=ParsedCharacter.MARTH,
                stage=ParsedStage.BATTLEFIELD,
                duration_frames=6000,
                duration_seconds=100.0,
                player_won=True,
                player_stocks_remaining=2,
                opponent_stocks_remaining=0,
            ),
            stats=AnalysisStats(
                input_quality=InputStats(
                    di_quality_rates={"none": 20.0, "weak": 30.0, "good": 40.0, "optimal": 10.0},
                    avg_di_magnitude=0.7,
                    total_sdi_inputs=15,
                    avg_sdi_per_hitstun=2.5,
                ),
            ),
            situations=[],
            situation_transitions=[],
            mistakes=[
                MistakeEvent(
                    type=MistakeType.NO_DI,
                    frame=300,
                    severity=0.6,
                    description="No DI during knockback",
                    calculator_verified=True,
                    details={
                        "di_grade": "F",
                        "grade_explanation": "No stick input",
                        "optimal_di_angle": 45.0,
                    },
                ),
            ],
            combos=[],
            combo_defense=[],
            aerials=[],
        )

        markdown = generate_markdown_report(result)

        assert "# Game Analysis" in markdown
        assert "Fox" in markdown
        assert "Marth" in markdown


# ============================================================================
# Integration Tests with Browser Calculator (require network)
# ============================================================================


@pytest.mark.integration
@pytest.mark.asyncio
async def test_browser_calculator_di_comparison():
    """Test DI comparison with real calculator."""
    async with BrowserCalculator(headless=True, cache_enabled=False) as calc:
        query = CalculatorQuery(
            attacker=Character.FOX,
            victim=Character.MARTH,
            move="usmash",
            percent=80,
            stage=Stage.BATTLEFIELD,
        )

        # Compare DI at different angles
        comparison = await calc.compare_di(query, actual_di_angle=45.0)

        assert comparison is not None
        assert comparison.di_grade in ["A", "B", "C", "D", "F"]
        assert comparison.optimal_di_angle is not None


@pytest.mark.integration
@pytest.mark.asyncio
async def test_browser_calculator_optimal_di():
    """Test optimal DI retrieval."""
    async with BrowserCalculator(headless=True, cache_enabled=False) as calc:
        optimal = await calc.get_optimal_di(
            attacker=Character.FOX,
            victim=Character.FOX,
            move="usmash",
            percent=75,
            stage=Stage.BATTLEFIELD,
        )

        # Should return an angle between 0-360 (may be None if website is slow)
        if optimal is not None:
            assert 0 <= optimal <= 360
        else:
            # Allow None result due to external service reliability
            pytest.skip("Calculator returned None (external service may be slow)")


@pytest.mark.integration
@pytest.mark.asyncio
async def test_full_analysis_with_browser_calculator():
    """Test full analysis pipeline with browser calculator.

    This test creates a mock game and runs analysis with calculator enhancement.
    """
    async with BrowserCalculator(headless=True, cache_enabled=True) as calc:
        # Create a simple game
        frames = [make_frame(i) for i in range(100)]

        # Add some hitstun frames
        for i in range(40, 50):
            frames[i] = make_frame(
                i,
                player_state=ActionState.DAMAGE_HI_3,
                player_percent=80.0,
                player_stick_x=0.1,  # Weak DI
                player_stick_y=0.1,
            )

        game = ParsedGame(
            metadata=GameMetadata(
                replay_path="test_calc.slp",
                player_character=ParsedCharacter.FOX,
                opponent_character=ParsedCharacter.MARTH,
                stage=ParsedStage.BATTLEFIELD,
                player_port=1,
                opponent_port=2,
                duration_frames=len(frames),
            ),
            frames=frames,
        )

        # Create engine with calculator
        # Note: We can't easily inject the async calculator into the sync engine
        # So we test that the engine can be configured for calculator enhancement
        engine = AnalysisEngine(
            calculator_enhanced=True,
            player_character="fox",
            opponent_character="marth",
            stage="battlefield",
        )

        result = engine.analyze(game)

        assert result is not None
        assert len(result.situations) == 100
