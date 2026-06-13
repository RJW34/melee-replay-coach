"""Report view page showing analysis results."""

import streamlit as st

from mra.gui.state import get_state
from mra.gui.components.stat_summary import render_stat_summary
from mra.gui.components.event_card import render_event_list
from mra.gui.components.timeline import render_timeline
from mra.gui.components.filters import render_filters
from mra.reporting import export_to_json, generate_markdown_report, format_mistake


def render_report_page():
    """Render the analysis report page."""
    state = get_state()

    st.title("📊 Analysis Report")

    if state.analysis_result is None:
        st.info("No analysis results yet. Upload and analyze a replay first.")
        return

    result = state.analysis_result
    summary = result.summary

    # Game header
    col1, col2, col3, col4 = st.columns([2, 1, 1, 1])
    with col1:
        char_name = summary.player_character.name.replace("_", " ").title()
        opp_name = summary.opponent_character.name.replace("_", " ").title()
        st.markdown(f"### {char_name} vs {opp_name}")
    with col2:
        stage_name = summary.stage.name.replace("_", " ").title()
        st.markdown(f"**Stage:** {stage_name}")
    with col3:
        result_text = "🟢 Win" if summary.player_won else "🔴 Loss"
        duration = f"{summary.duration_seconds:.1f}s"
        st.markdown(f"**Result:** {result_text} ({duration})")
    with col4:
        # Calculator status indicator
        if state.calculator_available:
            st.markdown("🔢 **Calculator:** Active")
        else:
            st.markdown("📊 **Calculator:** Heuristic")

    st.markdown("---")

    # Tab-based navigation for different analysis views
    tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs([
        "📊 Summary", "⚠️ Mistakes", "🎯 DI Analysis", "👊 Punish Analysis", "🤖 AI Analysis", "📈 Timeline"
    ])

    with tab1:
        render_stat_summary(result)
        render_input_quality_breakdown(result)

    with tab2:
        # Filters and event list
        col1, col2 = st.columns([1, 3])
        with col1:
            st.subheader("🔍 Filters")
            filters = render_filters(result)
        with col2:
            render_event_list(result, filters)

    with tab3:
        render_di_analysis(result, state)

    with tab4:
        render_punish_analysis(result)

    with tab5:
        render_ai_divergence(result)

    with tab6:
        render_timeline(result)

    # Export options
    st.markdown("---")
    render_export_options(result)


def render_export_options(result):
    """Render export buttons."""
    st.subheader("📤 Export")

    col1, col2, col3 = st.columns(3)

    with col1:
        # JSON export using reporting module
        json_data = export_to_json(result, pretty=True)
        st.download_button(
            label="📄 Download JSON",
            data=json_data,
            file_name="analysis_report.json",
            mime="application/json",
        )

    with col2:
        # Markdown export using reporting module
        markdown = generate_markdown_report(result)
        st.download_button(
            label="📝 Download Markdown",
            data=markdown,
            file_name="analysis_report.md",
            mime="text/markdown",
        )

    with col3:
        # Timestamps for Slippi review
        timestamps = []
        for frame in result.key_moments[:20]:
            total_seconds = frame / 60.0
            minutes = int(total_seconds // 60)
            seconds = total_seconds % 60
            timestamps.append(f"{minutes}:{seconds:05.2f}")
        st.download_button(
            label="⏱️ Download Timestamps",
            data="\n".join(timestamps),
            file_name="review_timestamps.txt",
            mime="text/plain",
        )


def render_input_quality_breakdown(result):
    """Render detailed input quality analysis."""
    st.subheader("🎮 Input Quality Breakdown")

    input_stats = result.stats.input_quality

    if not input_stats.di_quality_rates:
        st.info("No input quality data available for this replay.")
        return

    col1, col2 = st.columns(2)

    with col1:
        st.markdown("#### DI Quality Distribution")

        # Create a visual breakdown of DI quality
        for quality, rate in input_stats.di_quality_rates.items():
            if rate > 0:
                if quality == "optimal":
                    color = "🟢"
                elif quality == "good":
                    color = "🔵"
                elif quality == "weak":
                    color = "🟡"
                else:
                    color = "🔴"

                # Progress bar visualization
                st.markdown(f"{color} **{quality.title()}:** {rate:.1f}%")
                st.progress(rate / 100)

    with col2:
        st.markdown("#### SDI Performance")

        if input_stats.total_sdi_inputs > 0:
            st.metric(
                "Total SDI Inputs",
                input_stats.total_sdi_inputs,
                help="Number of stick movements during hitstun"
            )
            st.metric(
                "Avg SDI per Hitstun",
                f"{input_stats.avg_sdi_per_hitstun:.1f}",
                help="Average number of SDI inputs per hitstun instance"
            )

        if input_stats.avg_di_magnitude > 0:
            st.metric(
                "Avg DI Magnitude",
                f"{input_stats.avg_di_magnitude:.2f}",
                help="Average stick magnitude during knockback (1.0 = full DI)"
            )

        if input_stats.dash_dance_instances > 0:
            st.metric(
                "Dash Dances",
                input_stats.dash_dance_instances,
                help="Number of dash dance sequences detected"
            )


def render_di_analysis(result, state):
    """Render DI grade analysis section with calculator data."""
    st.subheader("🎯 DI Analysis")

    # Calculator status
    if state.calculator_available:
        st.success("✅ Analysis uses calculator-verified knockback data for accurate DI grading")
    else:
        st.info("ℹ️ Analysis uses heuristic-based DI detection (calculator unavailable)")

    # Get DI mistakes
    di_mistakes = [m for m in result.mistakes if m.type.value in ("no_di", "bad_di")]

    if not di_mistakes:
        st.info("No DI mistakes detected in this replay.")
        return

    # Separate calculator-verified from heuristic
    calc_verified = [m for m in di_mistakes if m.calculator_verified]
    [m for m in di_mistakes if not m.calculator_verified]

    # Overview metrics
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Total DI Mistakes", len(di_mistakes))
    with col2:
        st.metric("Calculator-Verified", len(calc_verified))
    with col3:
        no_di = len([m for m in di_mistakes if m.type.value == "no_di"])
        st.metric("No DI (vs Bad DI)", f"{no_di} / {len(di_mistakes) - no_di}")

    st.markdown("---")

    # DI Grade breakdown (if calculator-verified)
    if calc_verified:
        st.markdown("### DI Grade Distribution")

        # Compute grade counts
        grade_counts = {"A": 0, "B": 0, "C": 0, "D": 0, "F": 0}
        for m in calc_verified:
            grade = m.details.get("di_grade", "F")
            if grade in grade_counts:
                grade_counts[grade] += 1

        # Display as horizontal bar chart
        col1, col2 = st.columns([2, 1])

        with col1:
            for grade in ["A", "B", "C", "D", "F"]:
                count = grade_counts[grade]
                total = len(calc_verified)
                pct = (count / total * 100) if total > 0 else 0

                # Color code by grade
                colors = {"A": "🟢", "B": "🔵", "C": "🟡", "D": "🟠", "F": "🔴"}
                st.markdown(f"{colors[grade]} **Grade {grade}:** {count} ({pct:.0f}%)")
                if count > 0:
                    st.progress(pct / 100)

        with col2:
            st.markdown("**Grade Meanings:**")
            st.markdown("- **A**: ≤15° off optimal")
            st.markdown("- **B**: ≤30° off optimal")
            st.markdown("- **C**: ≤60° off optimal")
            st.markdown("- **D**: ≤90° off optimal")
            st.markdown("- **F**: Opposite/no DI")

        st.markdown("---")

    # Detailed DI mistakes list
    st.markdown("### DI Mistake Details")

    # Sort by severity
    sorted_mistakes = sorted(di_mistakes, key=lambda x: x.severity, reverse=True)

    for i, m in enumerate(sorted_mistakes[:15]):
        severity_color = "🔴" if m.severity >= 0.6 else "🟡" if m.severity >= 0.4 else "🟢"
        verified_badge = "🔢" if m.calculator_verified else "📊"

        with st.expander(f"{severity_color} {verified_badge} [{m.to_timestamp()}] {m.description}"):
            col1, col2 = st.columns(2)

            with col1:
                st.markdown("**Stick Input:**")
                if m.di_context:
                    st.text(f"Position: ({m.di_context.stick_x:.2f}, {m.di_context.stick_y:.2f})")
                    st.text(f"Magnitude: {m.di_context.stick_magnitude:.2f}")
                    st.text(f"Recommended: {m.di_context.recommended_direction}")
                elif m.stick_x is not None:
                    st.text(f"Position: ({m.stick_x:.2f}, {m.stick_y:.2f})")

            with col2:
                if m.calculator_verified:
                    st.markdown("**Calculator Analysis:**")
                    grade = m.details.get("di_grade", "N/A")
                    actual = m.details.get("actual_di_angle")
                    optimal = m.details.get("optimal_di_angle")

                    st.text(f"Grade: {grade}")
                    if actual is not None:
                        st.text(f"Your angle: {actual:.0f}°")
                    if optimal is not None:
                        st.text(f"Optimal angle: {optimal:.0f}°")
                    if actual is not None and optimal is not None:
                        diff = abs(actual - optimal)
                        if diff > 180:
                            diff = 360 - diff
                        st.text(f"Difference: {diff:.0f}°")

                    explanation = m.details.get("grade_explanation")
                    if explanation:
                        st.info(f"💡 {explanation}")
                else:
                    st.markdown("**Heuristic Analysis:**")
                    st.text("Based on stick magnitude thresholds")
                    st.text(f"Type: {m.type.value.replace('_', ' ').title()}")


def render_punish_analysis(result):
    """Render punish/combo analysis section."""
    st.subheader("👊 Punish Game Analysis")

    stats = result.stats.punish

    if stats.total_openings == 0:
        st.info("No punish data available for this replay.")
        return

    # Overview metrics
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric("Total Openings", stats.total_openings)
    with col2:
        st.metric("Total Damage", f"{stats.total_damage:.0f}%")
    with col3:
        st.metric("Avg Damage/Opening", f"{stats.average_damage_per_opening:.1f}%")
    with col4:
        opk = stats.openings_per_kill if stats.openings_per_kill > 0 else "N/A"
        st.metric("Openings/Kill", opk if isinstance(opk, str) else f"{opk:.1f}")

    st.markdown("---")

    # Combo/Conversion breakdown
    col1, col2 = st.columns(2)

    with col1:
        st.markdown("#### Offensive Combos (You hitting opponent)")

        if result.combos:
            st.metric("Total Combos", len(result.combos))
            total_combo_dmg = sum(c.total_damage for c in result.combos)
            st.metric("Total Combo Damage", f"{total_combo_dmg:.0f}%")

            for i, combo in enumerate(result.combos[:10]):
                with st.expander(f"Combo {i+1}: {combo.total_damage:.0f}% damage"):
                    st.text(f"Start: Frame {combo.start_frame}")
                    st.text(f"Hits: {combo.hit_count}")
                    st.text(f"Opener: {combo.opener or 'Unknown'}")
                    st.text(f"Start %: {combo.start_percent:.0f}%")
                    st.text(f"End %: {combo.end_percent:.0f}%")
                    st.text(f"Killed: {'Yes' if combo.killed else 'No'}")
        else:
            # Fall back to punish stats
            st.info(f"Detected {stats.total_openings} punish sequences")
            st.markdown(f"- **Kills:** {stats.kills}")
            st.markdown(f"- **Avg damage:** {stats.average_damage_per_opening:.1f}%")

    with col2:
        st.markdown("#### Combo Defense (Opponent hitting you)")

        if result.combo_defense:
            total_received = sum(c.total_damage for c in result.combo_defense)
            avg_received = total_received / len(result.combo_defense)

            st.metric("Combos Received", len(result.combo_defense))
            st.metric("Total Damage Taken", f"{total_received:.0f}%")
            st.metric("Avg Damage/Combo", f"{avg_received:.1f}%")

            for i, combo in enumerate(result.combo_defense[:5]):
                with st.expander(f"Combo {i+1}: {combo.total_damage:.0f}% ({combo.hit_count} hits)"):
                    st.text(f"Start: Frame {combo.start_frame}")
                    st.text(f"Start %: {combo.start_percent:.0f}%")
                    st.text(f"End %: {combo.end_percent:.0f}%")
                    st.text(f"Killed: {'Yes' if combo.killed else 'No'}")
        else:
            st.info("No combo defense data available")

    # Dropped punish analysis
    st.markdown("---")
    st.markdown("#### Dropped Punishes")

    dropped = [m for m in result.mistakes if m.type.value == "dropped_punish"]
    if dropped:
        for mistake in dropped[:5]:
            formatted = format_mistake(mistake)
            st.warning(f"⚠️ {formatted} @ {mistake.to_timestamp()}")
    else:
        st.success("No dropped punishes detected!")


def render_ai_divergence(result):
    """Render AI divergence analysis section."""
    st.subheader("🤖 AI Divergence Analysis")

    if not result.divergences:
        st.info(
            "No AI divergence data available. "
            "Enable AI analysis when running the analyzer to compare your inputs to AI predictions."
        )
        return

    st.markdown(
        f"**{len(result.divergences)} decision points analyzed** - "
        "These are moments where your actions differed from AI predictions."
    )

    # Summary metrics
    avg_severity = sum(d.severity for d in result.divergences) / len(result.divergences)
    high_severity_count = sum(1 for d in result.divergences if d.severity >= 0.5)

    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Total Divergences", len(result.divergences))
    with col2:
        st.metric("Avg Severity", f"{avg_severity:.2f}")
    with col3:
        st.metric("High Severity", high_severity_count, help="Divergences with severity >= 0.5")

    st.markdown("---")

    # Sort by severity
    sorted_divergences = sorted(result.divergences, key=lambda d: d.severity, reverse=True)

    st.markdown("#### Top Divergence Points")

    for i, div in enumerate(sorted_divergences[:10]):
        severity_color = "🔴" if div.severity >= 0.7 else "🟡" if div.severity >= 0.4 else "🟢"

        with st.expander(f"{severity_color} [{div.severity:.2f}] @ {div.to_timestamp()} - {div.situation}"):
            col1, col2 = st.columns(2)

            with col1:
                st.markdown("**Your Action:**")
                st.code(div.user_action or "None detected")

            with col2:
                st.markdown("**AI Suggested:**")
                st.code(div.ai_action or "Unknown")
                if div.ai_confidence:
                    st.text(f"Confidence: {div.ai_confidence:.1%}")

            if div.analysis_note:
                st.info(f"💡 {div.analysis_note}")

    # Situation breakdown
    st.markdown("---")
    st.markdown("#### Divergences by Situation")

    situation_counts = {}
    for div in result.divergences:
        sit = div.situation or "Unknown"
        situation_counts[sit] = situation_counts.get(sit, 0) + 1

    for situation, count in sorted(situation_counts.items(), key=lambda x: -x[1]):
        st.markdown(f"- **{situation}:** {count} divergences")
