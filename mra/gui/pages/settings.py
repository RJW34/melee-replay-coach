"""Settings page."""

import streamlit as st
from pathlib import Path

from mra.gui.state import get_state


def render_settings_page():
    """Render the settings page."""
    state = get_state()

    st.title("⚙️ Settings")

    # Analysis settings
    st.subheader("Analysis Settings")

    col1, col2 = st.columns(2)

    with col1:
        state.severity_threshold = st.slider(
            "Minimum Severity Threshold",
            min_value=0.0,
            max_value=1.0,
            value=state.severity_threshold,
            step=0.1,
            help="Hide events below this severity level",
        )

    with col2:
        state.show_divergence_details = st.checkbox(
            "Show AI Divergence Details",
            value=state.show_divergence_details,
            help="Show detailed AI prediction comparisons",
        )

    st.markdown("---")

    # Paths
    st.subheader("Paths")

    state.knowledge_path = st.text_input(
        "Knowledge Base Path",
        value=state.knowledge_path,
        help="Path to the knowledge base YAML files",
    )

    if Path(state.knowledge_path).exists():
        st.success(f"✅ Knowledge base found at: {state.knowledge_path}")
    else:
        st.warning(f"⚠️ Knowledge base not found at: {state.knowledge_path}")

    state.model_path = st.text_input(
        "AI Model Path (optional)",
        value=state.model_path,
        help="Path to slippi-ai model for AI analysis",
    )

    st.markdown("---")

    # About
    st.subheader("About")

    st.markdown("""
    **Melee Replay Analyzer (MRA)** analyzes Super Smash Bros. Melee replay files
    and provides actionable coaching feedback.

    **Features:**
    - L-cancel rate tracking
    - Missed tech detection
    - DI quality analysis
    - Dropped punish/edgeguard detection
    - AI divergence analysis

    **Version:** 0.1.0
    """)

    # Reset button
    st.markdown("---")

    if st.button("🔄 Reset All Settings", type="secondary"):
        state.severity_threshold = 0.2
        st.success("Settings reset to defaults!")
        st.rerun()
