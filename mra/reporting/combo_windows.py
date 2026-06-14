"""Public combo-window export for downstream video planning.

This module exports a versioned, public-safe file contract. It deliberately
does not include replay paths, player tags, capture paths, or runtime commands.
Private tooling can add those fields later after owner-approved runtime work.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from mra.analysis import AnalysisResult, ComboSequence

SCHEMA_VERSION = "combo-highlight-window/v1"
DEFAULT_PRE_ROLL_FRAMES = 120
DEFAULT_POST_ROLL_FRAMES = 180


def export_combo_windows(
    result: AnalysisResult,
    *,
    max_windows: int = 25,
    min_damage: float = 40.0,
    min_hits: int = 3,
    include_defense: bool = False,
    pretty: bool = True,
) -> str:
    """Serialize public-safe combo windows as JSON."""
    payload = combo_windows_to_dict(
        result,
        max_windows=max_windows,
        min_damage=min_damage,
        min_hits=min_hits,
        include_defense=include_defense,
    )
    indent = 2 if pretty else None
    return json.dumps(payload, indent=indent)


def write_combo_windows(
    result: AnalysisResult,
    output_path: Path,
    *,
    max_windows: int = 25,
    min_damage: float = 40.0,
    min_hits: int = 3,
    include_defense: bool = False,
) -> dict[str, Any]:
    """Write public-safe combo windows and return the exported payload."""
    payload = combo_windows_to_dict(
        result,
        max_windows=max_windows,
        min_damage=min_damage,
        min_hits=min_hits,
        include_defense=include_defense,
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return payload


def combo_windows_to_dict(
    result: AnalysisResult,
    *,
    max_windows: int = 25,
    min_damage: float = 40.0,
    min_hits: int = 3,
    include_defense: bool = False,
) -> dict[str, Any]:
    """Convert an analysis result to the combo-highlight-window/v1 contract."""
    if max_windows < 1:
        raise ValueError("max_windows must be at least 1")
    if min_damage < 0:
        raise ValueError("min_damage must be non-negative")
    if min_hits < 1:
        raise ValueError("min_hits must be at least 1")

    candidates: list[dict[str, Any]] = []
    for index, combo in enumerate(result.combos, start=1):
        candidates.append(_window_from_combo(result, combo, source="offense", index=index))
    if include_defense:
        for index, combo in enumerate(result.combo_defense, start=1):
            candidates.append(_window_from_combo(result, combo, source="defense", index=index))

    filtered = [
        window
        for window in candidates
        if window["damage"] >= min_damage and window["hits"] >= min_hits
    ]
    filtered.sort(key=lambda item: (-float(item["score"]), int(item["startFrame"])))
    windows = filtered[:max_windows]

    return {
        "schemaVersion": SCHEMA_VERSION,
        "producer": "melee-replay-coach",
        "purpose": "public-safe combo window handoff for non-live planning",
        "runtimeApproval": False,
        "metadata": _metadata(result),
        "exportOptions": {
            "maxWindows": max_windows,
            "minDamage": min_damage,
            "minHits": min_hits,
            "includeDefense": include_defense,
            "preRollFrames": DEFAULT_PRE_ROLL_FRAMES,
            "postRollFrames": DEFAULT_POST_ROLL_FRAMES,
        },
        "summary": {
            "candidateCount": len(candidates),
            "windowCount": len(windows),
            "offenseCount": sum(1 for window in windows if window["source"] == "offense"),
            "defenseCount": sum(1 for window in windows if window["source"] == "defense"),
        },
        "windows": windows,
    }


def _metadata(result: AnalysisResult) -> dict[str, Any]:
    summary = result.summary
    return {
        "playerCharacter": _enum_value(summary.player_character),
        "opponentCharacter": _enum_value(summary.opponent_character),
        "stage": _enum_value(summary.stage),
        "durationFrames": summary.duration_frames,
        "durationSeconds": round(float(summary.duration_seconds), 3),
        "playerWon": summary.player_won,
        "privateFieldsOmitted": [
            "replay_path",
            "player_tag",
            "opponent_tag",
            "local_path",
            "capture_artifact",
        ],
    }


def _window_from_combo(
    result: AnalysisResult,
    combo: ComboSequence,
    *,
    source: str,
    index: int,
) -> dict[str, Any]:
    summary = result.summary
    start_frame = int(combo.start_frame)
    end_frame = int(combo.end_frame) if combo.end_frame is not None else start_frame + 60
    end_frame = max(end_frame, start_frame + 1)
    moves = combo.move_sequence
    score = _score_combo(combo)
    tags = _tags_for_combo(combo, source)

    if source == "defense":
        attacker = _enum_value(summary.opponent_character)
        victim = _enum_value(summary.player_character)
    else:
        attacker = _enum_value(summary.player_character)
        victim = _enum_value(summary.opponent_character)

    return {
        "id": f"{source}-{index:04d}",
        "source": source,
        "startFrame": start_frame,
        "endFrame": end_frame,
        "durationFrames": end_frame - start_frame,
        "startSeconds": round(start_frame / 60.0, 3),
        "endSeconds": round(end_frame / 60.0, 3),
        "preRollFrames": DEFAULT_PRE_ROLL_FRAMES,
        "postRollFrames": DEFAULT_POST_ROLL_FRAMES,
        "attackerCharacter": attacker,
        "victimCharacter": victim,
        "stage": _enum_value(summary.stage),
        "hits": int(combo.hit_count),
        "damage": round(float(combo.total_damage), 3),
        "killed": bool(combo.killed),
        "startPercent": round(float(combo.start_percent), 3),
        "endPercent": round(float(combo.end_percent), 3),
        "moves": moves,
        "moveVariety": len({move.lower() for move in moves}),
        "notation": combo.to_notation(),
        "score": round(score, 3),
        "tags": tags,
    }


def _score_combo(combo: ComboSequence) -> float:
    score = float(combo.total_damage) + float(combo.hit_count * 3)
    if combo.killed:
        score += 40
    if combo.involved_edgeguard:
        score += 10
    if combo.was_true_combo:
        score += 5
    score += min(len({move.lower() for move in combo.move_sequence}) * 2, 10)
    return score


def _tags_for_combo(combo: ComboSequence, source: str) -> list[str]:
    tags = [source]
    if combo.killed:
        tags.append("kill")
    if combo.involved_edgeguard:
        tags.append("edgeguard")
    if combo.was_true_combo:
        tags.append("true-combo")
    if combo.end_frame is None:
        tags.append("open-ended")
    if combo.hit_count >= 5:
        tags.append("multi-hit")
    return tags


def _enum_value(value: object) -> str:
    name = getattr(value, "name", None)
    return str(name if name is not None else value).lower()
