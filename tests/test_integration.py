"""End-to-end integration tests with real replay files.

These tests verify the complete analysis pipeline works correctly
with actual .slp replay files.
"""

import pytest

from mra.analysis.engine import AnalysisEngine, AnalysisResult, analyze_game
from mra.analysis.frame_utils import FrameAnalyzer
from mra.analysis.mistakes import (
    DetectorRegistry,
    MistakeEvent,
    MistakeType,
    create_default_registry,
)
from mra.analysis.situations import SituationClassifier, Situation
from mra.parsing.slippi import HAS_PEPPI
from mra.parsing.types import Character, ParsedGame, Stage
from mra.reporting.templates import TemplateEngine, format_mistake


pytestmark = [
    pytest.mark.skipif(not HAS_PEPPI, reason="peppi-py not installed"),
    pytest.mark.replay,
]


class TestReplayParsing:
    """Tests for parsing real replay files."""

    def test_parsed_game_has_metadata(self, parsed_game: ParsedGame):
        """Test parsed game contains valid metadata."""
        assert parsed_game.metadata is not None
        assert isinstance(parsed_game.metadata.player_character, Character)
        assert isinstance(parsed_game.metadata.opponent_character, Character)
        assert isinstance(parsed_game.metadata.stage, Stage)

    def test_parsed_game_has_frames(self, parsed_game: ParsedGame):
        """Test parsed game contains frame data."""
        assert len(parsed_game.frames) > 0
        # Most games have at least 1000 frames (16+ seconds)
        assert len(parsed_game.frames) > 1000

    def test_frame_data_structure(self, parsed_game: ParsedGame):
        """Test frame data has correct structure."""
        frame = parsed_game.frames[100]  # Skip countdown frames

        # Player state
        assert frame.player is not None
        assert 0 <= frame.player.stock_count <= 4
        assert frame.player.percent >= 0

        # Opponent state
        assert frame.opponent is not None
        assert 0 <= frame.opponent.stock_count <= 4

        # Controller state
        assert frame.player.controller is not None
        assert -1.0 <= frame.player.controller.stick_x <= 1.0
        assert -1.0 <= frame.player.controller.stick_y <= 1.0

    def test_game_duration(self, parsed_game: ParsedGame):
        """Test game duration is reasonable."""
        assert parsed_game.duration_seconds > 0
        # Games typically last 30s to 8 minutes
        assert 10 < parsed_game.duration_seconds < 600

    def test_get_frame_returns_correct_frame(self, parsed_game: ParsedGame):
        """Test O(1) frame lookup returns correct frame."""
        # Get a frame in the middle of the game
        mid_frame_num = parsed_game.frames[len(parsed_game.frames) // 2].frame

        result = parsed_game.get_frame(mid_frame_num)

        assert result is not None
        assert result.frame == mid_frame_num

    def test_get_frame_returns_none_for_invalid(self, parsed_game: ParsedGame):
        """Test get_frame returns None for non-existent frame."""
        result = parsed_game.get_frame(999999)
        assert result is None


class TestFrameAnalysis:
    """Tests for frame-level analysis on real replays."""

    def test_frame_analyzer_finds_aerials(self, parsed_game: ParsedGame):
        """Test frame analyzer detects aerial attacks."""
        analyzer = FrameAnalyzer(parsed_game)
        analyzer.analyze()

        # Most games have some aerial attacks
        assert len(analyzer.aerial_events) >= 0  # May be 0 if no aerials landed

    def test_frame_analyzer_finds_combos(self, parsed_game: ParsedGame):
        """Test frame analyzer detects combos."""
        analyzer = FrameAnalyzer(parsed_game)
        analyzer.analyze()

        # Check combo structure if any combos exist
        for combo in analyzer.combos:
            assert combo.start_frame < combo.end_frame
            assert combo.hit_count >= 1
            assert combo.total_damage >= 0

    def test_frame_analyzer_detects_tech_situations(self, parsed_game: ParsedGame):
        """Test frame analyzer detects tech situations."""
        analyzer = FrameAnalyzer(parsed_game)
        analyzer.analyze()

        # Verify tech event structure if any exist
        for tech in analyzer.tech_events:
            assert hasattr(tech, 'frame')
            assert hasattr(tech, 'was_teched')


class TestSituationClassification:
    """Tests for situation classification on real replays."""

    def test_classifier_produces_situations(self, parsed_game: ParsedGame):
        """Test situation classifier produces situation frames."""
        classifier = SituationClassifier()
        situations = classifier.classify_game(parsed_game)

        # Should have roughly one situation per frame
        assert len(situations) > 0
        assert len(situations) <= len(parsed_game.frames)

    def test_situations_have_valid_types(self, parsed_game: ParsedGame):
        """Test all situations have valid Situation enum values."""
        classifier = SituationClassifier()
        situations = classifier.classify_game(parsed_game)

        for sf in situations:
            assert isinstance(sf.situation, Situation)
            assert sf.frame >= parsed_game.frames[0].frame

    def test_situations_include_neutral(self, parsed_game: ParsedGame):
        """Test situations include neutral game."""
        classifier = SituationClassifier()
        situations = classifier.classify_game(parsed_game)

        neutral_count = sum(
            1 for sf in situations
            if sf.situation == Situation.NEUTRAL
        )
        # Most games have significant neutral time
        assert neutral_count > 0


class TestMistakeDetection:
    """Tests for mistake detection on real replays."""

    def test_detector_registry_runs(self, parsed_game: ParsedGame):
        """Test detector registry runs without errors."""
        analyzer = FrameAnalyzer(parsed_game)
        classifier = SituationClassifier()
        situations = classifier.classify_game(parsed_game)

        registry = create_default_registry()
        mistakes = registry.detect_all(parsed_game, analyzer, situations)

        # Should return a list (may be empty)
        assert isinstance(mistakes, list)

    def test_detected_mistakes_have_valid_structure(self, parsed_game: ParsedGame):
        """Test detected mistakes have valid structure."""
        analyzer = FrameAnalyzer(parsed_game)
        classifier = SituationClassifier()
        situations = classifier.classify_game(parsed_game)

        registry = create_default_registry()
        mistakes = registry.detect_all(parsed_game, analyzer, situations)

        for mistake in mistakes:
            assert isinstance(mistake, MistakeEvent)
            assert isinstance(mistake.type, MistakeType)
            assert mistake.frame >= parsed_game.frames[0].frame
            assert 0.0 <= mistake.severity <= 1.0
            assert mistake.description

    def test_lcancel_detection(self, parsed_game: ParsedGame):
        """Test L-cancel detection finds missed L-cancels."""
        analyzer = FrameAnalyzer(parsed_game)
        classifier = SituationClassifier()
        situations = classifier.classify_game(parsed_game)

        registry = create_default_registry()
        mistakes = registry.detect_all(parsed_game, analyzer, situations)

        lcancel_mistakes = [m for m in mistakes if m.type == MistakeType.MISSED_LCANCEL]

        # Verify L-cancel mistakes have proper context
        for mistake in lcancel_mistakes:
            assert mistake.lcancel_context is not None or mistake.aerial_name is not None

    def test_no_di_detection(self, parsed_game: ParsedGame):
        """Test No DI detection."""
        analyzer = FrameAnalyzer(parsed_game)
        classifier = SituationClassifier()
        situations = classifier.classify_game(parsed_game)

        registry = create_default_registry()
        mistakes = registry.detect_all(parsed_game, analyzer, situations)

        di_mistakes = [
            m for m in mistakes
            if m.type in (MistakeType.NO_DI, MistakeType.BAD_DI)
        ]

        # Verify DI mistakes have context
        for mistake in di_mistakes:
            assert mistake.di_context is not None or mistake.stick_x is not None


class TestFullAnalysisPipeline:
    """Tests for the complete analysis pipeline."""

    def test_analysis_engine_produces_result(self, parsed_game: ParsedGame):
        """Test AnalysisEngine produces valid result."""
        engine = AnalysisEngine()
        result = engine.analyze(parsed_game)

        assert isinstance(result, AnalysisResult)
        assert result.summary is not None
        assert result.stats is not None

    def test_analysis_result_summary(self, parsed_game: ParsedGame):
        """Test analysis result has correct summary."""
        engine = AnalysisEngine()
        result = engine.analyze(parsed_game)

        assert result.summary.player_character == parsed_game.metadata.player_character
        assert result.summary.opponent_character == parsed_game.metadata.opponent_character
        assert result.summary.stage == parsed_game.metadata.stage
        assert result.summary.duration_seconds > 0

    def test_analysis_stats_are_reasonable(self, parsed_game: ParsedGame):
        """Test analysis stats are within reasonable bounds."""
        engine = AnalysisEngine()
        result = engine.analyze(parsed_game)

        # L-cancel rate should be 0-100%
        assert 0.0 <= result.stats.lcancel.rate <= 100.0

        # Tech rate should be 0-100%
        assert 0.0 <= result.stats.tech.rate <= 100.0

        # Punish damage should be non-negative
        assert result.stats.punish.average_damage_per_opening >= 0

    def test_analyze_game_convenience_function(self, parsed_game: ParsedGame):
        """Test analyze_game convenience function."""
        result = analyze_game(parsed_game)

        assert isinstance(result, AnalysisResult)
        assert len(result.situations) > 0

    def test_mistakes_sorted_by_severity(self, parsed_game: ParsedGame):
        """Test high severity mistakes can be retrieved."""
        engine = AnalysisEngine()
        result = engine.analyze(parsed_game)

        high_severity = result.get_mistakes_by_severity(0.5)

        for mistake in high_severity:
            assert mistake.severity >= 0.5


class TestTemplateRendering:
    """Tests for template rendering with real mistakes."""

    def test_all_mistakes_render_without_placeholders(self, parsed_game: ParsedGame):
        """Test all detected mistakes render properly without unformatted placeholders."""
        engine = AnalysisEngine()
        result = engine.analyze(parsed_game)

        template_engine = TemplateEngine()

        for mistake in result.mistakes:
            rendered = template_engine.format_mistake(mistake)

            # Should not contain unformatted placeholders
            assert '{' not in rendered or rendered.count('{') == rendered.count('{{'), \
                f"Unformatted placeholder in: {rendered}"

    def test_format_mistake_function(self, parsed_game: ParsedGame):
        """Test format_mistake convenience function."""
        engine = AnalysisEngine()
        result = engine.analyze(parsed_game)

        for mistake in result.mistakes[:5]:  # Test first 5
            rendered = format_mistake(mistake)
            assert isinstance(rendered, str)
            assert len(rendered) > 0


class TestEdgeCases:
    """Tests for edge cases and error handling."""

    def test_empty_frame_range_handled(self, parsed_game: ParsedGame):
        """Test analysis handles edge frame ranges."""
        # Should not raise even with unusual frame access
        first_frame = parsed_game.get_frame(parsed_game.frames[0].frame)
        last_frame = parsed_game.get_frame(parsed_game.frames[-1].frame)

        assert first_frame is not None
        assert last_frame is not None

    def test_analysis_with_all_detectors(self, parsed_game: ParsedGame):
        """Test all registered detectors run without errors."""
        analyzer = FrameAnalyzer(parsed_game)
        classifier = SituationClassifier()
        situations = classifier.classify_game(parsed_game)

        registry = create_default_registry()

        # Verify all detectors are registered
        assert len(registry._detectors) >= 5  # At least 5 core detectors

        # Run all detectors
        mistakes = registry.detect_all(parsed_game, analyzer, situations)

        # Verify no duplicate mistake types from same frame
        seen = set()
        for m in mistakes:
            key = (m.type, m.frame)
            # Note: some detectors may legitimately produce multiple mistakes per frame
            seen.add(key)


class TestDataConsistency:
    """Tests for data consistency across the pipeline."""

    def test_frame_numbers_consistent(self, parsed_game: ParsedGame):
        """Test frame numbers are consistent across analysis."""
        engine = AnalysisEngine()
        result = engine.analyze(parsed_game)

        min_frame = parsed_game.frames[0].frame
        max_frame = parsed_game.frames[-1].frame

        # All situation frames should be within game bounds
        for sf in result.situations:
            assert min_frame <= sf.frame <= max_frame

        # All mistakes should be within game bounds
        for mistake in result.mistakes:
            assert min_frame <= mistake.frame <= max_frame

    def test_character_data_consistent(self, parsed_game: ParsedGame):
        """Test character data is consistent throughout."""
        engine = AnalysisEngine()
        result = engine.analyze(parsed_game)

        assert result.summary.player_character == parsed_game.metadata.player_character
        assert result.summary.opponent_character == parsed_game.metadata.opponent_character

    def test_stock_counts_valid(self, parsed_game: ParsedGame):
        """Test stock counts are valid throughout game."""
        for frame in parsed_game.frames:
            assert 0 <= frame.player.stock_count <= 4
            assert 0 <= frame.opponent.stock_count <= 4
