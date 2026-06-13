"""Timeline visualization component."""

import streamlit as st
import pandas as pd

from mra.analysis import AnalysisResult
from mra.reporting import format_mistake


def render_timeline(result: AnalysisResult):
    """Render a timeline visualization of the game."""
    if not result.mistakes and not result.situation_transitions:
        st.info("No timeline data available.")
        return

    summary = result.summary
    total_frames = summary.duration_frames

    # Timeline view selector
    view_mode = st.radio(
        "Timeline View",
        ["Overview", "Detailed Events", "Situation Flow"],
        horizontal=True,
        key="timeline_view_mode"
    )

    if view_mode == "Overview":
        render_overview_timeline(result, total_frames)
    elif view_mode == "Detailed Events":
        render_detailed_timeline(result, total_frames)
    else:
        render_situation_flow(result, total_frames)


def render_overview_timeline(result: AnalysisResult, total_frames: int):
    """Render overview bar chart timeline."""
    # Group events by time buckets (every 10 seconds = 600 frames)
    bucket_size = 600
    num_buckets = (total_frames // bucket_size) + 1

    # Count events per bucket
    mistake_counts = [0] * num_buckets
    combo_counts = [0] * num_buckets
    situation_changes = [0] * num_buckets

    for mistake in result.mistakes:
        bucket = min(mistake.frame // bucket_size, num_buckets - 1)
        mistake_counts[bucket] += 1

    for combo in result.combos:
        bucket = min(combo.start_frame // bucket_size, num_buckets - 1)
        combo_counts[bucket] += 1

    for transition in result.situation_transitions:
        bucket = min(transition.frame // bucket_size, num_buckets - 1)
        situation_changes[bucket] += 1

    time_labels = [f"{i * 10}s" for i in range(num_buckets)]

    chart_data = pd.DataFrame({
        "Time": time_labels,
        "Mistakes": mistake_counts,
        "Combos": combo_counts,
        "Situation Changes": situation_changes,
    })

    st.bar_chart(
        chart_data.set_index("Time"),
        use_container_width=True,
    )

    # Legend
    col1, col2, col3 = st.columns(3)
    with col1:
        st.markdown("🔴 **Mistakes** - Detected errors")
    with col2:
        st.markdown("🟢 **Combos** - Punish sequences")
    with col3:
        st.markdown("🔵 **Situation Changes** - Game state transitions")

    # Situation breakdown
    render_situation_breakdown(result, total_frames)


def render_detailed_timeline(result: AnalysisResult, total_frames: int):
    """Render detailed interactive timeline with clickable events."""
    st.markdown("#### Game Events Timeline")

    # Combine all events into a single timeline
    events = []

    for mistake in result.mistakes:
        events.append({
            "frame": mistake.frame,
            "type": "mistake",
            "severity": mistake.severity,
            "description": format_mistake(mistake),
            "icon": "⚠️",
            "color": "#ff6b6b" if mistake.severity >= 0.5 else "#ffd93d"
        })

    for combo in result.combos:
        events.append({
            "frame": combo.start_frame,
            "type": "combo",
            "severity": min(combo.total_damage / 50, 1.0),  # Normalize
            "description": f"Combo: {combo.total_damage:.0f}% damage, {combo.hit_count} hits",
            "icon": "👊",
            "color": "#6bcb77"
        })

    for combo in result.combo_defense:
        events.append({
            "frame": combo.start_frame,
            "type": "combo_received",
            "severity": min(combo.total_damage / 50, 1.0),
            "description": f"Took combo: {combo.total_damage:.0f}% damage",
            "icon": "💥",
            "color": "#ff9f43"
        })

    # Sort by frame
    events.sort(key=lambda e: e["frame"])

    if not events:
        st.info("No events to display")
        return

    # Time range filter
    col1, col2 = st.columns(2)
    with col1:
        start_time = st.slider(
            "Start Time (seconds)",
            0,
            int(total_frames / 60),
            0,
            key="timeline_start"
        )
    with col2:
        end_time = st.slider(
            "End Time (seconds)",
            0,
            int(total_frames / 60),
            int(total_frames / 60),
            key="timeline_end"
        )

    start_frame = start_time * 60
    end_frame = end_time * 60

    # Filter events by time range
    filtered_events = [
        e for e in events
        if start_frame <= e["frame"] <= end_frame
    ]

    st.markdown(f"**{len(filtered_events)} events** in selected range")

    # Display events
    for event in filtered_events[:50]:  # Limit to 50 to avoid performance issues
        frame = event["frame"]
        total_seconds = frame / 60.0
        minutes = int(total_seconds // 60)
        seconds = total_seconds % 60
        timestamp = f"{minutes}:{seconds:05.2f}"

        with st.container():
            col1, col2, col3 = st.columns([1, 6, 2])
            with col1:
                st.markdown(f"### {event['icon']}")
            with col2:
                st.markdown(f"**{event['description']}**")
                st.caption(f"Frame {frame}")
            with col3:
                st.markdown(f"`{timestamp}`")
                if st.button("📋", key=f"copy_ts_{frame}", help="Copy timestamp"):
                    st.toast(f"Timestamp: {timestamp}")

    if len(filtered_events) > 50:
        st.warning(f"Showing first 50 of {len(filtered_events)} events. Narrow the time range to see more.")


def render_situation_flow(result: AnalysisResult, total_frames: int):
    """Render situation flow visualization."""
    st.markdown("#### Situation Flow")

    if not result.situation_transitions:
        st.info("No situation transitions detected")
        return

    # Show situation distribution as progress bars
    render_situation_breakdown(result, total_frames)

    st.markdown("---")
    st.markdown("#### Situation Transitions")

    # Group transitions by type
    transition_counts = {}
    for trans in result.situation_transitions:
        key = f"{trans.from_situation.value} → {trans.to_situation.value}"
        transition_counts[key] = transition_counts.get(key, 0) + 1

    # Sort by count
    sorted_transitions = sorted(transition_counts.items(), key=lambda x: -x[1])

    for transition, count in sorted_transitions[:10]:
        from_sit, to_sit = transition.split(" → ")
        from_label = from_sit.replace("_", " ").title()
        to_label = to_sit.replace("_", " ").title()

        # Color based on whether it's gaining or losing advantage
        if "advantage" in to_sit.lower():
            color = "🟢"
        elif "disadvantage" in to_sit.lower():
            color = "🔴"
        else:
            color = "⚪"

        st.markdown(f"{color} **{from_label}** → **{to_label}**: {count} times")

    # Stock loss moments
    st.markdown("---")
    st.markdown("#### Key Moments")

    key_frames = result.key_moments[:15]
    if key_frames:
        cols = st.columns(5)
        for i, frame in enumerate(key_frames):
            total_seconds = frame / 60.0
            minutes = int(total_seconds // 60)
            seconds = total_seconds % 60
            with cols[i % 5]:
                st.code(f"{minutes}:{seconds:05.2f}")
    else:
        st.info("No key moments identified")


def render_situation_breakdown(result: AnalysisResult, total_frames: int):
    """Render situation time distribution."""
    st.markdown("#### Situation Distribution")

    situation_frames = result.stats.situation_frames
    if situation_frames:
        for situation, frames in sorted(situation_frames.items(), key=lambda x: -x[1]):
            label = situation.value.replace("_", " ").title()
            percent = (frames / total_frames) * 100

            # Color based on situation type
            if "advantage" in situation.value.lower():
                color = "🟢"
            elif "disadvantage" in situation.value.lower():
                color = "🔴"
            else:
                color = "⚪"

            st.markdown(f"{color} **{label}:** {percent:.1f}%")
            st.progress(percent / 100)
    else:
        st.info("No situation data available")


def render_mini_timeline(result: AnalysisResult, height: int = 50):
    """Render a compact mini timeline for overview."""
    summary = result.summary
    total_frames = summary.duration_frames

    if total_frames == 0:
        return

    # Create a simple visual representation
    segments = 50
    segment_size = total_frames / segments

    # Count mistakes per segment
    counts = [0] * segments
    for mistake in result.mistakes:
        segment = int(min(mistake.frame / segment_size, segments - 1))
        counts[segment] += 1

    # Create visual bar
    max_count = max(counts) if counts else 1
    bars = []
    for count in counts:
        if count == 0:
            bars.append("▁")
        elif count <= max_count * 0.33:
            bars.append("▃")
        elif count <= max_count * 0.66:
            bars.append("▅")
        else:
            bars.append("▇")

    st.markdown(f"**Timeline:** {''.join(bars)}")
