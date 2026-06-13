"""Home page with file upload and analysis controls."""

import tempfile
from pathlib import Path

import streamlit as st

from mra.gui.state import get_state, reset_analysis_state, add_recent_analysis


def render_home_page():
    """Render the home/upload page."""
    state = get_state()

    st.title("📤 Upload & Analyze")

    # File upload section
    col1, col2 = st.columns([2, 1])

    with col1:
        st.subheader("Upload Replay")

        uploaded_file = st.file_uploader(
            "Drop your .slp file here",
            type=["slp"],
            help="Upload a Slippi replay file (.slp) to analyze",
        )

        if uploaded_file is not None:
            state.uploaded_file = uploaded_file
            st.success(f"📁 Loaded: {uploaded_file.name}")

    with col2:
        st.subheader("Analysis Settings")

        # Character selection
        characters = ["Fox", "Falco", "Marth", "Sheik", "Captain Falcon", "Jigglypuff", "Peach"]
        state.character = st.selectbox(
            "Your Character",
            characters,
            index=0,
            help="Select the character you're playing as",
        ).lower()

        # Matchup selection (optional)
        state.matchup = st.selectbox(
            "Opponent Character (optional)",
            ["Any"] + characters,
            index=0,
            help="Select opponent character for matchup-specific analysis",
        )
        if state.matchup == "Any":
            state.matchup = None
        else:
            state.matchup = state.matchup.lower()

        # AI analysis toggle
        state.enable_ai = st.checkbox(
            "Enable AI Analysis",
            value=False,
            help="Compare your inputs to AI predictions (slower)",
        )

        # Calculator enhancement toggle
        state.enable_calculator = st.checkbox(
            "Enable Calculator Enhancement",
            value=True,
            help="Use iKneeData knockback calculator for accurate DI grading and kill percent analysis",
        )

    # Analyze button
    st.markdown("---")

    if state.uploaded_file is not None:
        if st.button("🔍 Analyze Replay", type="primary", use_container_width=True):
            run_analysis()
    else:
        st.info("👆 Upload a replay file to begin analysis")

    # Analysis progress
    if state.is_analyzing:
        st.markdown("---")
        render_analysis_progress()

    # Analysis error
    if state.analysis_error:
        st.error(f"❌ Analysis failed: {state.analysis_error}")

    # Recent analyses
    st.markdown("---")
    render_recent_analyses()


def run_analysis():
    """Run analysis on the uploaded file."""
    state = get_state()
    reset_analysis_state()
    state.is_analyzing = True

    try:
        # Save uploaded file to temp location
        with tempfile.NamedTemporaryFile(suffix=".slp", delete=False) as tmp:
            tmp.write(state.uploaded_file.getvalue())
            tmp_path = Path(tmp.name)

        state.replay_path = tmp_path

        # Progress indicators
        progress_bar = st.progress(0)
        status_text = st.empty()

        # Stage 1: Parsing
        status_text.text("📖 Parsing replay file...")
        progress_bar.progress(10)

        from mra.parsing import parse_replay
        game_data = parse_replay(tmp_path)

        # Stage 2: Analysis
        status_text.text("🔬 Running analysis...")
        progress_bar.progress(40)

        from mra.analysis import AnalysisEngine
        from mra.knowledge.loader import KnowledgeBase

        # Try to load knowledge base from settings path
        kb = None
        kb_path = Path(state.knowledge_path) if state.knowledge_path else Path("knowledge")
        if kb_path.exists():
            try:
                kb = KnowledgeBase(kb_path)
                kb.load_all()
            except Exception as kb_error:
                status_text.text(f"⚠️ Knowledge base warning: {kb_error}")
                # Continue without knowledge base

        engine = AnalysisEngine(
            knowledge_base=kb,
            enable_ai_analysis=state.enable_ai,
            calculator_enhanced=state.enable_calculator,
        )

        # Track if calculator is available
        state.calculator_available = engine.calculator is not None

        # Stage 3: Running detectors
        if state.enable_calculator:
            if state.calculator_available:
                status_text.text("🔢 Running calculator-enhanced detection...")
            else:
                status_text.text("⚠️ Calculator unavailable, using heuristic detection...")
        else:
            status_text.text("🎯 Detecting mistakes...")
        progress_bar.progress(70)

        result = engine.analyze(game_data)

        # Stage 4: Complete
        progress_bar.progress(100)
        status_text.text("✅ Analysis complete!")

        state.analysis_result = result
        state.is_analyzing = False

        # Add to recent
        add_recent_analysis(state.uploaded_file.name, result)

        st.success("Analysis complete! Go to the Report page to view results.")
        st.rerun()

    except ValueError as e:
        # Expected errors (empty game, too short, etc.)
        state.is_analyzing = False
        state.analysis_error = str(e)
        st.rerun()
    except Exception as e:
        # Unexpected errors
        state.is_analyzing = False
        state.analysis_error = f"Unexpected error: {type(e).__name__}: {e}"
        st.rerun()


def render_analysis_progress():
    """Render analysis progress indicators."""
    state = get_state()

    st.subheader("Analysis Progress")

    stages = ["Parsing", "Classification", "Detection", "Report"]
    current_stage_idx = min(int(state.analysis_progress * 4), 3)

    cols = st.columns(4)
    for i, (col, stage) in enumerate(zip(cols, stages)):
        with col:
            if i < current_stage_idx:
                st.markdown(f"✅ {stage}")
            elif i == current_stage_idx:
                st.markdown(f"⏳ {stage}")
            else:
                st.markdown(f"⬜ {stage}")


def render_recent_analyses():
    """Render list of recent analyses."""
    state = get_state()

    st.subheader("Recent Analyses")

    if not state.recent_analyses:
        st.info("No recent analyses. Upload a replay to get started!")
        return

    for entry in state.recent_analyses[:5]:
        col1, col2, col3 = st.columns([2, 1, 1])
        with col1:
            st.text(entry["name"])
        with col2:
            result_color = "🟢" if entry["result"] == "Win" else "🔴"
            st.text(f"{result_color} {entry['character']} vs {entry['opponent']}")
        with col3:
            st.text(f"⚠️ {entry['mistakes']} mistakes")
