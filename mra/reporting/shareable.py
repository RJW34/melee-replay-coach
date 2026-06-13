"""Shareable output formats for communication apps.

Generates companion files that display well in Slack, Discord, iMessage, etc.
"""

from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

from mra.analysis.engine import AnalysisResult


def _get_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    """Get a font, falling back to default if custom fonts unavailable."""
    # Try common system fonts
    font_names = [
        "arial.ttf",
        "Arial.ttf",
        "DejaVuSans.ttf",
        "Helvetica.ttf",
        "segoeui.ttf",
    ]
    if bold:
        font_names = [
            "arialbd.ttf",
            "Arial Bold.ttf",
            "DejaVuSans-Bold.ttf",
            "Helvetica-Bold.ttf",
            "segoeuib.ttf",
        ] + font_names

    for font_name in font_names:
        try:
            return ImageFont.truetype(font_name, size)
        except (OSError, IOError):
            continue

    # Fall back to default
    return ImageFont.load_default()


def _get_grade_color(rate: float) -> tuple[int, int, int]:
    """Get color based on performance rate (0-100)."""
    if rate >= 90:
        return (34, 197, 94)  # Green
    elif rate >= 70:
        return (234, 179, 8)  # Yellow
    elif rate >= 50:
        return (249, 115, 22)  # Orange
    else:
        return (239, 68, 68)  # Red


def _get_result_emoji(won: bool) -> str:
    """Get win/loss indicator."""
    return "W" if won else "L"


def generate_summary_card(
    result: AnalysisResult,
    output_path: Path,
    width: int = 600,
    height: int = 400,
) -> Path:
    """Generate a PNG summary card for sharing.

    Args:
        result: Analysis result to visualize
        output_path: Where to save the PNG
        width: Card width in pixels
        height: Card height in pixels

    Returns:
        Path to the generated PNG file
    """
    # Create image with dark background
    bg_color = (30, 30, 35)
    img = Image.new("RGB", (width, height), bg_color)
    draw = ImageDraw.Draw(img)

    # Fonts
    title_font = _get_font(28, bold=True)
    header_font = _get_font(20, bold=True)
    stat_font = _get_font(18)
    small_font = _get_font(14)

    # Colors
    white = (255, 255, 255)
    gray = (156, 163, 175)
    accent = (99, 102, 241)  # Indigo

    summary = result.summary
    stats = result.stats

    # Header bar
    draw.rectangle([(0, 0), (width, 60)], fill=accent)

    # Title: Character vs Character
    player_char = summary.player_character.name.replace("_", " ").title()
    opponent_char = summary.opponent_character.name.replace("_", " ").title()
    title = f"{player_char} vs {opponent_char}"
    draw.text((20, 15), title, fill=white, font=title_font)

    # Win/Loss indicator
    result_text = _get_result_emoji(summary.player_won)
    result_color = (34, 197, 94) if summary.player_won else (239, 68, 68)
    draw.text((width - 50, 15), result_text, fill=result_color, font=title_font)

    # Stage and duration
    stage_name = summary.stage.name.replace("_", " ").title()
    duration = f"{summary.duration_seconds:.0f}s"
    draw.text((20, 70), f"{stage_name} | {duration}", fill=gray, font=small_font)

    # Stock count
    stocks_text = f"Stocks: {summary.player_stocks_remaining} - {summary.opponent_stocks_remaining}"
    draw.text((width - 150, 70), stocks_text, fill=gray, font=small_font)

    # Stats section
    y_offset = 110

    # L-Cancel Rate
    lc_rate = stats.lcancel.rate
    lc_color = _get_grade_color(lc_rate)
    draw.text((20, y_offset), "L-Cancel Rate", fill=gray, font=stat_font)
    draw.text((200, y_offset), f"{lc_rate:.0f}%", fill=lc_color, font=header_font)
    draw.text(
        (260, y_offset + 3),
        f"({stats.lcancel.successful_lcancels}/{stats.lcancel.total_aerials})",
        fill=gray,
        font=small_font,
    )

    y_offset += 40

    # Tech Rate
    tech_rate = stats.tech.rate
    tech_color = _get_grade_color(tech_rate) if stats.tech.total_tech_situations > 0 else gray
    draw.text((20, y_offset), "Tech Rate", fill=gray, font=stat_font)
    if stats.tech.total_tech_situations > 0:
        draw.text((200, y_offset), f"{tech_rate:.0f}%", fill=tech_color, font=header_font)
        draw.text(
            (260, y_offset + 3),
            f"({stats.tech.successful_techs}/{stats.tech.total_tech_situations})",
            fill=gray,
            font=small_font,
        )
    else:
        draw.text((200, y_offset), "N/A", fill=gray, font=header_font)

    y_offset += 40

    # Punish Stats
    draw.text((20, y_offset), "Avg Damage/Opening", fill=gray, font=stat_font)
    avg_dmg = stats.punish.average_damage_per_opening
    dmg_color = _get_grade_color(min(100, avg_dmg * 2))  # Scale for color
    draw.text((200, y_offset), f"{avg_dmg:.1f}%", fill=dmg_color, font=header_font)

    y_offset += 40

    # Openings per Kill
    draw.text((20, y_offset), "Openings/Kill", fill=gray, font=stat_font)
    opk = stats.punish.openings_per_kill
    opk_color = _get_grade_color(100 - min(100, opk * 20))  # Lower is better
    if opk > 0:
        draw.text((200, y_offset), f"{opk:.1f}", fill=opk_color, font=header_font)
    else:
        draw.text((200, y_offset), "N/A", fill=gray, font=header_font)

    # Right column - Mistakes
    x_right = 350
    y_offset = 110

    draw.text((x_right, y_offset), "Mistakes", fill=white, font=header_font)
    y_offset += 35

    mistake_counts = stats.mistake_counts
    mistake_items = [
        ("Missed L-Cancels", mistake_counts.get("missed_lcancel", 0)),
        ("No/Bad DI", mistake_counts.get("no_di", 0) + mistake_counts.get("bad_di", 0)),
        ("Dropped Combos", mistake_counts.get("dropped_combo", 0)),
        ("Missed Techs", mistake_counts.get("missed_tech", 0)),
    ]

    for label, count in mistake_items:
        if count > 0:
            count_color = (239, 68, 68) if count >= 5 else (249, 115, 22) if count >= 3 else gray
            draw.text((x_right, y_offset), label, fill=gray, font=small_font)
            draw.text((x_right + 150, y_offset), str(count), fill=count_color, font=stat_font)
            y_offset += 25

    # Footer
    draw.rectangle([(0, height - 35), (width, height)], fill=(20, 20, 25))
    draw.text(
        (20, height - 28),
        "Generated by Melee Replay Coach",
        fill=(100, 100, 110),
        font=small_font,
    )

    # Save
    output_path = output_path.with_suffix(".png")
    img.save(output_path, "PNG")
    return output_path


def generate_text_summary(result: AnalysisResult) -> str:
    """Generate a plain text summary suitable for chat apps.

    Args:
        result: Analysis result to summarize

    Returns:
        Plain text summary string
    """
    summary = result.summary
    stats = result.stats

    player_char = summary.player_character.name.replace("_", " ").title()
    opponent_char = summary.opponent_character.name.replace("_", " ").title()
    stage = summary.stage.name.replace("_", " ").title()
    result_str = "WIN" if summary.player_won else "LOSS"
    stocks = f"{summary.player_stocks_remaining}-{summary.opponent_stocks_remaining}"

    lines = [
        f"=== MELEE ANALYSIS ===",
        f"",
        f"{player_char} vs {opponent_char} on {stage}",
        f"Result: {result_str} ({stocks} stocks) | {summary.duration_seconds:.0f}s",
        f"",
        f"--- EXECUTION ---",
        f"L-Cancel: {stats.lcancel.rate:.0f}% ({stats.lcancel.successful_lcancels}/{stats.lcancel.total_aerials})",
    ]

    if stats.tech.total_tech_situations > 0:
        lines.append(
            f"Tech Rate: {stats.tech.rate:.0f}% ({stats.tech.successful_techs}/{stats.tech.total_tech_situations})"
        )

    lines.extend([
        f"",
        f"--- PUNISH GAME ---",
        f"Avg Damage/Opening: {stats.punish.average_damage_per_opening:.1f}%",
        f"Openings: {stats.punish.total_openings} | Kills: {stats.punish.kills}",
    ])

    if stats.punish.openings_per_kill > 0:
        lines.append(f"Openings/Kill: {stats.punish.openings_per_kill:.1f}")

    # Mistakes summary
    mistake_counts = stats.mistake_counts
    total_mistakes = sum(mistake_counts.values())
    if total_mistakes > 0:
        lines.extend([
            f"",
            f"--- MISTAKES ({total_mistakes}) ---",
        ])
        for mtype, count in sorted(mistake_counts.items(), key=lambda x: -x[1]):
            if count > 0:
                label = mtype.replace("_", " ").title()
                lines.append(f"{label}: {count}")

    # Top improvement areas
    if result.insights:
        important = [i for i in result.insights if i.severity.value in ("critical", "important")]
        if important:
            lines.extend([
                f"",
                f"--- KEY INSIGHTS ---",
            ])
            for insight in important[:3]:
                lines.append(f"* {insight.title}")

    lines.append(f"")
    lines.append("Generated by Melee Replay Coach")

    return "\n".join(lines)


def save_shareable_outputs(
    result: AnalysisResult,
    base_path: Path,
) -> dict[str, Path]:
    """Save all shareable output formats.

    Args:
        result: Analysis result
        base_path: Base path (without extension) for output files

    Returns:
        Dictionary mapping format name to file path
    """
    outputs: dict[str, Path] = {}

    # Generate PNG summary card
    try:
        png_path = generate_summary_card(result, base_path)
        outputs["png"] = png_path
    except Exception as e:
        # Log but don't fail if image generation fails
        import logging
        logging.warning(f"Could not generate PNG summary: {e}")

    # Generate plain text summary
    txt_path = base_path.with_suffix(".txt")
    txt_content = generate_text_summary(result)
    txt_path.write_text(txt_content, encoding="utf-8")
    outputs["txt"] = txt_path

    return outputs
