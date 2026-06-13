"""JSON export for analysis results."""

import json
from dataclasses import asdict, is_dataclass
from typing import Any

from mra.analysis import AnalysisResult, ContextualInsight, MistakeEvent


def _serialize_context(context: Any) -> dict[str, Any]:
    """Serialize a typed context dataclass to dict."""
    if context is None:
        return {}
    if is_dataclass(context):
        return asdict(context)
    return {}


def _serialize_mistake(mistake: MistakeEvent) -> dict[str, Any]:
    """Serialize a MistakeEvent with its typed context.

    Args:
        mistake: The mistake event to serialize

    Returns:
        Dictionary suitable for JSON serialization
    """
    # Base fields
    result: dict[str, Any] = {
        "type": mistake.type.value,
        "frame": mistake.frame,
        "timestamp": mistake.to_timestamp(),
        "severity": mistake.severity,
        "severity_label": _get_severity_label(mistake.severity),
        "description": mistake.description,
        "impact": mistake.impact_description,
        "calculator_verified": mistake.calculator_verified,
    }

    # Situation if present
    if mistake.situation:
        result["situation"] = mistake.situation.value

    # Calculator-enhanced fields
    if mistake.calculator_verified:
        calc_data: dict[str, Any] = {}
        if mistake.available_kill_moves:
            calc_data["available_kill_moves"] = mistake.available_kill_moves
        if mistake.details.get("di_grade"):
            calc_data["di_grade"] = mistake.details["di_grade"]
            calc_data["grade_explanation"] = mistake.details.get("grade_explanation", "")
        if mistake.details.get("optimal_di_angle") is not None:
            calc_data["optimal_di_angle"] = mistake.details["optimal_di_angle"]
        if mistake.details.get("actual_di_angle") is not None:
            calc_data["actual_di_angle"] = mistake.details["actual_di_angle"]
        if calc_data:
            result["calculator_data"] = calc_data

    # Serialize the appropriate typed context based on mistake type
    if mistake.lcancel_context:
        result["context"] = {
            "type": "lcancel",
            **_serialize_context(mistake.lcancel_context),
        }
    elif mistake.tech_context:
        result["context"] = {
            "type": "tech",
            **_serialize_context(mistake.tech_context),
        }
    elif mistake.di_context:
        result["context"] = {
            "type": "di",
            **_serialize_context(mistake.di_context),
        }
    elif mistake.punish_context:
        result["context"] = {
            "type": "punish",
            **_serialize_context(mistake.punish_context),
        }
    elif mistake.edgeguard_context:
        result["context"] = {
            "type": "edgeguard",
            **_serialize_context(mistake.edgeguard_context),
        }
    elif mistake.recovery_context:
        result["context"] = {
            "type": "recovery",
            **_serialize_context(mistake.recovery_context),
        }
    elif mistake.details:
        # Fall back to legacy details dict
        result["context"] = {
            "type": "generic",
            **mistake.details,
        }

    # Include legacy fields if present (for backwards compatibility)
    legacy_fields = {}
    if mistake.aerial_name:
        legacy_fields["aerial_name"] = mistake.aerial_name
    if mistake.extra_lag is not None:
        legacy_fields["extra_lag"] = mistake.extra_lag
    if mistake.stick_x is not None:
        legacy_fields["stick_x"] = mistake.stick_x
    if mistake.stick_y is not None:
        legacy_fields["stick_y"] = mistake.stick_y
    if mistake.recommended_di:
        legacy_fields["recommended_di"] = mistake.recommended_di
    if mistake.damage_dealt is not None:
        legacy_fields["damage_dealt"] = mistake.damage_dealt
    if mistake.optimal_damage is not None:
        legacy_fields["optimal_damage"] = mistake.optimal_damage

    if legacy_fields:
        result["legacy"] = legacy_fields

    return result


def _get_severity_label(severity: float) -> str:
    """Convert severity float to human-readable label."""
    if severity >= 0.8:
        return "critical"
    elif severity >= 0.6:
        return "major"
    elif severity >= 0.4:
        return "moderate"
    elif severity >= 0.2:
        return "minor"
    return "minimal"


def _serialize_insight(insight: ContextualInsight) -> dict[str, Any]:
    """Serialize a ContextualInsight to dict."""
    return {
        "category": insight.category,
        "severity": insight.severity.value,
        "title": insight.title,
        "description": insight.description,
        "your_stat": insight.your_stat,
        "baseline_stat": insight.baseline_stat,
        "context": insight.context,
        "actionable_tip": insight.actionable_tip,
    }


def _serialize_milestone(milestone) -> dict[str, Any]:
    """Serialize a MilestoneEvent to dict."""
    result = {
        "type": milestone.type.value,
        "frame": milestone.frame,
        "timestamp": milestone.to_timestamp(),
        "percent": milestone.percent,
        "description": milestone.description,
        "is_offensive": milestone.is_offensive,
        "priority": milestone.priority,
    }
    if milestone.move:
        result["move"] = milestone.move
    if milestone.kill_threshold:
        result["kill_threshold"] = {
            "move": milestone.kill_threshold.move,
            "kill_percent_no_di": milestone.kill_threshold.kill_percent_no_di,
            "kill_percent_optimal_di": milestone.kill_threshold.kill_percent_optimal_di,
        }
    return result


def _serialize_edgeguard_situation(situation) -> dict[str, Any]:
    """Serialize an EdgeguardSituation to dict."""
    result = {
        "frame": situation.frame,
        "opponent_percent": situation.opponent_percent,
        "opponent_x": situation.opponent_x,
        "opponent_y": situation.opponent_y,
        "recovery_height": situation.recovery_height.value,
        "player_went_offstage": situation.player_went_offstage,
        "opponent_recovered": situation.opponent_recovered,
        "was_successful": situation.was_successful,
    }
    if situation.recommendations:
        result["recommendations"] = [
            {
                "option": rec.option.value,
                "risk": rec.risk.value,
                "score": rec.score,
                "description": rec.description,
                "coverage": rec.coverage,
                "weakness": rec.weakness,
            }
            for rec in situation.recommendations[:3]  # Top 3 recommendations
        ]
    return result


def _serialize_edgeguard_stats(stats) -> dict[str, Any]:
    """Serialize EdgeguardStats to dict."""
    return {
        "total_situations": stats.total_situations,
        "successful_edgeguards": stats.successful_edgeguards,
        "passive_edgeguards": stats.passive_edgeguards,
        "failed_edgeguards": stats.failed_edgeguards,
        "success_rate": stats.success_rate,
        "high_recovery_situations": stats.high_recovery_situations,
        "mid_recovery_situations": stats.mid_recovery_situations,
        "low_recovery_situations": stats.low_recovery_situations,
    }


def export_to_json(result: AnalysisResult, pretty: bool = True) -> str:
    """Export analysis result to JSON string.

    Args:
        result: Analysis result to export
        pretty: Whether to format with indentation

    Returns:
        JSON string
    """
    data = result_to_dict(result)
    indent = 2 if pretty else None
    return json.dumps(data, indent=indent, default=str)


def result_to_dict(result: AnalysisResult) -> dict[str, Any]:
    """Convert analysis result to dictionary.

    Args:
        result: Analysis result to convert

    Returns:
        Dictionary suitable for JSON serialization
    """
    summary = result.summary
    stats = result.stats

    output = {
        "metadata": {
            "player_character": summary.player_character.name,
            "opponent_character": summary.opponent_character.name,
            "stage": summary.stage.name,
            "duration_frames": summary.duration_frames,
            "duration_seconds": summary.duration_seconds,
            "player_won": summary.player_won,
            "player_stocks": summary.player_stocks_remaining,
            "opponent_stocks": summary.opponent_stocks_remaining,
        },
        "stats": {
            "lcancel": {
                "rate": stats.lcancel.rate,
                "successful": stats.lcancel.successful_lcancels,
                "total": stats.lcancel.total_aerials,
                "missed": stats.lcancel.missed_lcancels,
            },
            "tech": {
                "rate": stats.tech.rate,
                "successful": stats.tech.successful_techs,
                "total": stats.tech.total_tech_situations,
                "missed": stats.tech.missed_techs,
            },
            "punish": {
                "total_openings": stats.punish.total_openings,
                "total_damage": stats.punish.total_damage,
                "avg_damage_per_opening": stats.punish.average_damage_per_opening,
                "kills": stats.punish.kills,
                "openings_per_kill": stats.punish.openings_per_kill,
            },
            "input_quality": {
                "di_quality_rates": stats.input_quality.di_quality_rates,
                "avg_di_magnitude": stats.input_quality.avg_di_magnitude,
                "total_sdi_inputs": stats.input_quality.total_sdi_inputs,
                "avg_sdi_per_hitstun": stats.input_quality.avg_sdi_per_hitstun,
                "dash_dance_instances": stats.input_quality.dash_dance_instances,
            },
        },
        "mistakes": [
            _serialize_mistake(m) for m in result.mistakes
        ],
        "mistake_counts": {
            mtype.value: count
            for mtype, count in stats.mistake_counts.items()
        },
        "combos": [
            {
                "start_frame": c.start_frame,
                "end_frame": c.end_frame,
                "duration_frames": c.duration_frames,
                "total_damage": c.total_damage,
                "hit_count": c.hit_count,
                "damage_per_hit": c.damage_per_hit,
                "opener": c.opener,
                "killed": c.killed,
                "start_percent": c.start_percent,
                "end_percent": c.end_percent,
                "notation": c.to_notation(),
                "was_true_combo": c.was_true_combo,
                "involved_edgeguard": c.involved_edgeguard,
                "hits": [
                    {
                        "frame": h.frame,
                        "move": h.move_name,
                        "damage": h.damage,
                    }
                    for h in c.hits
                ] if c.hits else [],
            }
            for c in result.combos
        ],
        "combo_defense": [
            {
                "start_frame": c.start_frame,
                "end_frame": c.end_frame,
                "duration_frames": c.duration_frames,
                "total_damage": c.total_damage,
                "hit_count": c.hit_count,
                "killed": c.killed,
                "start_percent": c.start_percent,
                "end_percent": c.end_percent,
                "escape_method": c.escape_method,
                "hits": [
                    {
                        "frame": h.frame,
                        "move": h.move_name,
                        "damage": h.damage,
                        "di_quality": h.di_quality,
                        "sdi_inputs": h.sdi_inputs,
                    }
                    for h in c.hits
                ] if c.hits else [],
            }
            for c in result.combo_defense
        ],
        "key_frames": result.key_moments,
    }

    # Add divergences if present
    if result.divergences:
        output["divergences"] = [
            {
                "frame": d.frame,
                "timestamp": d.to_timestamp(),
                "situation": d.situation,
                "severity": d.severity,
                "user_action": d.user_action,
                "ai_action": d.ai_action,
                "ai_confidence": d.ai_confidence,
            }
            for d in result.divergences
        ]

    # Add milestones if present (Phase 2)
    if result.milestones:
        output["milestones"] = [
            _serialize_milestone(m) for m in result.milestones
        ]
        # Add milestone summary
        offensive = [m for m in result.milestones if m.is_offensive]
        defensive = [m for m in result.milestones if not m.is_offensive]
        output["milestone_summary"] = {
            "total_milestones": len(result.milestones),
            "offensive_milestones": len(offensive),
            "defensive_milestones": len(defensive),
            "kill_options_unlocked": len([
                m for m in offensive if m.type.value == "kill_option_available"
            ]),
            "guaranteed_kills_unlocked": len([
                m for m in offensive if m.type.value == "guaranteed_kill_available"
            ]),
            "danger_zone_entries": len([
                m for m in defensive if m.type.value == "entered_danger_zone"
            ]),
            "critical_zone_entries": len([
                m for m in defensive if m.type.value == "entered_critical_zone"
            ]),
        }

    # Add edgeguard analysis if present (Phase 3)
    if result.edgeguard_situations:
        output["edgeguard_situations"] = [
            _serialize_edgeguard_situation(s) for s in result.edgeguard_situations
        ]
    if result.edgeguard_stats and result.edgeguard_stats.total_situations > 0:
        output["edgeguard_stats"] = _serialize_edgeguard_stats(result.edgeguard_stats)

    # Add insights if present
    if result.insights:
        output["insights"] = [
            _serialize_insight(i) for i in result.insights
        ]

    # Add neutral game analysis if present
    if result.neutral:
        neutral = result.neutral
        output["neutral_game"] = {
            "neutral_win_rate": neutral.neutral_win_rate,
            "approach_success_rate": neutral.approach_success_rate,
            "whiff_punish_rate": neutral.whiff_punish_rate,
            "total_approaches": len(neutral.approaches) if neutral.approaches else 0,
            "successful_approaches": len([
                a for a in neutral.approaches if a.result == "hit"
            ]) if neutral.approaches else 0,
            "best_approach": (
                neutral.best_approach_option if neutral.best_approach_option else None
            ),
            "stage_control": {
                "stage_control_percentage": neutral.stage_control.stage_control_percentage,
                "center_stage_frames": neutral.stage_control.center_stage_frames,
                "corner_frames": neutral.stage_control.corner_frames,
                "platform_frames": neutral.stage_control.platform_frames,
                "ledge_frames": neutral.stage_control.ledge_frames,
            } if neutral.stage_control else None,
        }

    # Add calculator summary if any mistakes were calculator-verified
    calc_verified = [m for m in result.mistakes if m.calculator_verified]
    if calc_verified:
        # Compute DI grade distribution
        di_grades = {}
        for m in calc_verified:
            grade = m.details.get("di_grade")
            if grade:
                di_grades[grade] = di_grades.get(grade, 0) + 1

        output["calculator_summary"] = {
            "calculator_verified_count": len(calc_verified),
            "total_mistakes": len(result.mistakes),
            "verification_rate": (
                len(calc_verified) / len(result.mistakes) if result.mistakes else 0
            ),
            "di_grade_distribution": di_grades,
        }

    return output
