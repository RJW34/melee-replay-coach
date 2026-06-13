"""Markdown report generation with narrative analysis."""

from mra.analysis import AnalysisResult
from mra.reporting.templates import get_engine, format_mistake

# Frame data constants for Fox (primary character)
FOX_FRAME_DATA = {
    "jumpsquat": 3,
    "aerials": {
        "nair": {"startup": 4, "landing_lag": 15, "l_cancel": 7, "active": "4-31"},
        "bair": {"startup": 4, "landing_lag": 20, "l_cancel": 10, "active": "4-19"},
        "dair": {"startup": 5, "landing_lag": 18, "l_cancel": 9, "active": "multi-hit"},
        "uair": {"startup": 8, "landing_lag": 18, "l_cancel": 9, "active": "8-9, 11-14"},
        "fair": {"startup": 5, "landing_lag": 22, "l_cancel": 11, "active": "multi-hit"},
    },
    "oos": {
        "shine": 4,
        "nair": 7,
        "grab": 7,
        "upsmash": 8,
    },
    "ground": {
        "uptilt": {"startup": 5, "active": "5-11", "total": 24},
        "shine": {"startup": 1, "jc_frame": 4},
        "grab": {"startup": 7},
    }
}

# Human reaction time context
REACTION_CONTEXT = {
    "average": 16,  # frames (~265ms)
    "trained": 14,  # frames (~230ms)
    "excellent": 12,  # frames (~200ms)
}


def _get_lcancel_assessment(rate: float) -> str:
    """Generate narrative assessment of L-cancel rate."""
    if rate >= 95:
        return "Your L-cancel execution is at a top-level standard. This consistency allows you to maintain pressure and avoid unnecessary punish windows for your opponent."
    elif rate >= 85:
        return "Your L-cancel rate is solid but has room for improvement. At this level, the occasional missed L-cancel can cost you momentum in key exchanges. Focus on maintaining consistency, especially during high-pressure moments."
    elif rate >= 70:
        return "Your L-cancel rate indicates that this is an area requiring dedicated practice. Missed L-cancels are creating significant openings for your opponent to punish. Consider spending time in training mode until L-canceling becomes fully automatic."
    elif rate >= 50:
        return "L-canceling is a critical fundamental that needs immediate attention. At this rate, you're giving your opponent nearly double the frame advantage on many of your aerial attacks. This single improvement would dramatically change your punish game and neutral interactions."
    else:
        return "L-canceling should be your top priority for improvement. Without consistent L-cancels, your entire punish game and neutral presence are severely limited. Focus exclusively on this fundamental until it becomes second nature."


def _get_lcancel_frame_data_section(character: str = "fox") -> list[str]:
    """Generate detailed frame data section for L-canceling."""
    lines = []
    lines.append("#### Understanding L-Cancel Frame Data")
    lines.append("")
    lines.append("L-canceling reduces your landing lag by half, giving you a significant frame advantage. Here's what that means in practice:")
    lines.append("")

    if character.lower() == "fox":
        lines.append("| Aerial | Normal Landing Lag | L-Canceled | Frames Saved |")
        lines.append("|--------|-------------------|------------|--------------|")
        for move, data in FOX_FRAME_DATA["aerials"].items():
            normal = data["landing_lag"]
            lc = data["l_cancel"]
            saved = normal - lc
            lines.append(f"| {move.upper()} | {normal} frames | {lc} frames | {saved} frames |")
        lines.append("")

        lines.append("**Why This Matters:** Those saved frames are the difference between being able to shine (frame 1) after your aerial versus getting shield grabbed (frame 7). For example:")
        lines.append("")
        lines.append("- **Nair L-canceled (7f lag):** You can shine before opponent's grab comes out")
        lines.append("- **Nair NOT L-canceled (15f lag):** Opponent grabs you for free, potentially leading to a stock")
        lines.append("")

    lines.append("#### Execution Tips")
    lines.append("")
    lines.append("The L-cancel window is **7 frames before landing** - this is generous enough that you should input it early rather than late. Key points:")
    lines.append("")
    lines.append("1. **Hitlag extends the window:** When your aerial connects, you have extra frames to input L-cancel")
    lines.append("2. **Always L-cancel:** Whether you hit or whiff, always input the L-cancel - make it automatic")
    lines.append("3. **Practice by aerial:** Each move has slightly different timing due to animation length")
    lines.append("")

    return lines


def _get_di_frame_data_section() -> list[str]:
    """Generate detailed frame data section for DI."""
    lines = []
    lines.append("#### Understanding DI Mechanics")
    lines.append("")
    lines.append("Directional Influence (DI) is read on the **last frame of hitlag**. This means you have time to react to being hit before your trajectory is determined. Here's what you need to know:")
    lines.append("")
    lines.append("**DI Types:**")
    lines.append("- **Survival DI:** Hold perpendicular to knockback trajectory (usually up and away)")
    lines.append("- **Combo DI:** Hold away from opponent to escape followups")
    lines.append("- **ASDI (C-stick):** Automatic SDI on the last frame, can be used for techs")
    lines.append("")

    lines.append("**SDI (Smash DI):**")
    lines.append("- Input during **hitlag** (the freeze frames when hit)")
    lines.append("- Each input moves you 6 units in that direction")
    lines.append("- Quarter-circle inputs register multiple SDI inputs")
    lines.append("- Priority moves to SDI: Fox's drill, uair first hit, multi-hit aerials")
    lines.append("")

    lines.append("#### Practical Application")
    lines.append("")
    lines.append("Against Fox specifically:")
    lines.append("- **Upthrow at 60%+:** DI behind Fox to make uair harder to connect")
    lines.append("- **Drill on shield:** SDI up and away to escape before all hits connect")
    lines.append("- **Uair first hit:** SDI away to escape the killing second hit")
    lines.append("")

    return lines


def _get_punish_frame_data_section(character: str = "fox", opponent: str = "") -> list[str]:
    """Generate detailed frame data section for punish game."""
    lines = []
    lines.append("#### Optimal Punish Routes")
    lines.append("")

    if character.lower() == "fox":
        lines.append("Fox's punish game is built around **shine** (frame 1, fixed knockback) and **grab** (frame 7).")
        lines.append("")
        lines.append("**Important:** Combos vary dramatically by opponent weight class. Fast-fallers (Fox, Falco, Falcon) stay low after shine; floaties (Puff, Peach) float away.")
        lines.append("")

        # Check if opponent is a floaty
        floaty_chars = ["jigglypuff", "puff", "peach", "samus", "luigi", "zelda"]
        is_floaty = any(f in opponent.lower() for f in floaty_chars) if opponent else False

        if is_floaty or "jigglypuff" in opponent.lower() or "puff" in opponent.lower():
            lines.append("**VS FLOATIES (Puff, Peach, etc.) - From Grab (0-50%):**")
            lines.append("```")
            lines.append("Grab → Upthrow → Uair")
            lines.append("Expected damage: 20-30%")
            lines.append("```")
            lines.append("- This is your bread and butter - floaties don't allow uptilt chains")
            lines.append("- At 60%+ this becomes your **kill confirm** (upthrow → uair)")
            lines.append("")

            lines.append("**VS FLOATIES - From Drill:**")
            lines.append("```")
            lines.append("Drill → Shine → Grab (if close)")
            lines.append("  OR")
            lines.append("Drill → Shine → Nair (if they're floating)")
            lines.append("  OR")
            lines.append("Shine → Bair (to send offstage)")
            lines.append("```")
            lines.append("- **DO NOT** try uptilt chains on floaties - they float above uptilt range")
            lines.append("- Goal: Get grab for upthrow → uair, or send offstage for edgeguard")
            lines.append("")

            lines.append("**WARNING - Puff-Specific:**")
            lines.append("- Rising drill on Puff is DANGEROUS - she can SDI out and rest your landing")
            lines.append("- Uptilt on Puff's shield = crouch rest punish (she ducks under it)")
            lines.append("- Best approach: Grounded shine confirms, not aerial drill")
            lines.append("")
        else:
            lines.append("**VS FAST-FALLERS (Fox, Falco, Falcon) - From Grab (0-40%):**")
            lines.append("```")
            lines.append("Upthrow → Uptilt → Uptilt → Uair")
            lines.append("Expected damage: 40-50%")
            lines.append("```")
            lines.append("- Uptilt is frame 5, chains into itself because fast-fallers stay low")
            lines.append("- Adjust for DI: turnaround uptilt if they DI behind")
            lines.append("")

            lines.append("**VS FAST-FALLERS - From Drill (0-30%):**")
            lines.append("```")
            lines.append("Drill → Shine → [Waveshine] → Uptilt chains → Uair")
            lines.append("Expected damage: 45-60%")
            lines.append("```")
            lines.append("")
            lines.append("**Waveshine Execution (required to act after shine):**")
            lines.append("1. Shine (down-B) hits opponent - frame 1 active")
            lines.append("2. Wait until frame 4 (shine becomes jump-cancelable)")
            lines.append("3. Jump (X or Y)")
            lines.append("4. **Immediately** airdodge diagonally down (L/R + stick toward ground)")
            lines.append("5. You slide forward while grounded - NOW you can uptilt")
            lines.append("")
            lines.append("**Note:** You CANNOT cancel shine directly into uptilt. The jump → airdodge (wavedash) is required to return to ground state.")
            lines.append("")

        lines.append("**Kill Confirm - Upthrow Uair (60-80% on floaties):**")
        lines.append("```")
        lines.append("Grab → Upthrow → Immediate full jump → Uair (hit with 2nd hit)")
        lines.append("```")
        lines.append("**Execution:**")
        lines.append("1. Land the grab")
        lines.append("2. Upthrow (up on C-stick or control stick + A)")
        lines.append("3. Full jump **immediately** after throw animation - don't wait")
        lines.append("4. Drift toward their DI")
        lines.append("5. Uair - the 2nd hit (frame 11-14) does the kill")
        lines.append("")
        lines.append("- Yoshi's Story kills ~10% earlier (low ceiling)")
        lines.append("- Battlefield platforms can interfere - position matters")
        lines.append("")

    return lines


def _get_edgeguard_section(opponent_char: str = "jigglypuff") -> list[str]:
    """Generate edgeguard advice section."""
    lines = []
    lines.append("#### Edgeguard Decision Tree")
    lines.append("")

    if opponent_char.lower() == "jigglypuff":
        lines.append("Jigglypuff has **5 jumps plus Pound** for recovery. Your coverage depends on her position and resources:")
        lines.append("")

        lines.append("**High Recovery (she has jumps):**")
        lines.append("- Stay on stage, bair wall")
        lines.append("- Bair: Frame 4 startup, active frames 4-19 (huge coverage)")
        lines.append("- Be patient - don't overcommit until she's used 3+ jumps")
        lines.append("")

        lines.append("**Level Recovery:**")
        lines.append("- Dash dance at ledge, threaten both stage and ledge")
        lines.append("- React to her commitment: grab if she goes stage, bair if ledge")
        lines.append("")

        lines.append("**Low Recovery (few resources):**")
        lines.append("- Shine spike opportunity")
        lines.append("- Execution: Drop from ledge → Fastfall → DJ toward her → Shine → Up-B back")
        lines.append("- Shine: Frame 1 active, semi-spike angle (0°)")
        lines.append("- Risk: Only commit when she MUST go to ledge")
        lines.append("")

    return lines


def _get_edgeguard_stats_section(result: AnalysisResult) -> list[str]:
    """Generate edgeguard statistics section from analysis result."""
    lines = []

    if not result.edgeguard_stats or result.edgeguard_stats.total_situations == 0:
        return lines

    stats = result.edgeguard_stats
    lines.append("### Edgeguard Performance")
    lines.append("")

    # Overall stats table
    lines.append("| Metric | Value |")
    lines.append("|--------|-------|")
    lines.append(f"| Total Opportunities | {stats.total_situations} |")
    lines.append(f"| Successful Edgeguards | {stats.successful_edgeguards} |")
    lines.append(f"| Success Rate | {stats.success_rate:.1f}% |")
    lines.append(f"| Passive (Stayed On Stage) | {stats.passive_edgeguards} |")
    lines.append(f"| Failed (Went Offstage) | {stats.failed_edgeguards} |")
    lines.append("")

    # Assessment based on success rate
    if stats.success_rate >= 60:
        lines.append(
            "Your edgeguard success rate is strong. You're effectively "
            "converting offstage situations into kills or significant damage."
        )
    elif stats.success_rate >= 40:
        lines.append(
            "Your edgeguard success rate is developing. There's room to "
            "improve your offstage coverage and timing. Focus on reading "
            "recovery patterns and positioning to cover more options."
        )
    else:
        lines.append(
            "Edgeguarding is an area that needs work. You're allowing "
            "your opponent to recover for free too often. Consider studying "
            "your opponent's recovery options and practice going offstage "
            "to contest their recovery."
        )
    lines.append("")

    # Recovery height breakdown if meaningful
    total_height = (
        stats.high_recovery_situations +
        stats.mid_recovery_situations +
        stats.low_recovery_situations
    )
    if total_height > 0:
        lines.append("**Recovery Height Breakdown:**")
        lines.append("")
        if stats.high_recovery_situations > 0:
            pct = (stats.high_recovery_situations / total_height) * 100
            lines.append(f"- High recoveries: {stats.high_recovery_situations} ({pct:.0f}%)")
        if stats.mid_recovery_situations > 0:
            pct = (stats.mid_recovery_situations / total_height) * 100
            lines.append(f"- Mid recoveries: {stats.mid_recovery_situations} ({pct:.0f}%)")
        if stats.low_recovery_situations > 0:
            pct = (stats.low_recovery_situations / total_height) * 100
            lines.append(f"- Low recoveries: {stats.low_recovery_situations} ({pct:.0f}%)")
        lines.append("")

    # Passive edgeguarding warning
    if stats.passive_edgeguards > 0:
        passive_rate = (stats.passive_edgeguards / stats.total_situations) * 100
        if passive_rate >= 50:
            lines.append(
                f"**Warning:** You stayed on stage during {passive_rate:.0f}% of "
                "edgeguard opportunities. Consider going offstage more often to "
                "contest your opponent's recovery - even covering ledge is better "
                "than waiting center stage."
            )
            lines.append("")

    return lines


def _get_milestone_section(result: AnalysisResult) -> list[str]:
    """Generate milestone tracking section from analysis result."""
    lines = []

    if not result.milestones:
        return lines

    lines.append("### Kill Percent Milestones")
    lines.append("")
    lines.append(
        "The following key percent thresholds were crossed during this game, "
        "affecting kill options and survival:"
    )
    lines.append("")

    # Group by type
    offensive = [m for m in result.milestones if m.is_offensive]
    defensive = [m for m in result.milestones if not m.is_offensive]

    if offensive:
        lines.append("**Your Kill Options Unlocked:**")
        lines.append("")
        for m in offensive[:5]:
            lines.append(f"- {m.to_timestamp()}: {m.description}")
        lines.append("")

    if defensive:
        lines.append("**Survival Warnings:**")
        lines.append("")
        for m in defensive[:5]:
            lines.append(f"- {m.to_timestamp()}: {m.description}")
        lines.append("")

    return lines


def _get_shield_pressure_section() -> list[str]:
    """Generate shield pressure advice with frame data."""
    lines = []
    lines.append("#### Safe vs Unsafe Shield Pressure")
    lines.append("")
    lines.append("Understanding frame advantage on shield is critical. Here's the math:")
    lines.append("")

    lines.append("**The Problem:**")
    lines.append("- Drill on shield: **-7 frames** (you're at disadvantage)")
    lines.append("- Opponent's grab: **7 frames** startup")
    lines.append("- Result: They can grab you before you can act!")
    lines.append("")

    lines.append("**The Solution - Always Shine:**")
    lines.append("- Shine startup: **Frame 1** (beats their 7-frame grab)")
    lines.append("- Shine is frame advantage neutral on shield")
    lines.append("")

    lines.append("**Safe Sequences:**")
    lines.append("| Sequence | Why It's Safe |")
    lines.append("|----------|---------------|")
    lines.append("| Drill → Shine → Wavedash back | Shine beats grab, WD creates space |")
    lines.append("| Nair → Shine → Waveland away | Nair is -2 spaced, shine resets |")
    lines.append("| Shine → Grab | Catches opponents who stay in shield |")
    lines.append("")

    lines.append("**Unsafe Options (AVOID):**")
    lines.append("| Option | Why It's Unsafe |")
    lines.append("|--------|-----------------|")
    lines.append("| Any aerial without shine | -6 to -8 on shield, grabbable |")
    lines.append("| Uptilt on Puff's shield | She crouches under it, rests you |")
    lines.append("| Drill on rising Puff | She SDIs out, rests your landing |")
    lines.append("")

    return lines


def _get_reaction_time_section() -> list[str]:
    """Generate section explaining what's reactable vs read-based."""
    lines = []
    lines.append("#### What You Can React To")
    lines.append("")
    lines.append(f"Average human reaction time is **~{REACTION_CONTEXT['average']} frames (265ms)**. This determines what options are reactable versus requiring prediction:")
    lines.append("")

    lines.append("**Reactable (16+ frame window):**")
    lines.append("- Tech chase options (18 frame window after landing)")
    lines.append("- Edgeguard coverage (general direction)")
    lines.append("- Whiff punishes (opponent committed, you didn't)")
    lines.append("- Puff's jump startup (5 frame jumpsquat + travel time)")
    lines.append("")

    lines.append("**Read/Anticipate Required (<10 frames):**")
    lines.append("- Rest (frame 1 - impossible to react)")
    lines.append("- Shield pressure response (2-8 frames)")
    lines.append("- SDI out of drill (must assume they will)")
    lines.append("- Crouch rest setup (don't land near crouching Puff)")
    lines.append("")

    lines.append("**Should Be Automatic (buffer):**")
    lines.append("- L-canceling (7 frame window, muscle memory)")
    lines.append("- Teching (20 frame window, input early)")
    lines.append("- DI (hold direction during every hitstun)")
    lines.append("- SDI on multi-hit moves (always wiggle)")
    lines.append("")

    return lines


def _get_di_assessment(good_rate: float, none_rate: float) -> str:
    """Generate narrative assessment of DI quality."""
    if good_rate >= 90 and none_rate < 5:
        return "Your DI is excellent. You're consistently inputting meaningful survival DI, which translates to living longer and escaping combos that would otherwise be guaranteed."
    elif good_rate >= 75:
        return "Your DI is functional but could be more consistent. There are moments where you're either not inputting DI or your inputs are too weak to meaningfully affect your trajectory. Focus on always holding a direction during hitstun."
    elif good_rate >= 50:
        return "DI is an area that needs work. You're frequently taking hits without proper survival DI, which means you're dying earlier than necessary and allowing easier combo extensions. Remember: any DI is better than no DI."
    else:
        return "DI fundamentals need significant improvement. In many hitstun situations, you're not inputting any meaningful DI. This makes you extremely easy to combo and kill. Practice always holding away from your opponent during hitstun as a starting point."


def _get_di_grade_breakdown(mistakes: list) -> list[str]:
    """Generate DI grade breakdown from calculator-verified mistakes."""
    lines = []

    # Find DI mistakes with calculator verification
    di_mistakes = [
        m for m in mistakes
        if m.type.value in ("no_di", "bad_di") and m.details.get("calculator_verified", False)
    ]

    if not di_mistakes:
        return []

    lines.append("#### Calculator-Verified DI Analysis")
    lines.append("")
    lines.append("The following DI situations were analyzed using the iKneeData knockback calculator for accurate grading:")
    lines.append("")

    # Group by grade
    grade_counts = {"A": 0, "B": 0, "C": 0, "D": 0, "F": 0}
    for m in di_mistakes:
        grade = m.details.get("di_grade", "F")
        if grade in grade_counts:
            grade_counts[grade] += 1

    total = sum(grade_counts.values())
    if total > 0:
        lines.append("| Grade | Count | Percentage | Description |")
        lines.append("|-------|-------|------------|-------------|")

        grade_descriptions = {
            "A": "Excellent - near optimal angle",
            "B": "Good - close to optimal",
            "C": "Acceptable - room for improvement",
            "D": "Poor - significantly suboptimal",
            "F": "Bad - opposite or no DI input",
        }

        for grade in ["A", "B", "C", "D", "F"]:
            count = grade_counts[grade]
            if count > 0:
                pct = (count / total) * 100
                lines.append(f"| {grade} | {count} | {pct:.0f}% | {grade_descriptions[grade]} |")

        lines.append("")

    # Show worst cases with specific details
    worst_cases = sorted(
        [m for m in di_mistakes if m.details.get("di_grade") in ("D", "F")],
        key=lambda x: x.severity,
        reverse=True
    )[:5]

    if worst_cases:
        lines.append("**Critical DI Mistakes (Grade D/F):**")
        lines.append("")
        for m in worst_cases:
            timestamp = m.to_timestamp()
            actual_angle = m.details.get("actual_di_angle")
            optimal_angle = m.details.get("optimal_di_angle")
            grade = m.details.get("di_grade", "F")
            explanation = m.details.get("grade_explanation", "")

            angle_diff = ""
            if actual_angle is not None and optimal_angle is not None:
                diff = abs(actual_angle - optimal_angle)
                if diff > 180:
                    diff = 360 - diff
                angle_diff = f" ({diff:.0f}° off optimal)"

            lines.append(f"- **{timestamp}** [Grade {grade}]: {m.description}{angle_diff}")
            if explanation:
                lines.append(f"  - {explanation}")

        lines.append("")

    return lines


def _get_kill_percent_section(result) -> list[str]:
    """Generate kill percent data section from punish analysis."""
    lines = []

    # Find dropped punishes with kill context
    dropped_punishes = [
        m for m in result.mistakes
        if m.type.value == "dropped_punish" and m.details.get("available_kill_moves")
    ]

    if not dropped_punishes:
        return []

    lines.append("#### Missed Kill Confirms")
    lines.append("")
    lines.append("The following situations were identified as missed kill opportunities based on knockback calculations:")
    lines.append("")

    for m in dropped_punishes[:5]:
        timestamp = m.to_timestamp()
        kill_moves = m.details.get("available_kill_moves", [])
        opponent_percent = m.details.get("opponent_percent", 0)

        lines.append(f"**{timestamp}** - Opponent at {opponent_percent:.0f}%")
        lines.append("")
        if kill_moves:
            lines.append("Available kill moves:")
            for move in kill_moves[:5]:
                lines.append(f"- {move}")
        lines.append("")

    return lines


def _get_game_narrative(summary, stats, result) -> str:
    """Generate overall game narrative."""
    summary.player_character.name.replace("_", " ").title()
    summary.opponent_character.name.replace("_", " ").title()

    result_word = "victory" if summary.player_won else "loss"
    stock_diff = summary.player_stocks_remaining - summary.opponent_stocks_remaining

    if summary.player_won:
        if stock_diff >= 3:
            outcome_desc = f"a dominant {result_word}"
        elif stock_diff >= 2:
            outcome_desc = f"a convincing {result_word}"
        else:
            outcome_desc = f"a close {result_word}"
    else:
        if stock_diff <= -3:
            outcome_desc = f"a difficult {result_word}"
        elif stock_diff <= -2:
            outcome_desc = f"a clear {result_word}"
        else:
            outcome_desc = f"a close {result_word}"

    duration_mins = summary.duration_seconds / 60
    if duration_mins < 1:
        pacing = "very quick"
    elif duration_mins < 2:
        pacing = "relatively fast-paced"
    else:
        pacing = "full-length"

    mistake_count = len(result.mistakes)
    if mistake_count > 30:
        mistake_desc = "numerous technical errors that created significant openings"
    elif mistake_count > 15:
        mistake_desc = "several notable mistakes that influenced the game's outcome"
    elif mistake_count > 5:
        mistake_desc = "some technical errors worth addressing"
    else:
        mistake_desc = "relatively few technical mistakes"

    return f"This was {outcome_desc} in a {pacing} game. The analysis identified {mistake_desc}. Understanding these patterns is the first step toward improvement."


def _get_improvement_priority(stats, result) -> str:
    """Determine and explain the top improvement priority."""
    priorities = []

    lc = stats.lcancel
    if lc.total_aerials > 0 and lc.rate < 80:
        priorities.append(("L-canceling", 100 - lc.rate,
            f"Your L-cancel rate of {lc.rate:.1f}% is the most impactful area to improve. Every percentage point improvement here directly translates to better frame advantage in your favor."))

    input_stats = stats.input_quality
    if input_stats.di_quality_rates:
        good_rate = input_stats.di_quality_rates.get("good", 0) + input_stats.di_quality_rates.get("optimal", 0)
        if good_rate < 70:
            priorities.append(("DI", 100 - good_rate,
                f"With only {good_rate:.1f}% effective DI, you're dying earlier than necessary and allowing extended combos. Focus on always holding a direction during hitstun."))

    if result.insights:
        for insight in result.insights[:3]:
            if insight.severity.value == "critical":
                priorities.append((insight.title, 95, insight.description))

    if priorities:
        priorities.sort(key=lambda x: x[1], reverse=True)
        top = priorities[0]
        return f"**Primary Focus: {top[0]}**\n\n{top[2]}"

    return "Continue refining your existing skills. No critical weaknesses were identified."


def generate_markdown_report(result: AnalysisResult) -> str:
    """Generate a complete markdown report from analysis results.

    Args:
        result: Analysis result to format

    Returns:
        Markdown-formatted report string with narrative analysis
    """
    get_engine()
    summary = result.summary
    stats = result.stats

    lines = []

    # Header
    char = summary.player_character.name.replace("_", " ").title()
    opp = summary.opponent_character.name.replace("_", " ").title()
    stage = summary.stage.name.replace("_", " ").title()

    lines.append(f"# Game Analysis: {char} vs {opp}")
    lines.append("")
    lines.append(f"**Stage:** {stage}  ")
    lines.append(f"**Result:** {'Win' if summary.player_won else 'Loss'}  ")
    lines.append(f"**Duration:** {summary.duration_seconds:.1f}s  ")
    lines.append(f"**Final Stocks:** {summary.player_stocks_remaining} - {summary.opponent_stocks_remaining}")
    lines.append("")

    # Executive Summary
    lines.append("## Executive Summary")
    lines.append("")
    lines.append(_get_game_narrative(summary, stats, result))
    lines.append("")

    # Key Statistics with narrative
    lines.append("## Technical Execution")
    lines.append("")

    lc = stats.lcancel
    player_char = summary.player_character.name.lower() if hasattr(summary.player_character, 'name') else "fox"

    if lc.total_aerials > 0:
        lines.append("### L-Canceling")
        lines.append("")
        lines.append(f"**Rate:** {lc.rate:.1f}% ({lc.successful_lcancels}/{lc.total_aerials})")
        lines.append("")
        lines.append(_get_lcancel_assessment(lc.rate))
        lines.append("")

        # Add specific breakdown if insights exist
        lcancel_insights = [i for i in result.insights if "l-cancel" in i.title.lower()]
        if lcancel_insights:
            lines.append("**Specific Observations:**")
            for insight in lcancel_insights[:3]:
                lines.append(f"- {insight.description}")
            lines.append("")

        # Add detailed frame data subsection if L-cancel rate needs work
        if lc.rate < 85:
            lines.extend(_get_lcancel_frame_data_section(player_char))
            lines.append("")

    tech = stats.tech
    if tech.total_tech_situations > 0:
        lines.append("### Tech Skill")
        lines.append("")
        lines.append(f"**Rate:** {tech.rate:.1f}% ({tech.successful_techs}/{tech.total_tech_situations})")
        lines.append("")
        if tech.rate >= 85:
            lines.append("Your tech rate is strong, meaning you're recovering from knockdowns effectively and not giving away free followups.")
        elif tech.rate >= 60:
            lines.append("Your tech rate shows room for improvement. Missed techs are giving your opponent free followup opportunities that can quickly snowball into lost stocks.")
        else:
            lines.append("Teching needs significant practice. You're frequently missing tech opportunities, which allows your opponent to extend punishes significantly. Practice recognizing tech situations and inputting techs reactively.")
        lines.append("")

    punish = stats.punish
    if punish.total_openings > 0:
        lines.append("### Punish Game")
        lines.append("")
        lines.append(f"**Average Damage per Opening:** {punish.average_damage_per_opening:.1f}%  ")
        if punish.openings_per_kill > 0:
            lines.append(f"**Openings per Kill:** {punish.openings_per_kill:.1f}")
        lines.append("")

        if punish.average_damage_per_opening >= 40:
            lines.append("Your punish game is solid. You're capitalizing well on openings and converting them into meaningful damage. This level of punish optimization puts significant pressure on your opponent.")
        elif punish.average_damage_per_opening >= 25:
            lines.append("Your punish game is developing but has room to grow. You're getting damage from your openings, but optimal punishes in this matchup can yield significantly more. Study combo trees and practice your bread-and-butter conversions.")
        else:
            lines.append("Your punish game needs work. You're not fully capitalizing on the openings you create, which means your opponent is escaping situations where they should be taking much more damage. Focus on learning guaranteed followups from common starters like grab and shine.")
        lines.append("")

        # Add detailed punish routes if damage is suboptimal
        if punish.average_damage_per_opening < 35:
            opp_char = summary.opponent_character.name.lower() if hasattr(summary.opponent_character, 'name') else ""
            lines.extend(_get_punish_frame_data_section(player_char, opp_char))
            lines.append("")

        # Add missed kill confirms section if calculator data is available
        kill_percent_lines = _get_kill_percent_section(result)
        if kill_percent_lines:
            lines.extend(kill_percent_lines)

    # Add edgeguard stats section
    edgeguard_lines = _get_edgeguard_stats_section(result)
    if edgeguard_lines:
        lines.extend(edgeguard_lines)

    # Add milestone section
    milestone_lines = _get_milestone_section(result)
    if milestone_lines:
        lines.extend(milestone_lines)

    # Input Quality with narrative
    input_stats = stats.input_quality
    if input_stats.di_quality_rates:
        lines.append("## Defensive Execution")
        lines.append("")
        lines.append("### DI (Directional Influence)")
        lines.append("")

        # Build DI summary
        none_rate = input_stats.di_quality_rates.get("none", 0)
        weak_rate = input_stats.di_quality_rates.get("weak", 0)
        good_rate = input_stats.di_quality_rates.get("good", 0)
        optimal_rate = input_stats.di_quality_rates.get("optimal", 0)

        lines.append("| Quality | Rate |")
        lines.append("|---------|------|")
        if none_rate > 0:
            lines.append(f"| None | {none_rate:.1f}% |")
        if weak_rate > 0:
            lines.append(f"| Weak | {weak_rate:.1f}% |")
        if good_rate > 0:
            lines.append(f"| Good | {good_rate:.1f}% |")
        if optimal_rate > 0:
            lines.append(f"| Optimal | {optimal_rate:.1f}% |")
        lines.append("")

        effective_rate = good_rate + optimal_rate
        lines.append(_get_di_assessment(effective_rate, none_rate))
        lines.append("")

        # Add calculator-verified DI grade breakdown if available
        di_grade_lines = _get_di_grade_breakdown(result.mistakes)
        if di_grade_lines:
            lines.extend(di_grade_lines)

        # Add detailed DI mechanics subsection if DI needs work
        if effective_rate < 75 or none_rate > 10:
            lines.extend(_get_di_frame_data_section())
            lines.append("")

        if input_stats.total_sdi_inputs > 0:
            lines.append("### SDI (Smash DI)")
            lines.append("")
            lines.append(f"**Total SDI Inputs:** {input_stats.total_sdi_inputs}  ")
            if input_stats.avg_sdi_per_hitstun > 0:
                lines.append(f"**Average SDI per Hitstun:** {input_stats.avg_sdi_per_hitstun:.1f}")
            lines.append("")

            if input_stats.avg_sdi_per_hitstun >= 3:
                lines.append("Your SDI activity is high, which helps you escape multi-hit moves and adjust your position during hitstun. This is particularly valuable against characters with multi-hit aerials or moves like Fox's drill.")
            elif input_stats.avg_sdi_per_hitstun >= 1.5:
                lines.append("You're inputting some SDI, but there's room to be more active. Increasing your SDI inputs can help you escape combos earlier and survive longer against multi-hit moves.")
            else:
                lines.append("Your SDI activity is low. SDI allows you to escape multi-hit moves and adjust your position mid-combo. Practice wiggling the control stick during hitstun to improve your survival.")
            lines.append("")

    # Mistakes Analysis with narrative
    if stats.mistake_counts:
        lines.append("## Mistake Analysis")
        lines.append("")

        total_mistakes = sum(stats.mistake_counts.values())
        lines.append(f"A total of **{total_mistakes} mistakes** were identified in this game. Understanding the distribution of these mistakes helps prioritize what to work on.")
        lines.append("")

        lines.append("### Breakdown by Type")
        lines.append("")
        lines.append("| Mistake Type | Count | Percentage |")
        lines.append("|--------------|-------|------------|")
        for mtype, count in sorted(stats.mistake_counts.items(), key=lambda x: -x[1]):
            type_name = mtype.value.replace("_", " ").title()
            pct = (count / total_mistakes) * 100 if total_mistakes > 0 else 0
            lines.append(f"| {type_name} | {count} | {pct:.1f}% |")
        lines.append("")

        # Find dominant mistake type
        if stats.mistake_counts:
            top_mistake = max(stats.mistake_counts.items(), key=lambda x: x[1])
            top_name = top_mistake[0].value.replace("_", " ").title()
            top_count = top_mistake[1]
            top_pct = (top_count / total_mistakes) * 100 if total_mistakes > 0 else 0

            lines.append(f"**{top_name}** represents the largest category at {top_pct:.0f}% of all identified mistakes. Focusing improvement efforts on this area will yield the most significant results.")
            lines.append("")

    # Improvement Priority
    lines.append("## Recommended Focus")
    lines.append("")
    lines.append(_get_improvement_priority(stats, result))
    lines.append("")

    # Top issues (high severity)
    high_severity = result.get_mistakes_by_severity(0.4)[:10]
    if high_severity:
        lines.append("## Detailed Issue Log")
        lines.append("")
        lines.append("The following moments represent the highest-impact mistakes identified in this game. Reviewing these specific timestamps in your replay can help you understand exactly what went wrong and how to improve.")
        lines.append("")

        for mistake in high_severity:
            formatted = format_mistake(mistake)
            severity_val = float(mistake.severity) if hasattr(mistake.severity, 'value') else mistake.severity
            timestamp = mistake.to_timestamp()
            lines.append(f"### {timestamp} - Severity {severity_val:.1f}")
            lines.append("")
            lines.append(formatted)
            lines.append("")

    # Key frames for review
    if result.key_moments:
        lines.append("## Timestamps for Review")
        lines.append("")
        lines.append("These timestamps mark key moments worth reviewing in your replay. Load the replay and navigate to these frames to see the situations firsthand.")
        lines.append("")

        # Filter out negative frames
        valid_frames = [f for f in result.key_moments if f >= 0][:15]
        frame_strs = []
        for frame in valid_frames:
            total_seconds = frame / 60.0
            minutes = int(total_seconds // 60)
            seconds = total_seconds % 60
            frame_strs.append(f"{minutes}:{seconds:05.2f}")

        lines.append(", ".join(frame_strs))
        lines.append("")

    # AI Divergence (if available)
    if result.divergences:
        lines.append("## AI Analysis")
        lines.append("")
        lines.append(f"The AI divergence analysis compared your decisions against predicted optimal choices across **{len(result.divergences)} key decision points**. Moments where your choice differed significantly from the AI prediction are highlighted below.")
        lines.append("")

        for div in sorted(result.divergences, key=lambda d: float(d.severity) if hasattr(d.severity, 'value') else d.severity, reverse=True)[:5]:
            sev = float(div.severity) if hasattr(div.severity, 'value') else div.severity
            lines.append(f"- **{div.to_timestamp()}** (divergence: {sev:.2f}): You chose *{div.user_action}*, AI suggested *{div.ai_action}*")
        lines.append("")

    # Actionable Insights (if available)
    if result.insights:
        lines.append("## Actionable Insights")
        lines.append("")
        lines.append("Based on the patterns identified in this game, here are specific areas to focus on:")
        lines.append("")

        # Get opponent character for matchup-specific advice
        opp_char = summary.opponent_character.name.lower() if hasattr(summary.opponent_character, 'name') else ""

        for insight in result.insights[:8]:
            severity_label = insight.severity.value.upper()
            lines.append(f"### [{severity_label}] {insight.title}")
            lines.append("")
            lines.append(insight.description)
            if insight.actionable_tip:
                lines.append("")
                lines.append(f"**Action Step:** {insight.actionable_tip}")
            lines.append("")

            # Add expanded subsections based on insight type
            title_lower = insight.title.lower()

            if "edgeguard" in title_lower or "dropped edgeguard" in title_lower:
                lines.extend(_get_edgeguard_section(opp_char))
                lines.append("")

            elif "shield" in title_lower or "pressure" in title_lower:
                lines.extend(_get_shield_pressure_section())
                lines.append("")

    # Add reaction time context section at the end
    lines.append("## Understanding Reaction Windows")
    lines.append("")
    lines.append("Not everything in Melee can be reacted to. Understanding what's reactable versus what requires prediction helps you practice the right way.")
    lines.append("")
    lines.extend(_get_reaction_time_section())

    lines.append("---")
    lines.append("*Generated by Melee Replay Analyzer*")

    return "\n".join(lines)
