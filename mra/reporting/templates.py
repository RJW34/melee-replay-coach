"""Template engine for report generation.

Uses YAML templates from knowledge/templates/feedback.yaml to format
mistake descriptions and reports. Supports variable substitution with
{variable_name} syntax.
"""

from pathlib import Path
from typing import Any, Optional

import yaml

from mra.analysis import AnalysisResult, MistakeEvent, MistakeType


class TemplateEngine:
    """Loads and applies feedback templates."""

    def __init__(self, templates_path: Optional[Path] = None):
        """Initialize template engine.

        Args:
            templates_path: Path to feedback.yaml. If None, uses default location.
        """
        self.templates: dict[str, str] = {}

        if templates_path is None:
            # Try default locations
            default_paths = [
                Path("knowledge/templates/feedback.yaml"),
                Path(__file__).parent.parent.parent / "knowledge/templates/feedback.yaml",
            ]
            for path in default_paths:
                if path.exists():
                    templates_path = path
                    break

        if templates_path and templates_path.exists():
            self._load_templates(templates_path)
        else:
            self._use_defaults()

    def _load_templates(self, path: Path) -> None:
        """Load templates from YAML file."""
        with open(path, encoding="utf-8") as f:
            data = yaml.safe_load(f)
            if data and "templates" in data:
                self.templates = data["templates"]

    def _use_defaults(self) -> None:
        """Use built-in default templates."""
        self.templates = {
            "missed_lcancel": "Missed L-Cancel on {move_name} (+{extra_frames}f lag)",
            "missed_tech": "Missed tech, took {opponent_followup_damage}% followup",
            "no_di": "No DI during knockback (stick: {stick_x:.2f}, {stick_y:.2f})",
            "bad_di": "Suboptimal DI - recommend {recommended_direction}",
            "panic_option": "Panic {option_used} after hitstun",
            "unsafe_option": "Predictable pattern: {most_common_option} ({usage_rate_pct})",
            "dropped_punish": "Dropped punish: {actual_damage:.0f}% dealt vs {optimal_damage:.0f}% optimal",
            "dropped_edgeguard": "Opponent recovered at {opponent_percent:.0f}%",
            "suboptimal_punish": "Suboptimal punish: dealt {actual_damage}%, optimal was {optimal_damage}%",
        }

    def format(self, template_name: str, **kwargs: Any) -> str:
        """Apply a template with the given variables.

        Args:
            template_name: Name of template (e.g., "missed_lcancel")
            **kwargs: Variables to substitute

        Returns:
            Formatted string
        """
        template = self.templates.get(template_name)
        if not template:
            # Fallback to simple description
            return kwargs.get("description", f"[{template_name}]")

        try:
            return template.format(**kwargs)
        except KeyError:
            # Missing variable - return template with available vars
            result = template
            for key, value in kwargs.items():
                result = result.replace(f"{{{key}}}", str(value))
            return result

    def format_mistake(self, mistake: MistakeEvent) -> str:
        """Format a mistake event using templates.

        Args:
            mistake: The mistake event to format

        Returns:
            Formatted description string
        """
        # Map mistake type to template name
        template_map = {
            MistakeType.MISSED_LCANCEL: "missed_lcancel",
            MistakeType.MISSED_TECH: "missed_tech",
            MistakeType.NO_DI: "no_di",
            MistakeType.BAD_DI: "bad_di",
            MistakeType.PANIC_OPTION: "panic_option",
            MistakeType.DROPPED_PUNISH: "dropped_punish",
            MistakeType.DROPPED_EDGEGUARD: "dropped_edgeguard",
            MistakeType.UNSAFE_OPTION: "unsafe_option",
            MistakeType.DROPPED_COMBO: "suboptimal_punish",
            MistakeType.PREDICTABLE_RECOVERY: "unsafe_option",
        }

        template_name = template_map.get(mistake.type, mistake.type.value)

        # Build context from mistake fields
        context = {
            "timestamp": mistake.to_timestamp(),
            "frame": mistake.frame,
            "situation": mistake.situation.value if mistake.situation else "unknown",
            "description": mistake.description,
            "context_note": "",
            **mistake.details,
        }

        # Extract context from typed context objects
        if mistake.lcancel_context:
            ctx = mistake.lcancel_context
            context.update({
                "move_name": ctx.aerial_name,
                "extra_frames": ctx.extra_lag,
                "expected_lag": ctx.expected_lag,
                "actual_lag": ctx.actual_lag,
                "context_note": "Autocancel was possible" if ctx.was_autocancel_possible else "",
            })

        if mistake.tech_context:
            ctx = mistake.tech_context
            context.update({
                "tech_situation": ctx.tech_situation,
                "opponent_followup_damage": ctx.followup_damage,
                "knockdown_frames": ctx.knockdown_frames,
                "outcome_state": ctx.opponent_punish or "knockdown",
            })

        if mistake.di_context:
            ctx = mistake.di_context
            context.update({
                "stick_x": ctx.stick_x,
                "stick_y": ctx.stick_y,
                "stick_magnitude": ctx.stick_magnitude,
                "recommended_direction": ctx.recommended_direction,
                "knockback_angle": ctx.knockback_angle,
                "knockback_percent": f"{ctx.knockback_angle:.0f}",  # Use angle as proxy
                "di_effectiveness": ctx.di_effectiveness,
                "kill_percent": ctx.kill_percent,
            })

        if mistake.punish_context:
            ctx = mistake.punish_context
            context.update({
                "actual_damage": ctx.damage_dealt,
                "optimal_damage": ctx.optimal_damage,
                "damage_diff": ctx.optimal_damage - ctx.damage_dealt,
                "efficiency": ctx.efficiency,
                "hit_count": ctx.hit_count,
                "opening_type": ctx.opening_type or "unknown",
                "optimal_sequence": f"{ctx.hit_count}+ hits possible",
            })

        if mistake.edgeguard_context:
            ctx = mistake.edgeguard_context
            context.update({
                "opponent_percent": ctx.opponent_percent,
                "recovery_position": ctx.recovery_type,
                "player_position": ctx.player_position,
                "opponent_resources": ctx.recovery_type,
                "suggested_coverage": f"Cover {ctx.recovery_type} option",
                "frames_to_react": ctx.frames_to_react,
            })

        if mistake.recovery_context:
            ctx = mistake.recovery_context
            context.update({
                "option_used": ctx.pattern_description,
                "times_used": ctx.times_used,
                "predictability": ctx.pattern_predictability,
                "alternatives": ctx.suggested_mixup,
                "opponent_state": "ready to punish",
            })

        # Fallback legacy fields
        if mistake.aerial_name and "move_name" not in context:
            context["move_name"] = mistake.aerial_name
        if mistake.extra_lag and "extra_frames" not in context:
            context["extra_frames"] = mistake.extra_lag
        if mistake.stick_x is not None and "stick_x" not in context:
            context["stick_x"] = mistake.stick_x
            context["stick_y"] = mistake.stick_y or 0
        if mistake.recommended_di and "recommended_direction" not in context:
            context["recommended_direction"] = mistake.recommended_di
        if mistake.damage_dealt is not None and "actual_damage" not in context:
            context["actual_damage"] = mistake.damage_dealt
        if mistake.optimal_damage is not None and "optimal_damage" not in context:
            context["optimal_damage"] = mistake.optimal_damage

        # Format usage_rate as percentage for predictable pattern detection
        if "usage_rate" in context and "usage_rate_pct" not in context:
            context["usage_rate_pct"] = f"{context['usage_rate']:.0%}"

        return self.format(template_name, **context)


# Module-level convenience functions
_default_engine: Optional[TemplateEngine] = None


def get_engine() -> TemplateEngine:
    """Get the default template engine (lazy-loaded)."""
    global _default_engine
    if _default_engine is None:
        _default_engine = TemplateEngine()
    return _default_engine


def format_mistake(mistake: MistakeEvent) -> str:
    """Format a mistake using the default template engine."""
    return get_engine().format_mistake(mistake)


def format_report(result: AnalysisResult) -> str:
    """Format a full analysis report using templates."""
    engine = get_engine()
    summary = result.summary
    stats = result.stats

    # Build game summary context
    context = {
        "player_char": summary.player_character.name.replace("_", " ").title(),
        "opponent_char": summary.opponent_character.name.replace("_", " ").title(),
        "stage": summary.stage.name.replace("_", " ").title(),
        "result": "Win" if summary.player_won else "Loss",
        "duration": f"{summary.duration_seconds:.1f}s",
        "lcancel_rate": f"{stats.lcancel.rate:.1f}",
        "lcancels_hit": stats.lcancel.successful_lcancels,
        "lcancels_total": stats.lcancel.total_aerials,
        "techs_missed": stats.tech.missed_techs,
        "avg_punish_damage": f"{stats.punish.average_damage_per_opening:.1f}",
        "openings_per_kill": f"{stats.punish.openings_per_kill:.1f}" if stats.punish.openings_per_kill > 0 else "N/A",
    }

    return engine.format("game_summary", **context)
