"""CLI entry point for Melee Replay Coach."""

import sys
from datetime import datetime
from pathlib import Path
from typing import Optional

import click
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from mra import __version__
from mra.config import Config, load_config
from mra.parsing import parse_replay
from mra.analysis import (
    AnalysisEngine,
    AnalysisResult,
    Situation,
)
from mra.knowledge.loader import KnowledgeBase
from mra.knowledge.players import PlayerProfileLoader, PlayerProfile
from mra.reporting import generate_markdown_report, export_to_json, format_mistake
from mra.reporting.combo_windows import write_combo_windows
from mra.reporting.shareable import save_shareable_outputs

console = Console()

# Default output directory for analysis reports
DEFAULT_OUTPUT_DIR = Path("analysis_outputs")


def create_output_path(
    result: AnalysisResult,
    output_format: str,
    opponent_name: Optional[str] = None,
    player_tag: Optional[str] = None,
    base_dir: Optional[Path] = None,
) -> Path:
    """Create an organized output path for analysis results.

    Structure:
        analysis_outputs/[player_tag]/YYYY-MM-DD/vs_opponent_stage_HHMMSS/analysis.ext

    If no player_tag:
        analysis_outputs/anonymous/YYYY-MM-DD/player_vs_opponent_stage_HHMMSS/analysis.ext

    Each analysis gets its own folder containing all output files.
    """
    if base_dir is None:
        base_dir = DEFAULT_OUTPUT_DIR

    # Build folder structure
    now = datetime.now()
    date_folder = now.strftime("%Y-%m-%d")
    timestamp = now.strftime("%H%M%S")

    # Get game info for folder name
    summary = result.summary
    player_char = summary.player_character.name if hasattr(summary.player_character, 'name') else str(summary.player_character)
    opp_char = summary.opponent_character.name if hasattr(summary.opponent_character, 'name') else str(summary.opponent_character)
    stage = summary.stage.name if hasattr(summary.stage, 'name') else str(summary.stage)

    # Clean names for filesystem
    player_char = player_char.lower().replace(" ", "_")
    opp_char = opp_char.lower().replace(" ", "_")
    stage = stage.lower().replace(" ", "_").replace("'", "")

    # Include opponent profile name if provided
    if opponent_name:
        opp_part = f"{opp_char}_{opponent_name.lower().replace(' ', '_')}"
    else:
        opp_part = opp_char

    # Build path based on whether player tag is provided
    if player_tag:
        # Player-specific folder: tag/date/vs_opponent_stage_time/
        tag_clean = player_tag.lower().replace(" ", "_").replace("#", "_")
        folder_name = f"vs_{opp_part}_{stage}_{timestamp}"
        output_dir = base_dir / tag_clean / date_folder / folder_name
    else:
        # Anonymous folder: anonymous/date/player_vs_opponent_stage_time/
        folder_name = f"{player_char}_vs_{opp_part}_{stage}_{timestamp}"
        output_dir = base_dir / "anonymous" / date_folder / folder_name

    output_dir.mkdir(parents=True, exist_ok=True)

    # Determine extension and filename
    ext_map = {"json": "json", "markdown": "md", "timestamps": "txt", "summary": "txt"}
    ext = ext_map.get(output_format, "txt")

    # Use simple filename since folder provides context
    filename = f"analysis.{ext}"
    return output_dir / filename


def format_situation_name(situation: Situation) -> str:
    """Format situation enum to readable name."""
    return situation.value.replace("_", " ").title()


def format_character_name(char_id: int) -> str:
    """Format character ID to name."""
    from mra.parsing.types import Character
    try:
        return Character(char_id).name.replace("_", " ").title()
    except ValueError:
        return f"Unknown ({char_id})"


def format_stage_name(stage_id: int) -> str:
    """Format stage ID to name."""
    from mra.parsing.types import Stage
    try:
        return Stage(stage_id).name.replace("_", " ").title()
    except ValueError:
        return f"Unknown ({stage_id})"


def open_output_file(file_path: Path) -> None:
    """Open a file with the system default application."""
    import os
    import platform
    import subprocess

    try:
        if platform.system() == "Windows":
            os.startfile(str(file_path))
        elif platform.system() == "Darwin":  # macOS
            subprocess.run(["open", str(file_path)], check=True)
        else:  # Linux and others
            subprocess.run(["xdg-open", str(file_path)], check=True)
        console.print(f"[blue]Opened:[/blue] {file_path}")
    except Exception as e:
        console.print(f"[yellow]Could not open file automatically:[/yellow] {e}")
        console.print(f"[dim]File location: {file_path.absolute()}[/dim]")


def print_opponent_advice(result: AnalysisResult, profile: PlayerProfile) -> None:
    """Print opponent-specific matchup advice to console."""
    # Get the player's character from the result
    player_char = result.summary.player_character.name if hasattr(result.summary.player_character, 'name') else str(result.summary.player_character)

    # Look up matchup advice
    matchup_advice = profile.matchup_advice.get(player_char.upper())

    console.print()
    console.print(f"[bold magenta]Opponent Profile: {profile.tag}[/bold magenta]")

    if profile.playstyle_description:
        console.print(f"[dim]{profile.playstyle_description}[/dim]")
        console.print()

    if matchup_advice:
        console.print(f"[bold]Matchup Tips vs {profile.tag}:[/bold]")

        # Show key avoid tips (most important)
        if matchup_advice.avoid:
            console.print("[red]Avoid:[/red]")
            for tip in matchup_advice.avoid[:3]:
                console.print(f"  - {tip}")

        # Show neutral tips
        if matchup_advice.neutral_tips:
            console.print("[cyan]Neutral:[/cyan]")
            for tip in matchup_advice.neutral_tips[:3]:
                console.print(f"  - {tip}")

        # Mental notes
        if matchup_advice.mental_notes:
            console.print("[yellow]Mental Game:[/yellow]")
            for note in matchup_advice.mental_notes[:2]:
                console.print(f"  - {note}")
    else:
        # No specific matchup advice, show general tendencies
        if profile.tendencies.neutral:
            console.print("[bold]Opponent Tendencies:[/bold]")
            for tendency in profile.tendencies.neutral[:3]:
                console.print(f"  - {tendency}")

    console.print()


def generate_opponent_advice_markdown(result: AnalysisResult, profile: PlayerProfile) -> str:
    """Generate markdown section for opponent-specific advice."""
    lines = []
    lines.append("")
    lines.append(f"## Opponent Profile: {profile.tag}")
    lines.append("")

    if profile.playstyle_description:
        lines.append(f"*{profile.playstyle_description}*")
        lines.append("")

    if profile.ranking_peak:
        lines.append(f"**Peak Ranking:** {profile.ranking_peak}")
        lines.append("")

    # Get player character
    player_char = result.summary.player_character.name if hasattr(result.summary.player_character, 'name') else str(result.summary.player_character)
    matchup_advice = profile.matchup_advice.get(player_char.upper())

    if matchup_advice:
        lines.append(f"### {player_char.title()} vs {profile.tag} Advice")
        lines.append("")

        if matchup_advice.general:
            for tip in matchup_advice.general:
                lines.append(f"- {tip}")
            lines.append("")

        if matchup_advice.avoid:
            lines.append("**Avoid:**")
            for tip in matchup_advice.avoid:
                lines.append(f"- {tip}")
            lines.append("")

        if matchup_advice.neutral_tips:
            lines.append("**Neutral Tips:**")
            for tip in matchup_advice.neutral_tips:
                lines.append(f"- {tip}")
            lines.append("")

        if matchup_advice.punish_tips:
            lines.append("**Punish Tips:**")
            for tip in matchup_advice.punish_tips:
                lines.append(f"- {tip}")
            lines.append("")

        if matchup_advice.mental_notes:
            lines.append("**Mental Notes:**")
            for note in matchup_advice.mental_notes:
                lines.append(f"- {note}")
            lines.append("")

    # Opponent strengths
    if profile.strengths:
        lines.append(f"### {profile.tag}'s Strengths")
        lines.append("")
        for strength in profile.strengths:
            lines.append(f"- {strength}")
        lines.append("")

    return "\n".join(lines)


def print_analysis_summary(result: AnalysisResult) -> None:
    """Print a formatted analysis summary."""
    summary = result.summary
    stats = result.stats

    # Game header
    header = Text()
    header.append(format_character_name(summary.player_character), style="bold cyan")
    header.append(" vs ")
    header.append(format_character_name(summary.opponent_character), style="bold red")
    header.append(f" on {format_stage_name(summary.stage)}")

    console.print(Panel(header, title="Game Analysis", expand=False))

    # Result
    result_text = "[green]WIN[/green]" if summary.player_won else "[red]LOSS[/red]"
    duration_str = f"{summary.duration_seconds:.1f}s"
    console.print(f"Result: {result_text} | Duration: {duration_str}")
    console.print(
        f"Final stocks: {summary.player_stocks_remaining} - {summary.opponent_stocks_remaining}"
    )
    console.print()

    # Key Stats Table
    stats_table = Table(title="Key Statistics", show_header=True)
    stats_table.add_column("Stat", style="cyan")
    stats_table.add_column("Value", justify="right")

    # L-cancel rate
    lc = stats.lcancel
    if lc.total_aerials > 0:
        lc_color = "green" if lc.rate >= 90 else "yellow" if lc.rate >= 70 else "red"
        stats_table.add_row(
            "L-Cancel Rate",
            f"[{lc_color}]{lc.rate:.1f}%[/{lc_color}] ({lc.successful_lcancels}/{lc.total_aerials})"
        )

    # Tech rate
    tech = stats.tech
    if tech.total_tech_situations > 0:
        tech_color = "green" if tech.rate >= 80 else "yellow" if tech.rate >= 50 else "red"
        stats_table.add_row(
            "Tech Rate",
            f"[{tech_color}]{tech.rate:.1f}%[/{tech_color}] ({tech.successful_techs}/{tech.total_tech_situations})"
        )

    # Punish stats
    punish = stats.punish
    if punish.total_openings > 0:
        stats_table.add_row(
            "Avg Punish Damage",
            f"{punish.average_damage_per_opening:.1f}%"
        )
        if punish.openings_per_kill > 0:
            stats_table.add_row(
                "Openings/Kill",
                f"{punish.openings_per_kill:.1f}"
            )

    console.print(stats_table)
    console.print()

    # Mistakes summary
    if result.mistakes:
        mistake_table = Table(title="Mistakes Detected", show_header=True)
        mistake_table.add_column("Type", style="yellow")
        mistake_table.add_column("Count", justify="right")

        for mtype, count in sorted(stats.mistake_counts.items(), key=lambda x: -x[1]):
            mistake_table.add_row(mtype.value.replace("_", " ").title(), str(count))

        console.print(mistake_table)
        console.print()

    # Top mistakes with details (using template engine)
    high_severity = result.get_mistakes_by_severity(0.4)
    if high_severity:
        console.print("[bold]Top Issues:[/bold]")
        for mistake in high_severity[:5]:
            timestamp = mistake.to_timestamp()
            severity_val = float(mistake.severity)
            formatted = format_mistake(mistake)
            console.print(
                f"  [{severity_val:.1f}] {formatted} @ {timestamp}"
            )
        console.print()

    # Input quality stats
    input_stats = result.stats.input_quality
    if input_stats.di_quality_rates:
        input_table = Table(title="Input Quality", show_header=True)
        input_table.add_column("Metric", style="cyan")
        input_table.add_column("Value", justify="right")

        # DI quality distribution
        for quality, rate in input_stats.di_quality_rates.items():
            if rate > 0:
                color = "green" if quality == "optimal" else "cyan" if quality == "good" else "yellow" if quality == "weak" else "red"
                input_table.add_row(f"DI: {quality.title()}", f"[{color}]{rate:.1f}%[/{color}]")

        if input_stats.total_sdi_inputs > 0:
            input_table.add_row("Total SDI Inputs", str(input_stats.total_sdi_inputs))
            input_table.add_row("Avg SDI/Hitstun", f"{input_stats.avg_sdi_per_hitstun:.1f}")

        if input_stats.dash_dance_instances > 0:
            input_table.add_row("Dash Dances", str(input_stats.dash_dance_instances))

        console.print(input_table)
        console.print()

    # AI divergence analysis
    if result.divergences:
        console.print(f"[bold]AI Divergence Analysis:[/bold] {len(result.divergences)} key moments analyzed")

        # Show top divergences by severity
        sorted_divergences = sorted(result.divergences, key=lambda d: d.severity, reverse=True)
        for div in sorted_divergences[:5]:
            timestamp = div.to_timestamp()
            user_desc = div.user_action if div.user_action else "none"
            ai_desc = div.ai_prediction.describe() if div.ai_prediction else "none"

            console.print(f"  [{div.severity:.2f}] @ {timestamp}: You did '{user_desc}', AI suggested '{ai_desc}'")

        if len(result.divergences) > 5:
            console.print(f"  ... and {len(result.divergences) - 5} more divergences")
        console.print()

    # Contextual insights (actionable feedback)
    if result.insights:
        console.print()
        console.print("[bold magenta]Actionable Insights:[/bold magenta]")
        for insight in result.insights[:8]:  # Top 8 insights
            severity_color = {
                "critical": "red",
                "important": "yellow",
                "minor": "cyan",
                "positive": "green",
            }.get(insight.severity.value, "white")

            console.print(f"  [{severity_color}][{insight.severity.value.upper()}][/{severity_color}] {insight.title}")
            console.print(f"    {insight.description}")
            if insight.actionable_tip:
                console.print(f"    [dim]-> {insight.actionable_tip}[/dim]")
            console.print()

    # Neutral game summary
    if result.neutral:
        neutral = result.neutral
        if neutral.total_neutral_frames > 0:
            console.print("[bold]Neutral Game:[/bold]")
            console.print(f"  Win Rate: {neutral.neutral_win_rate:.1%}")
            console.print(f"  Approach Success: {neutral.approach_success_rate:.1%}")
            if neutral.best_approach_option:
                console.print(f"  Best Approach: {neutral.best_approach_option.value}")
            console.print(f"  Stage Control: {neutral.stage_control.stage_control_percentage:.0f}%")
            console.print()

    # Key frames for review
    if result.key_moments:
        console.print("[bold]Frames to Review:[/bold]")
        frame_strs = []
        # Filter out negative frames and take first 10 valid ones
        valid_frames = [f for f in result.key_moments if f >= 0][:10]
        for frame in valid_frames:
            total_seconds = frame / 60.0
            minutes = int(total_seconds // 60)
            seconds = total_seconds % 60
            frame_strs.append(f"{minutes}:{seconds:05.2f} (frame {frame})")
        console.print("  " + ", ".join(frame_strs))


@click.group()
@click.version_option(version=__version__, prog_name="mrc")
@click.option(
    "--config",
    "-c",
    type=click.Path(exists=True, path_type=Path),
    help="Path to configuration file",
)
@click.option("--verbose", "-v", is_flag=True, help="Enable verbose output")
@click.pass_context
def main(ctx: click.Context, config: Optional[Path], verbose: bool) -> None:
    """Melee Replay Coach - turn replay data into coaching insights."""
    ctx.ensure_object(dict)
    ctx.obj["verbose"] = verbose
    ctx.obj["config"] = load_config(config) if config else Config()


@main.command()
@click.argument("replay", type=click.Path(exists=True, path_type=Path))
@click.option(
    "--character",
    "-char",
    type=str,
    default="fox",
    help="Character being analyzed (default: fox)",
)
@click.option(
    "--matchup",
    "-mu",
    type=str,
    help="Opponent character for matchup-specific analysis",
)
@click.option(
    "--output",
    "-o",
    type=click.Path(path_type=Path),
    help="Output file path (default: stdout)",
)
@click.option(
    "--output-format",
    "-f",
    type=click.Choice(["summary", "json", "markdown", "timestamps"]),
    default="summary",
    help="Output format (default: summary)",
)
@click.option(
    "--knowledge-dir",
    "-k",
    type=click.Path(exists=True, path_type=Path),
    default=None,
    help="Knowledge base directory",
)
@click.option(
    "--focus",
    type=str,
    help="Comma-separated focus areas (e.g., punishes,edgeguards)",
)
@click.option(
    "--ai",
    is_flag=True,
    help="Enable AI divergence analysis (compares your inputs to AI predictions)",
)
@click.option(
    "--opponent-profile",
    "-p",
    type=str,
    default=None,
    help="Known opponent name for matchup-specific advice (e.g., 'hungrybox')",
)
@click.option(
    "--open",
    "open_file",
    is_flag=True,
    help="Open output file after writing",
)
@click.option(
    "--save",
    is_flag=True,
    help="Auto-save to organized output directory",
)
@click.option(
    "--tag",
    "-t",
    type=str,
    default=None,
    help="Your player tag for organizing outputs (e.g., 'Mang0', 'PLUP#123')",
)
@click.option(
    "--calc-enhanced",
    is_flag=True,
    help="Use a calculator backend for precise kill% and DI analysis",
)
@click.option(
    "--calculator-backend",
    type=click.Choice(["browser", "native", "stub"]),
    default=None,
    help="Calculator backend for --calc-enhanced (default: config or browser)",
)
@click.option(
    "--native-pal-version",
    is_flag=True,
    help="Use PAL weights with the experimental native calculator backend",
)
@click.option(
    "--combo-windows-out",
    type=click.Path(path_type=Path),
    help="Write public-safe combo-highlight-window/v1 JSON for non-live video planning",
)
@click.option(
    "--combo-window-limit",
    type=click.IntRange(min=1),
    default=25,
    show_default=True,
    help="Maximum combo windows to write with --combo-windows-out",
)
@click.option(
    "--combo-window-min-damage",
    type=float,
    default=40.0,
    show_default=True,
    help="Minimum combo damage for --combo-windows-out",
)
@click.option(
    "--combo-window-min-hits",
    type=click.IntRange(min=1),
    default=3,
    show_default=True,
    help="Minimum combo hits for --combo-windows-out",
)
@click.option(
    "--include-defensive-combos",
    is_flag=True,
    help="Include defensive combo windows in --combo-windows-out",
)
@click.pass_context
def analyze(
    ctx: click.Context,
    replay: Path,
    character: str,
    matchup: Optional[str],
    output: Optional[Path],
    output_format: str,
    knowledge_dir: Optional[Path],
    focus: Optional[str],
    ai: bool,
    opponent_profile: Optional[str],
    open_file: bool,
    save: bool,
    tag: Optional[str],
    calc_enhanced: bool,
    calculator_backend: Optional[str],
    native_pal_version: bool,
    combo_windows_out: Optional[Path],
    combo_window_limit: int,
    combo_window_min_damage: float,
    combo_window_min_hits: int,
    include_defensive_combos: bool,
) -> None:
    """Analyze a .slp replay file and generate coaching feedback."""
    verbose = ctx.obj["verbose"]
    config = ctx.obj["config"]

    if verbose:
        console.print(f"[blue]Analyzing:[/blue] {replay}")
        console.print(f"[blue]Character:[/blue] {character}")
        if matchup:
            console.print(f"[blue]Matchup:[/blue] vs {matchup}")

    selected_calculator_backend = calculator_backend or config.calculator.backend
    selected_native_pal = native_pal_version or config.calculator.native_pal_version

    # Parse replay
    try:
        game_data = parse_replay(replay)
    except Exception as e:
        console.print(f"[red]Error parsing replay:[/red] {e}")
        sys.exit(1)

    # Load knowledge base if available
    kb = None
    kb_path = knowledge_dir or config.knowledge_dir
    if kb_path and kb_path.exists():
        try:
            kb = KnowledgeBase(kb_path)
            kb.load_all()
            if verbose:
                console.print(f"[blue]Loaded knowledge base from:[/blue] {kb_path}")
        except Exception as e:
            if verbose:
                console.print(f"[yellow]Warning: Could not load knowledge base:[/yellow] {e}")

    # Run analysis
    try:
        engine = AnalysisEngine(
            knowledge_base=kb,
            enable_ai_analysis=ai,
            calculator_enhanced=calc_enhanced,
            calculator_backend=selected_calculator_backend,
            native_pal_version=selected_native_pal,
        )
        result = engine.analyze(game_data)
    except Exception as e:
        console.print(f"[red]Error during analysis:[/red] {e}")
        if verbose:
            import traceback
            traceback.print_exc()
        sys.exit(1)

    # Load opponent profile if provided (optional enhancement)
    profile: Optional[PlayerProfile] = None
    if opponent_profile:
        try:
            # Pass kb_path only if it exists, otherwise let loader auto-detect
            profile_kb_path = kb_path if (kb_path and kb_path.exists()) else None
            loader = PlayerProfileLoader(profile_kb_path)
            profile = loader.get_profile(opponent_profile)
            if profile:
                if verbose:
                    console.print(f"[blue]Loaded opponent profile:[/blue] {profile.tag}")
            else:
                console.print(f"[yellow]Warning: No profile found for '{opponent_profile}'[/yellow]")
        except Exception as e:
            if verbose:
                console.print(f"[yellow]Warning: Could not load opponent profile:[/yellow] {e}")

    # Determine output path
    final_output: Optional[Path] = output
    if save and not output:
        # Auto-generate organized output path
        final_output = create_output_path(
            result,
            output_format,
            opponent_name=profile.tag if profile else None,
            player_tag=tag,
        )

    # Output results
    output_content = None

    if output_format == "summary":
        print_analysis_summary(result)
        # Add opponent-specific advice if profile loaded
        if profile:
            print_opponent_advice(result, profile)
        # For summary format with save, capture as text
        if save and not output:
            # Can't easily capture rich console output, so generate markdown instead
            output_content = generate_markdown_report(result)
            if profile:
                output_content += generate_opponent_advice_markdown(result, profile)
            # Update extension to .md
            if final_output:
                final_output = final_output.with_suffix(".md")
    elif output_format == "json":
        output_content = export_to_json(result, pretty=True)
        if not final_output:
            console.print(output_content)
    elif output_format == "timestamps":
        lines = []
        for frame in result.key_moments:
            if frame >= 0:  # Filter negative frames
                total_seconds = frame / 60.0
                minutes = int(total_seconds // 60)
                seconds = total_seconds % 60
                lines.append(f"{minutes}:{seconds:05.2f}")
        output_content = "\n".join(lines)
        if not final_output:
            for line in lines:
                console.print(line)
    elif output_format == "markdown":
        output_content = generate_markdown_report(result)
        # Append opponent advice to markdown if profile loaded
        if profile:
            output_content += generate_opponent_advice_markdown(result, profile)
        if not final_output:
            console.print(output_content)

    # Write to file if output path specified (explicit or auto-generated)
    if final_output and output_content:
        # Ensure parent directory exists
        final_output.parent.mkdir(parents=True, exist_ok=True)
        final_output.write_text(output_content, encoding="utf-8")
        console.print()

        # Show folder path for organized output
        output_folder = final_output.parent
        console.print(f"[green]Analysis saved to folder:[/green] {output_folder.absolute()}")
        console.print(f"  [dim]Main file:[/dim] {final_output.name}")

        # Generate shareable companion files (PNG + TXT for chat apps)
        try:
            # Use "summary" as base name for shareable files
            shareable_base = output_folder / "summary"
            shareable_files = save_shareable_outputs(result, shareable_base)
            if shareable_files:
                console.print()
                console.print("[blue]Shareable files (for Slack/Discord/iMessage):[/blue]")
                for fmt, path in shareable_files.items():
                    console.print(f"  [dim]{fmt.upper()}:[/dim] {path.name}")
        except Exception as e:
            if verbose:
                console.print(f"[yellow]Could not generate shareable files:[/yellow] {e}")

        # Ask to open or auto-open
        if open_file:
            open_output_file(final_output)
        else:
            # Prompt user
            if click.confirm("Would you like to open the output file?", default=True):
                open_output_file(final_output)

    if combo_windows_out:
        payload = write_combo_windows(
            result,
            combo_windows_out,
            max_windows=combo_window_limit,
            min_damage=combo_window_min_damage,
            min_hits=combo_window_min_hits,
            include_defense=include_defensive_combos,
        )
        console.print()
        console.print(
            "[green]Combo windows saved:[/green] "
            f"{combo_windows_out.absolute()} "
            f"({payload['summary']['windowCount']} windows)"
        )


@main.command()
@click.option(
    "--knowledge-dir",
    "-k",
    type=click.Path(path_type=Path),
    help="Knowledge base directory to initialize",
)
@click.option(
    "--force",
    "-f",
    is_flag=True,
    help="Overwrite existing files",
)
def init(knowledge_dir: Optional[Path], force: bool) -> None:
    """Initialize knowledge base with template files."""
    import shutil

    target = knowledge_dir or Path("knowledge")

    if target.exists() and not force:
        console.print(f"[yellow]Directory already exists:[/yellow] {target}")
        console.print("[dim]Use --force to overwrite[/dim]")
        return

    # Find the bundled knowledge base
    package_knowledge = Path(__file__).parent.parent / "knowledge"

    if not package_knowledge.exists():
        console.print("[red]Error: Could not find bundled knowledge base[/red]")
        console.print(f"[dim]Expected at: {package_knowledge}[/dim]")
        sys.exit(1)

    console.print(f"[blue]Initializing knowledge base at:[/blue] {target}")

    try:
        # Copy the entire knowledge directory
        if target.exists():
            shutil.rmtree(target)
        shutil.copytree(package_knowledge, target)

        # List what was copied
        copied_files = list(target.rglob("*.yaml"))
        console.print(f"[green]Copied {len(copied_files)} template files:[/green]")
        for f in copied_files:
            rel_path = f.relative_to(target)
            console.print(f"  - {rel_path}")

        console.print("\n[green]Knowledge base initialized successfully![/green]")
        console.print("[dim]Edit these files to customize analysis behavior[/dim]")

    except Exception as e:
        console.print(f"[red]Error initializing knowledge base:[/red] {e}")
        sys.exit(1)


@main.command()
@click.option(
    "--knowledge-dir",
    "-k",
    type=click.Path(exists=True, path_type=Path),
    default=Path("knowledge"),
    help="Knowledge base directory to validate",
)
def validate(knowledge_dir: Path) -> None:
    """Validate knowledge base YAML files."""
    console.print(f"[blue]Validating knowledge base:[/blue] {knowledge_dir}")

    try:
        kb = KnowledgeBase(knowledge_dir)
        errors = kb.validate()

        if errors:
            console.print("[red]Validation failed:[/red]")
            for error in errors:
                console.print(f"  - {error}")
            sys.exit(1)
        else:
            kb.load_all()
            console.print("[green]Validation passed[/green]")

            # Show what was loaded
            if kb.get_situations():
                console.print("  - Loaded situation taxonomy")
            for name in kb.get_all_mistakes().keys():
                console.print(f"  - Loaded mistakes: {name}")

    except Exception as e:
        console.print(f"[red]Validation error:[/red] {e}")
        sys.exit(1)


@main.command()
def gui() -> None:
    """Launch the Streamlit GUI."""
    import subprocess
    import sys
    from pathlib import Path

    # Get path to app.py
    gui_app = Path(__file__).parent / "gui" / "app.py"

    if not gui_app.exists():
        console.print("[red]GUI app not found. Please ensure mra/gui/app.py exists.[/red]")
        sys.exit(1)

    console.print("[blue]Launching Melee Replay Coach GUI...[/blue]")
    console.print("[dim]Press Ctrl+C to stop the server[/dim]")

    try:
        subprocess.run(
            [sys.executable, "-m", "streamlit", "run", str(gui_app)],
            check=True,
        )
    except KeyboardInterrupt:
        console.print("\n[yellow]GUI server stopped.[/yellow]")
    except subprocess.CalledProcessError as e:
        console.print(f"[red]Failed to launch GUI: {e}[/red]")
        console.print("[yellow]Make sure streamlit is installed: pip install streamlit[/yellow]")
        sys.exit(1)


@main.command("test-detector")
@click.argument("detector_name")
@click.option("--replay", "-r", type=click.Path(exists=True, path_type=Path), required=True)
@click.option(
    "--knowledge-dir",
    "-k",
    type=click.Path(exists=True, path_type=Path),
    default=None,
    help="Knowledge base directory",
)
def test_detector(detector_name: str, replay: Path, knowledge_dir: Optional[Path]) -> None:
    """Test a specific detector against a replay file."""
    from mra.analysis import create_default_registry, FrameAnalyzer
    from mra.analysis.situations import SituationClassifier
    from mra.parsing.stages import STAGE_GEOMETRY

    console.print(f"[blue]Testing detector:[/blue] {detector_name}")
    console.print(f"[blue]Replay:[/blue] {replay}")

    # Parse replay
    try:
        game_data = parse_replay(replay)
    except Exception as e:
        console.print(f"[red]Error parsing replay:[/red] {e}")
        sys.exit(1)

    # Get detector
    registry = create_default_registry()
    detector = registry.get(detector_name)

    if not detector:
        console.print(f"[red]Unknown detector:[/red] {detector_name}")
        console.print("Available detectors:")
        for d in registry.get_all():
            console.print(f"  - {d.name}: {d.description}")
        sys.exit(1)

    # Run analysis
    stage_geo = STAGE_GEOMETRY.get(game_data.metadata.stage)
    analyzer = FrameAnalyzer(game_data)
    analyzer.analyze()

    classifier = SituationClassifier(stage_geo)
    situations = classifier.classify_game(game_data)

    # Load character data if available
    character_data = None
    if knowledge_dir:
        try:
            kb = KnowledgeBase(knowledge_dir)
            kb.load_all()
            char_config = kb.get_character("fox")
            if char_config:
                character_data = char_config.model_dump()
        except Exception:
            pass

    # Run detector
    mistakes = detector.detect(game_data, analyzer, situations, character_data)

    console.print(f"\n[bold]Detected {len(mistakes)} instances:[/bold]")
    for mistake in mistakes[:20]:  # Show first 20
        console.print(
            f"  Frame {mistake.frame} ({mistake.to_timestamp()}): "
            f"{mistake.description} [severity: {mistake.severity:.1f}]"
        )

    if len(mistakes) > 20:
        console.print(f"  ... and {len(mistakes) - 20} more")


# =============================================================================
# Calculator Command Group
# =============================================================================


@main.group()
def calc():
    """Calculator tools for knockback and kill percent lookups.

    Browser-backed lookups require: playwright install chromium
    """
    pass


@calc.command()
@click.option(
    "--backend",
    type=click.Choice(["browser", "native", "stub"]),
    default="browser",
    help="Backend to check (default: browser)",
)
@click.option(
    "--native-pal-version",
    is_flag=True,
    help="Use PAL weights when checking the native backend",
)
def status(backend: str, native_pal_version: bool):
    """Check if calculator module is available."""
    from mra.calculator import BrowserCalculator, NativeCalculator, StubCalculator, create_calculator_backend

    calculator = create_calculator_backend(backend, pal_version=native_pal_version)
    if calculator.is_available():
        console.print(f"[green][OK] {backend} calculator backend is initialized[/green]")
        return

    if isinstance(calculator, NativeCalculator):
        console.print("[green][OK] Native calculator backend is available[/green]")
        return
    if isinstance(calculator, StubCalculator):
        console.print("[yellow][OK] Stub calculator backend selected; enhancement is disabled[/yellow]")
        return

    browser = BrowserCalculator()
    if browser.can_be_used():
        console.print("[green][OK] Browser calculator dependencies are installed[/green]")
        console.print("[dim]Browser starts lazily when calculator-enhanced analysis runs.[/dim]")
        return

    console.print("[red][X] Browser calculator dependencies are not available[/red]")
    console.print("  Install browser support with: playwright install chromium")


@calc.command()
@click.option(
    "--characters",
    "-c",
    type=str,
    default=None,
    help="Comma-separated list of characters (default: top tiers)",
)
@click.option(
    "--stages",
    "-s",
    type=str,
    default=None,
    help="Comma-separated list of stages (default: tournament legal)",
)
@click.option(
    "--output-dir",
    "-o",
    type=click.Path(path_type=Path),
    default=None,
    help="Output directory for matchup data (default: .mra/matchup_data)",
)
@click.option(
    "--matchup",
    "-m",
    type=str,
    default=None,
    help="Generate single matchup (format: player_vs_opponent, e.g., fox_vs_marth)",
)
def warmup(
    characters: Optional[str],
    stages: Optional[str],
    output_dir: Optional[Path],
    matchup: Optional[str],
) -> None:
    """Pre-generate matchup database for instant analysis.

    Generates kill percents, DI recommendations, and CC breakpoints for
    all specified character combinations on all stages.

    \b
    Examples:
        mrc calc warmup                           # All top tier matchups
        mrc calc warmup -c fox,falco -s bf,fd     # Specific chars/stages
        mrc calc warmup -m fox_vs_marth           # Single matchup only
    """
    import asyncio
    from mra.calculator import BrowserCalculator
    from mra.calculator.models import Character, Stage
    from mra.calculator.matchup_db import (
        MatchupDatabaseGenerator,
        generate_all_matchups,
        DEFAULT_STAGES,
    )
    from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn

    # Parse characters
    char_list: Optional[list[str]] = None
    if characters:
        char_list = [c.strip().lower() for c in characters.split(",")]
        # Validate
        for c in char_list:
            try:
                Character(c)
            except ValueError:
                console.print(f"[red]Unknown character:[/red] {c}")
                console.print("[dim]Valid: fox, falco, marth, sheik, falcon, puff, peach, icies[/dim]")
                return

    # Parse stages
    stage_list: Optional[list[Stage]] = None
    if stages:
        stage_aliases = {
            "bf": "battlefield",
            "fd": "final_destination",
            "ys": "yoshis_story",
            "dl": "dreamland",
            "fod": "fountain_of_dreams",
            "ps": "pokemon_stadium",
        }
        stage_list = []
        for s in stages.split(","):
            s = s.strip().lower()
            s = stage_aliases.get(s, s)
            try:
                stage_list.append(Stage(s))
            except ValueError:
                console.print(f"[red]Unknown stage:[/red] {s}")
                console.print("[dim]Valid: battlefield, final_destination, yoshis_story, dreamland, fountain_of_dreams, pokemon_stadium[/dim]")
                return

    # Single matchup mode
    if matchup:
        parts = matchup.lower().split("_vs_")
        if len(parts) != 2:
            console.print("[red]Invalid matchup format. Use: player_vs_opponent[/red]")
            return

        try:
            player = Character(parts[0])
            opponent = Character(parts[1])
        except ValueError as e:
            console.print(f"[red]Unknown character in matchup:[/red] {e}")
            return

        console.print(f"[blue]Generating matchup:[/blue] {player.value} vs {opponent.value}")

        async def generate_single():
            async with BrowserCalculator() as calc:
                generator = MatchupDatabaseGenerator(calc, output_dir)
                stages_to_use = stage_list or DEFAULT_STAGES

                with Progress(
                    SpinnerColumn(),
                    TextColumn("[progress.description]{task.description}"),
                    BarColumn(),
                    console=console,
                ) as progress:
                    task = progress.add_task("Generating...", total=len(stages_to_use))

                    for stage in stages_to_use:
                        progress.update(task, description=f"Stage: {stage.value}")
                        data = await generator.generate_matchup(player, opponent, stage)
                        generator.save_matchup(data)
                        progress.advance(task)

                return len(stages_to_use)

        try:
            count = asyncio.run(generate_single())
            console.print(f"[green]Generated {count} matchup files[/green]")
        except Exception as e:
            console.print(f"[red]Error generating matchup:[/red] {e}")
            return

    else:
        # Full warmup
        if char_list is None:
            char_list = ["fox", "falco", "marth", "sheik", "falcon", "puff", "peach"]

        total_matchups = len(char_list) * len(char_list) * len(stage_list or DEFAULT_STAGES)
        console.print(f"[blue]Generating matchup database:[/blue]")
        console.print(f"  Characters: {', '.join(char_list)}")
        console.print(f"  Stages: {len(stage_list or DEFAULT_STAGES)}")
        console.print(f"  Total matchups: {total_matchups}")
        console.print()

        if not click.confirm("This may take a while. Continue?", default=True):
            return

        async def generate_all():
            async with BrowserCalculator() as calc:
                with Progress(
                    SpinnerColumn(),
                    TextColumn("[progress.description]{task.description}"),
                    BarColumn(),
                    TextColumn("[progress.percentage]{task.completed}/{task.total}"),
                    console=console,
                ) as progress:
                    task = progress.add_task("Warming up...", total=total_matchups)
                    count = 0

                    generator = MatchupDatabaseGenerator(calc, output_dir)
                    stages_to_use = stage_list or DEFAULT_STAGES

                    for player_name in char_list:
                        for opponent_name in char_list:
                            for stage in stages_to_use:
                                try:
                                    player = Character(player_name)
                                    opponent = Character(opponent_name)
                                    progress.update(
                                        task,
                                        description=f"{player.value} vs {opponent.value} on {stage.value}"
                                    )

                                    data = await generator.generate_matchup(player, opponent, stage)
                                    generator.save_matchup(data)
                                    count += 1
                                except Exception as e:
                                    console.print(f"[yellow]Warning:[/yellow] {e}")

                                progress.advance(task)

                    return count

        try:
            count = asyncio.run(generate_all())
            console.print(f"\n[green]Successfully generated {count} matchup files![/green]")
            console.print(f"[dim]Data saved to: {output_dir or '.mra/matchup_data'}[/dim]")
        except Exception as e:
            console.print(f"[red]Error during warmup:[/red] {e}")


@calc.command()
@click.option(
    "--data-dir",
    "-d",
    type=click.Path(exists=True, path_type=Path),
    default=None,
    help="Matchup data directory (default: .mra/matchup_data)",
)
def list_matchups(data_dir: Optional[Path]) -> None:
    """List available pre-computed matchups."""
    from mra.calculator.matchup_db import MatchupDatabase

    db = MatchupDatabase(data_dir)
    matchups = db.list_available_matchups()

    if not matchups:
        console.print("[dim]No pre-computed matchups found[/dim]")
        console.print("[dim]Run 'mrc calc warmup' to generate matchup data[/dim]")
        return

    console.print(f"[bold]Available Matchups:[/bold] {len(matchups)}")

    # Group by player character
    by_player: dict[str, list[tuple[str, str]]] = {}
    for player, opponent, stage in matchups:
        if player not in by_player:
            by_player[player] = []
        by_player[player].append((opponent, stage))

    for player in sorted(by_player.keys()):
        opponents = by_player[player]
        unique_opponents = set(o for o, _ in opponents)
        stages = set(s for _, s in opponents)
        console.print(f"  [cyan]{player}[/cyan]: vs {len(unique_opponents)} chars × {len(stages)} stages")


# =============================================================================
# Scouting Command
# =============================================================================


@main.command()
@click.argument("player_char", type=str)
@click.argument("opponent_char", type=str)
@click.argument("stage", type=str, default="battlefield")
@click.option("--refresh", is_flag=True, help="Force regeneration even if cached")
@click.option("--output", "-o", type=click.Path(path_type=Path), help="Save report to file")
@click.option("--format", "-f", "output_format", type=click.Choice(["table", "markdown", "json"]),
              default="table", help="Output format")
def scout(
    player_char: str,
    opponent_char: str,
    stage: str,
    refresh: bool,
    output: Optional[Path],
    output_format: str,
) -> None:
    """Generate matchup scouting report with kill percent data.

    Uses the iKneeData calculator to find kill percents for all relevant moves.

    \b
    Examples:
        mrc scout fox marth battlefield
        mrc scout falcon sheik yoshis_story --format markdown
        mrc scout falco fox fd -o report.md

    \b
    Common stage names:
        battlefield, fd (final_destination), yoshis_story,
        dreamland, fountain, pokemon_stadium
    """
    from mra.calculator import get_calculator
    from mra.calculator.models import Character, Stage
    from mra.scouting import ScoutingReportGenerator
    from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn

    # Normalize inputs
    player_char = player_char.lower().replace("-", "_").replace(" ", "_")
    opponent_char = opponent_char.lower().replace("-", "_").replace(" ", "_")
    stage = stage.lower().replace("-", "_").replace(" ", "_")

    # Handle common abbreviations
    stage_aliases = {
        "bf": "battlefield",
        "fd": "final_destination",
        "ys": "yoshis_story",
        "dl": "dreamland",
        "fod": "fountain_of_dreams",
        "ps": "pokemon_stadium",
    }
    stage = stage_aliases.get(stage, stage)

    # Parse enums
    try:
        player = Character(player_char)
    except ValueError:
        console.print(f"[red]Unknown character:[/red] {player_char}")
        console.print("[dim]Valid characters: fox, falco, marth, sheik, falcon, puff, peach, icies[/dim]")
        return

    try:
        opponent = Character(opponent_char)
    except ValueError:
        console.print(f"[red]Unknown character:[/red] {opponent_char}")
        console.print("[dim]Valid characters: fox, falco, marth, sheik, falcon, puff, peach, icies[/dim]")
        return

    try:
        stage_enum = Stage(stage)
    except ValueError:
        console.print(f"[red]Unknown stage:[/red] {stage}")
        console.print("[dim]Valid stages: battlefield, final_destination, yoshis_story, dreamland, fountain_of_dreams, pokemon_stadium[/dim]")
        return

    # Check calculator availability
    calculator = get_calculator()
    if not calculator.is_available():
        console.print("[yellow]Warning: Calculator not available. Report will be empty.[/yellow]")
        console.print("[dim]Install browser support with: playwright install chromium[/dim]")

    # Generate report with progress bar
    generator = ScoutingReportGenerator(calculator=calculator)

    # Check if cached
    if not refresh and generator.is_cached(player, opponent, stage_enum):
        console.print("[dim]Loading from cache...[/dim]")
        report = generator.cache.get(player, opponent, stage_enum)
    else:
        console.print(
            f"[blue]Generating scouting report:[/blue] "
            f"{player.value.upper()} vs {opponent.value.upper()} on {stage_enum.value.replace('_', ' ').title()}"
        )

        if calculator.is_available():
            # Show progress
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                BarColumn(),
                TextColumn("[progress.percentage]{task.completed}/{task.total}"),
                console=console,
            ) as progress:
                task = progress.add_task("Calculating...", total=12)  # Approximate

                def update_progress(current: int, total: int, desc: str) -> None:
                    progress.update(task, completed=current, total=total, description=desc)

                report = generator.generate_sync(
                    player, opponent, stage_enum,
                    force_refresh=refresh,
                    progress_callback=update_progress,
                )
        else:
            report = generator.generate_sync(player, opponent, stage_enum, force_refresh=refresh)

    if not report:
        console.print("[red]Failed to generate report[/red]")
        return

    # Output based on format
    if output_format == "json":
        import json
        content = json.dumps(report.to_dict(), indent=2)
        if output:
            output.write_text(content, encoding="utf-8")
            console.print(f"[green]Report saved:[/green] {output}")
        else:
            console.print(content)

    elif output_format == "markdown":
        content = report.to_markdown()
        if output:
            output.write_text(content, encoding="utf-8")
            console.print(f"[green]Report saved:[/green] {output}")
        else:
            console.print(content)

    else:  # table format
        # Header
        console.print()
        console.print(Panel(
            f"[bold]{player.value.upper()}[/bold] vs [bold]{opponent.value.upper()}[/bold] "
            f"on [cyan]{stage_enum.value.replace('_', ' ').title()}[/cyan]",
            title="Scouting Report",
        ))

        if not report.calculator_verified:
            console.print("[yellow]Note: Calculator unavailable, no kill data[/yellow]")
            return

        # Your kill options
        if report.kill_moves:
            kill_table = Table(title="Your Kill Options", show_header=True)
            kill_table.add_column("Move", style="cyan")
            kill_table.add_column("Kills (No DI)", justify="right")
            kill_table.add_column("Kills (Optimal DI)", justify="right")
            kill_table.add_column("DI Saves", justify="right", style="green")

            for k in report.kill_moves:
                kill_table.add_row(
                    k.move,
                    f"{k.kill_percent_no_di}%",
                    f"{k.kill_percent_optimal_di}%",
                    f"{k.di_effectiveness}%",
                )

            console.print(kill_table)
        else:
            console.print("[dim]No kill move data[/dim]")

        # Their kill options
        if report.opponent_kill_moves:
            threat_table = Table(title="Their Kill Options (Respect These)", show_header=True)
            threat_table.add_column("Move", style="red")
            threat_table.add_column("Kills You (No DI)", justify="right")
            threat_table.add_column("Kills You (Optimal DI)", justify="right")
            threat_table.add_column("Priority", justify="center")

            for k in report.opponent_kill_moves:
                if k.kill_percent_no_di < 80:
                    priority = "[red]HIGH[/red]"
                elif k.kill_percent_no_di < 120:
                    priority = "[yellow]MEDIUM[/yellow]"
                else:
                    priority = "[dim]LOW[/dim]"

                threat_table.add_row(
                    k.move,
                    f"{k.kill_percent_no_di}%",
                    f"{k.kill_percent_optimal_di}%",
                    priority,
                )

            console.print(threat_table)

        # Key thresholds summary
        console.print()
        console.print("[bold]Key Thresholds:[/bold]")
        console.print(f"  [green]●[/green] Your earliest kill: [bold]{report.your_earliest_kill}%[/bold]")
        console.print(f"  [green]●[/green] Your guaranteed kill: [bold]{report.your_guaranteed_kill}%[/bold]")
        console.print(f"  [yellow]●[/yellow] Danger zone: [bold]{report.danger_percent}%[/bold] (opponent can kill)")
        console.print(f"  [red]●[/red] Critical: [bold]{report.critical_percent}%[/bold] (you die even with DI)")

        # Cache info
        console.print()
        console.print(f"[dim]Generated: {report.generated_at.strftime('%Y-%m-%d %H:%M')}[/dim]")

        if output:
            content = report.to_markdown()
            output.write_text(content, encoding="utf-8")
            console.print(f"[green]Report saved:[/green] {output}")


# =============================================================================
# Session/Profile Command Group
# =============================================================================


@main.group()
def session():
    """Multi-game session tracking and player profile management.

    Track patterns, mental state, and skill progression across games.
    """
    pass


@session.command("analyze")
@click.argument("replays", nargs=-1, type=click.Path(exists=True, path_type=Path))
@click.option("--tag", "-t", type=str, help="Player tag for profile lookup/creation")
@click.option("--code", "-c", type=str, help="Slippi connect code (e.g., MANG#0)")
@click.option("--save", is_flag=True, help="Save session to player profile")
@click.option("--output", "-o", type=click.Path(path_type=Path), help="Output file for session report")
@click.pass_context
def session_analyze(
    ctx: click.Context,
    replays: tuple[Path, ...],
    tag: Optional[str],
    code: Optional[str],
    save: bool,
    output: Optional[Path],
) -> None:
    """Analyze multiple replays as a session.

    Tracks patterns, mental state shifts, and adaptation across games.
    """
    from mra.tracking import (
        get_or_create_profile,
        record_session,
        get_average_mental_state,
    )

    if not replays:
        console.print("[red]Error: No replay files provided[/red]")
        console.print("[dim]Usage: mrc session analyze game1.slp game2.slp game3.slp[/dim]")
        return

    console.print(f"[blue]Analyzing session:[/blue] {len(replays)} games")

    # Parse and analyze each replay
    results: list[AnalysisResult] = []
    for replay_path in replays:
        try:
            game_data = parse_replay(replay_path)
            engine = AnalysisEngine()
            result = engine.analyze(game_data)
            results.append(result)
            console.print(f"  [green][OK][/green] {replay_path.name}")
        except Exception as e:
            console.print(f"  [red][X][/red] {replay_path.name}: {e}")

    if not results:
        console.print("[red]No games could be analyzed[/red]")
        return

    # Get or create profile
    profile = get_or_create_profile(connect_code=code, tag=tag)
    console.print(f"\n[bold]Profile:[/bold] {profile.tag}")

    # Record session
    session_summary = record_session(profile, results)

    # Display session summary
    console.print()
    console.print(Panel(f"Session: {session_summary.session_id}", title="Session Summary"))

    # Win/loss
    wins = session_summary.wins
    losses = session_summary.losses
    wr = session_summary.win_rate
    wr_color = "green" if wr >= 0.6 else "yellow" if wr >= 0.4 else "red"
    console.print(f"[bold]Record:[/bold] {wins}W - {losses}L ([{wr_color}]{wr:.0%}[/{wr_color}])")

    # Games breakdown
    games_table = Table(title="Games", show_header=True)
    games_table.add_column("#", style="dim")
    games_table.add_column("Matchup")
    games_table.add_column("Result")
    games_table.add_column("L-Cancel")
    games_table.add_column("Punish Dmg")

    for i, game in enumerate(session_summary.games, 1):
        char = game.player_character.name if game.player_character else "?"
        opp = game.opponent_character.name if game.opponent_character else "?"
        result = "[green]W[/green]" if game.won else "[red]L[/red]"
        lc = f"{game.lcancel_rate:.0f}%"
        punish = f"{game.avg_punish_damage:.0f}%"
        games_table.add_row(str(i), f"{char} vs {opp}", result, lc, punish)

    console.print(games_table)

    # Matchups played
    if session_summary.matchups_played:
        console.print("\n[bold]Matchups:[/bold]")
        for matchup, count in session_summary.matchups_played.items():
            console.print(f"  vs {matchup}: {count} games")

    # Adaptation score
    console.print(f"\n[bold]Adaptation Score:[/bold] {session_summary.adaptation_score:.0%}")

    # Mental state timeline summary
    if session_summary.mental_state_timeline:
        avg_state = get_average_mental_state(session_summary.mental_state_timeline)
        state_color = {
            "focused": "green",
            "autopilot": "yellow",
            "tilted": "red",
            "panicking": "red",
            "defeated": "red",
        }.get(avg_state.value, "white")
        console.print(f"[bold]Average Mental State:[/bold] [{state_color}]{avg_state.value.upper()}[/{state_color}]")

    # Save notification
    if save:
        console.print(f"\n[green]Session saved to profile:[/green] {profile.tag}")

    # Output to file
    if output:
        output.parent.mkdir(parents=True, exist_ok=True)
        # Generate session report
        report_lines = [
            f"# Session Report: {session_summary.session_id}",
            f"Date: {session_summary.date.strftime('%Y-%m-%d %H:%M')}",
            f"Player: {profile.tag}",
            "",
            "## Summary",
            f"- Games: {session_summary.total_games}",
            f"- Record: {wins}W - {losses}L ({wr:.0%})",
            f"- Duration: {session_summary.session_duration_minutes} minutes",
            f"- Adaptation Score: {session_summary.adaptation_score:.0%}",
            "",
            "## Games",
        ]
        for i, game in enumerate(session_summary.games, 1):
            char = game.player_character.name if game.player_character else "?"
            opp = game.opponent_character.name if game.opponent_character else "?"
            result = "Win" if game.won else "Loss"
            report_lines.append(f"{i}. {char} vs {opp}: {result} (L-cancel: {game.lcancel_rate:.0f}%)")

        output.write_text("\n".join(report_lines), encoding="utf-8")
        console.print(f"\n[green]Report saved:[/green] {output}")


@session.command("profile")
@click.option("--tag", "-t", type=str, help="Player tag to look up")
@click.option("--code", "-c", type=str, help="Slippi connect code")
@click.option("--list", "list_all", is_flag=True, help="List all profiles")
def session_profile(tag: Optional[str], code: Optional[str], list_all: bool) -> None:
    """View or list player profiles."""
    from mra.tracking import get_storage

    storage = get_storage()

    if list_all:
        profiles = storage.list_profiles()
        if not profiles:
            console.print("[dim]No profiles found[/dim]")
            return

        table = Table(title="Player Profiles", show_header=True)
        table.add_column("Tag", style="cyan")
        table.add_column("Connect Codes")
        table.add_column("Games")
        table.add_column("Main")
        table.add_column("Last Updated")

        for p in profiles:
            codes = ", ".join(p.connect_codes[:2]) if p.connect_codes else "-"
            main = p.main_character.name if p.main_character else "-"
            updated = p.last_updated.strftime("%Y-%m-%d") if p.last_updated else "-"
            table.add_row(p.tag, codes, str(p.total_games_analyzed), main, updated)

        console.print(table)
        return

    if not tag and not code:
        console.print("[yellow]Specify --tag or --code to view a profile, or --list to see all[/yellow]")
        return

    # Look up profile
    profile = None
    if code:
        profile = storage.load_profile_by_connect_code(code)
    if not profile and tag:
        profile = storage.load_profile_by_tag(tag)

    if not profile:
        console.print(f"[yellow]Profile not found for {tag or code}[/yellow]")
        return

    # Display profile
    console.print(Panel(profile.tag, title="Player Profile"))
    console.print(f"[bold]ID:[/bold] {profile.profile_id[:8]}")
    console.print(f"[bold]Connect Codes:[/bold] {', '.join(profile.connect_codes) or 'None'}")
    console.print(f"[bold]Main:[/bold] {profile.main_character.name if profile.main_character else 'Unknown'}")
    if profile.secondary_characters:
        secs = [c.name for c in profile.secondary_characters]
        console.print(f"[bold]Secondaries:[/bold] {', '.join(secs)}")
    console.print(f"[bold]Games Analyzed:[/bold] {profile.total_games_analyzed}")
    console.print(f"[bold]Sessions:[/bold] {len(profile.sessions)}")

    # Recent sessions
    recent = profile.get_recent_sessions(5)
    if recent:
        console.print("\n[bold]Recent Sessions:[/bold]")
        for s in recent:
            date = s.date.strftime("%Y-%m-%d")
            wr = s.win_rate
            wr_color = "green" if wr >= 0.6 else "yellow" if wr >= 0.4 else "red"
            console.print(f"  {date}: {s.wins}W-{s.losses}L ([{wr_color}]{wr:.0%}[/{wr_color}])")

    # Skill progression
    if profile.skill_progression.snapshots:
        latest = profile.skill_progression.snapshots[-1]
        console.print(f"\n[bold]Current Tier:[/bold] {latest.tier.value.upper()}")
        if latest.tier_blockers:
            console.print("[bold]Tier Blockers:[/bold]")
            for blocker in latest.tier_blockers[:3]:
                console.print(f"  - {blocker}")


@session.command("patterns")
@click.option("--tag", "-t", type=str, required=True, help="Player tag")
@click.option("--exploitable", is_flag=True, help="Show only exploitable patterns")
def session_patterns(tag: str, exploitable: bool) -> None:
    """View detected habit patterns for a player."""
    from mra.tracking import get_storage, Exploitability

    storage = get_storage()
    profile = storage.load_profile_by_tag(tag)

    if not profile:
        console.print(f"[yellow]Profile not found for '{tag}'[/yellow]")
        return

    # Load patterns
    min_exploit = "medium" if exploitable else None
    patterns = storage.load_patterns(profile.profile_id, exploitability_min=min_exploit)

    if not patterns:
        console.print(f"[dim]No patterns found for {tag}[/dim]")
        return

    console.print(Panel(f"Habit Patterns: {tag}", title="Patterns"))

    table = Table(show_header=True)
    table.add_column("Trigger", style="cyan")
    table.add_column("Action")
    table.add_column("Frequency")
    table.add_column("Punish Rate")
    table.add_column("Exploit", style="yellow")

    for p in patterns[:20]:
        trigger = p.trigger.to_key()
        action = p.action.value.replace("_", " ").title()
        freq = f"{p.frequency:.0%}"
        punish = f"{p.punishment_rate:.0%}"

        exploit_color = {
            Exploitability.LOW: "green",
            Exploitability.MEDIUM: "yellow",
            Exploitability.HIGH: "red",
            Exploitability.CRITICAL: "bold red",
        }.get(p.exploitability, "white")
        exploit = f"[{exploit_color}]{p.exploitability.value.upper()}[/{exploit_color}]"

        table.add_row(trigger, action, freq, punish, exploit)

    console.print(table)

    if len(patterns) > 20:
        console.print(f"[dim]...and {len(patterns) - 20} more patterns[/dim]")


@session.command("benchmark")
@click.option("--tag", "-t", type=str, required=True, help="Player tag")
@click.option("--character", "-char", type=str, help="Character to benchmark")
def session_benchmark(tag: str, character: Optional[str]) -> None:
    """View skill tier assessment and benchmarks."""
    from mra.tracking import get_storage, get_benchmarks
    from mra.parsing.types import Character

    storage = get_storage()
    profile = storage.load_profile_by_tag(tag)

    if not profile:
        console.print(f"[yellow]Profile not found for '{tag}'[/yellow]")
        return

    # Get character
    char = None
    if character:
        try:
            char = Character[character.upper()]
        except KeyError:
            console.print(f"[yellow]Unknown character: {character}[/yellow]")
    elif profile.main_character:
        char = profile.main_character

    console.print(Panel(f"Skill Benchmark: {tag}", title="Benchmark"))

    # Load recent snapshots
    snapshots = storage.load_skill_snapshots(profile.profile_id, limit=5)

    if not snapshots:
        console.print("[dim]No skill data available. Analyze more games to build data.[/dim]")
        return

    latest = snapshots[0]
    console.print(f"[bold]Current Tier:[/bold] {latest.tier.value.replace('_', ' ').upper()}")
    console.print(f"[bold]Character:[/bold] {latest.character.name if latest.character else 'All'}")
    console.print(f"[bold]Games Analyzed:[/bold] {latest.games_analyzed}")

    # Show metrics
    console.print("\n[bold]Metrics:[/bold]")
    console.print(f"  L-Cancel Rate: {latest.lcancel_rate:.0%}")
    console.print(f"  Tech Rate: {latest.tech_rate:.0%}")
    console.print(f"  Avg Punish Damage: {latest.avg_punish_damage:.0f}%")
    console.print(f"  Openings per Kill: {latest.openings_per_kill:.1f}")
    console.print(f"  Neutral Win Rate: {latest.neutral_win_rate:.0%}")
    console.print(f"  Adaptation Score: {latest.adaptation_score:.0%}")

    # Tier blockers
    if latest.tier_blockers:
        console.print("\n[bold]To Reach Next Tier:[/bold]")
        for blocker in latest.tier_blockers:
            console.print(f"  [yellow]→[/yellow] {blocker}")

    # Show benchmarks for character if available
    if char:
        benchmarks = get_benchmarks(char)
        console.print(f"\n[bold]{char.name} Tier Requirements:[/bold]")

        from mra.tracking import SkillTier
        for tier in [SkillTier.COMPETITIVE, SkillTier.HIGH_LEVEL, SkillTier.TOP_LEVEL]:
            reqs = benchmarks.get_tier_requirements(tier)
            console.print(f"\n  [cyan]{tier.value.replace('_', ' ').upper()}:[/cyan]")
            console.print(f"    L-Cancel: {reqs.lcancel_rate[0]:.0%}-{reqs.lcancel_rate[1]:.0%}")
            console.print(f"    Avg Punish: {reqs.avg_punish_damage[0]:.0f}%-{reqs.avg_punish_damage[1]:.0f}%")
            console.print(f"    Openings/Kill: ≤{reqs.openings_per_kill[1]:.1f}")


if __name__ == "__main__":
    main()
