"""Filter components for event list."""


import streamlit as st

from mra.analysis import AnalysisResult, MistakeType, Situation
from mra.gui.state import get_state


def render_filters(result: AnalysisResult) -> dict:
    """Render filter controls and return filter settings."""
    state = get_state()
    filters = {}

    # Mistake type filter
    mistake_types = list(set(m.type for m in result.mistakes))

    if mistake_types:
        type_labels = {
            MistakeType.MISSED_LCANCEL: "🦵 Missed L-Cancel",
            MistakeType.MISSED_TECH: "⬇️ Missed Tech",
            MistakeType.NO_DI: "🎯 No DI",
            MistakeType.BAD_DI: "↗️ Bad DI",
            MistakeType.PANIC_OPTION: "😰 Panic Option",
            MistakeType.DROPPED_PUNISH: "👊 Dropped Punish",
            MistakeType.DROPPED_EDGEGUARD: "🌊 Dropped Edgeguard",
            MistakeType.UNSAFE_OPTION: "⚠️ Unsafe Option",
        }

        selected_types = st.multiselect(
            "Event Types",
            options=mistake_types,
            format_func=lambda x: type_labels.get(x, x.value),
            default=None,
            key="filter_types",
        )

        if selected_types:
            filters["types"] = set(selected_types)

    # Severity filter
    filters["min_severity"] = st.slider(
        "Min Severity",
        min_value=0.0,
        max_value=1.0,
        value=state.severity_threshold,
        step=0.1,
        key="filter_severity",
    )

    # Situation filter
    situations = list(set(
        m.situation for m in result.mistakes
        if m.situation is not None
    ))

    if situations:
        situation_labels = {
            Situation.NEUTRAL: "⚖️ Neutral",
            Situation.ADVANTAGE_COMBO: "⬆️ Advantage (Combo)",
            Situation.ADVANTAGE_EDGEGUARD: "🌊 Advantage (Edgeguard)",
            Situation.DISADVANTAGE_HITSTUN: "⬇️ Disadvantage (Hitstun)",
            Situation.DISADVANTAGE_OFFSTAGE: "🌊 Disadvantage (Offstage)",
            Situation.DISADVANTAGE_LEDGE: "📍 Disadvantage (Ledge)",
        }

        selected_situation = st.selectbox(
            "Situation",
            options=["All"] + situations,
            format_func=lambda x: situation_labels.get(x, str(x)) if x != "All" else "All Situations",
            key="filter_situation",
        )

        if selected_situation != "All":
            filters["situation"] = selected_situation

    # Quick filters
    st.markdown("#### Quick Filters")

    col1, col2 = st.columns(2)

    with col1:
        if st.button("🔴 High Severity", use_container_width=True):
            filters["min_severity"] = 0.6

    with col2:
        if st.button("🔄 Reset", use_container_width=True):
            st.rerun()

    return filters
