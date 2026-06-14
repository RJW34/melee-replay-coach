"""Tests for the public combo-highlight-window export."""

import json

from mra.analysis import AnalysisResult, AnalysisStats, ComboHit, ComboSequence, GameSummary
from mra.parsing.types import Character, Stage
from mra.reporting.combo_windows import (
    SCHEMA_VERSION,
    combo_windows_to_dict,
    export_combo_windows,
)


def _result() -> AnalysisResult:
    return AnalysisResult(
        summary=GameSummary(
            player_character=Character.FOX,
            opponent_character=Character.MARTH,
            stage=Stage.BATTLEFIELD,
            duration_frames=7200,
            duration_seconds=120.0,
            player_won=True,
            player_stocks_remaining=2,
            opponent_stocks_remaining=0,
        ),
        stats=AnalysisStats(),
        situations=[],
        situation_transitions=[],
        mistakes=[],
        combos=[
            ComboSequence(
                start_frame=1200,
                end_frame=1500,
                total_damage=68.5,
                hit_count=5,
                opener="grab",
                killed=True,
                start_percent=12.0,
                end_percent=80.5,
                was_true_combo=True,
                hits=[
                    ComboHit(frame=1200, move_name="grab", damage=0.0),
                    ComboHit(frame=1230, move_name="up throw", damage=7.0),
                    ComboHit(frame=1300, move_name="up air", damage=13.0),
                ],
            ),
            ComboSequence(
                start_frame=3000,
                end_frame=3060,
                total_damage=12.0,
                hit_count=1,
                opener="nair",
                start_percent=40.0,
                end_percent=52.0,
            ),
        ],
        combo_defense=[
            ComboSequence(
                start_frame=4000,
                end_frame=4240,
                total_damage=55.0,
                hit_count=4,
                opener="dash attack",
                start_percent=25.0,
                end_percent=80.0,
                is_defensive=True,
            )
        ],
        aerials=[],
    )


def test_combo_window_export_is_versioned_and_public_safe() -> None:
    payload = combo_windows_to_dict(_result())

    assert payload["schemaVersion"] == SCHEMA_VERSION
    assert payload["runtimeApproval"] is False
    assert payload["summary"]["candidateCount"] == 2
    assert payload["summary"]["windowCount"] == 1
    assert payload["windows"][0]["id"] == "offense-0001"
    assert payload["windows"][0]["killed"] is True
    assert payload["windows"][0]["attackerCharacter"] == "fox"
    assert payload["windows"][0]["victimCharacter"] == "marth"
    assert "kill" in payload["windows"][0]["tags"]

    encoded = json.dumps(payload).lower()
    assert ".slp" not in encoded
    assert "replay_path" in encoded  # documented as omitted, not populated
    assert "player_tag" in encoded
    assert "local_path" in encoded


def test_combo_window_export_can_include_defensive_combos() -> None:
    payload = combo_windows_to_dict(_result(), include_defense=True, min_damage=40.0, min_hits=3)

    assert payload["summary"]["candidateCount"] == 3
    assert payload["summary"]["windowCount"] == 2
    assert {window["source"] for window in payload["windows"]} == {"offense", "defense"}


def test_export_combo_windows_json_round_trips() -> None:
    payload = json.loads(export_combo_windows(_result(), pretty=False))

    assert payload["schemaVersion"] == "combo-highlight-window/v1"
    assert payload["exportOptions"]["minDamage"] == 40.0
