"""Event card and list components."""

from typing import Optional

import streamlit as st

from mra.analysis import AnalysisResult, MistakeEvent, MistakeType
from mra.gui.state import get_state


def get_severity_color(severity: float) -> str:
    """Get color based on severity."""
    if severity >= 0.7:
        return "#ff6b6b"  # Red
    elif severity >= 0.4:
        return "#ffd93d"  # Yellow
    else:
        return "#6bcb77"  # Green


def get_severity_emoji(severity: float) -> str:
    """Get emoji based on severity."""
    if severity >= 0.7:
        return "🔴"
    elif severity >= 0.4:
        return "🟡"
    else:
        return "🟢"


def get_mistake_icon(mistake_type: MistakeType) -> str:
    """Get icon for mistake type."""
    icons = {
        MistakeType.MISSED_LCANCEL: "🦵",
        MistakeType.MISSED_TECH: "⬇️",
        MistakeType.NO_DI: "🎯",
        MistakeType.BAD_DI: "↗️",
        MistakeType.PANIC_OPTION: "😰",
        MistakeType.DROPPED_PUNISH: "👊",
        MistakeType.DROPPED_EDGEGUARD: "🌊",
        MistakeType.UNSAFE_OPTION: "⚠️",
    }
    return icons.get(mistake_type, "❓")


def render_event_card(mistake: MistakeEvent, index: int):
    """Render a single event card."""
    state = get_state()

    get_severity_color(mistake.severity)
    severity_emoji = get_severity_emoji(mistake.severity)
    icon = get_mistake_icon(mistake.type)

    # Card container
    with st.container():
        col1, col2, col3 = st.columns([1, 4, 1])

        with col1:
            st.markdown(f"### {icon}")

        with col2:
            st.markdown(f"**{mistake.description}**")
            st.markdown(f"⏱️ {mistake.to_timestamp()} | Frame {mistake.frame}")

            # Show details if expanded
            if state.selected_event_index == index:
                if mistake.details:
                    with st.expander("Details", expanded=True):
                        for key, value in mistake.details.items():
                            st.text(f"{key}: {value}")

        with col3:
            st.markdown(f"{severity_emoji} {mistake.severity:.1f}")

            # Copy timestamp button
            if st.button("📋", key=f"copy_{index}", help="Copy timestamp"):
                st.toast(f"Copied: {mistake.to_timestamp()}")

        # Click to expand
        if st.button("Details", key=f"expand_{index}", use_container_width=True):
            if state.selected_event_index == index:
                state.selected_event_index = None
            else:
                state.selected_event_index = index
            st.rerun()

    st.markdown("---")


def render_event_list(result: AnalysisResult, filters: Optional[dict] = None):
    """Render the list of events."""
    get_state()

    mistakes = result.mistakes

    # Apply filters
    if filters:
        if filters.get("types"):
            mistakes = [m for m in mistakes if m.type in filters["types"]]
        if filters.get("min_severity"):
            mistakes = [m for m in mistakes if m.severity >= filters["min_severity"]]
        if filters.get("situation"):
            mistakes = [m for m in mistakes if m.situation == filters["situation"]]

    # Sort by frame
    mistakes = sorted(mistakes, key=lambda m: m.frame)

    if not mistakes:
        st.info("No events match the current filters.")
        return

    st.markdown(f"Showing {len(mistakes)} events")

    # Pagination
    page_size = 10
    total_pages = (len(mistakes) + page_size - 1) // page_size

    if total_pages > 1:
        page = st.number_input(
            "Page",
            min_value=1,
            max_value=total_pages,
            value=1,
            key="event_page",
        )
        start_idx = (page - 1) * page_size
        end_idx = min(start_idx + page_size, len(mistakes))
        page_mistakes = mistakes[start_idx:end_idx]
    else:
        page_mistakes = mistakes

    # Render events
    for i, mistake in enumerate(page_mistakes):
        render_event_card(mistake, i)
