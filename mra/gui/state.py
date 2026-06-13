"""Session state management for the Streamlit GUI."""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

import streamlit as st

from mra.analysis import AnalysisResult


@dataclass
class SessionState:
    """Manages session state across Streamlit pages."""

    # File handling
    uploaded_file: Optional[Any] = None
    replay_path: Optional[Path] = None

    # Analysis settings
    character: str = "fox"
    matchup: Optional[str] = None
    enable_ai: bool = False
    enable_calculator: bool = True  # Calculator enhancement enabled by default
    severity_threshold: float = 0.2
    show_divergence_details: bool = True
    knowledge_path: str = "knowledge"
    model_path: str = ""

    # Analysis state
    is_analyzing: bool = False
    analysis_progress: float = 0.0
    analysis_stage: str = ""
    analysis_result: Optional[AnalysisResult] = None
    analysis_error: Optional[str] = None
    calculator_available: bool = False  # Whether calculator was available during analysis

    # Navigation
    selected_event_index: Optional[int] = None

    # Recent analyses
    recent_analyses: list[dict] = field(default_factory=list)


def get_state() -> SessionState:
    """Get or create session state."""
    if "mra_state" not in st.session_state:
        st.session_state.mra_state = SessionState()
    return st.session_state.mra_state


def reset_analysis_state():
    """Reset analysis-related state."""
    state = get_state()
    state.is_analyzing = False
    state.analysis_progress = 0.0
    state.analysis_stage = ""
    state.analysis_result = None
    state.analysis_error = None
    state.selected_event_index = None


def add_recent_analysis(replay_name: str, result: AnalysisResult):
    """Add an analysis to the recent list."""
    state = get_state()
    summary = result.summary

    entry = {
        "name": replay_name,
        "character": summary.player_character.name,
        "opponent": summary.opponent_character.name,
        "stage": summary.stage.name,
        "result": "Win" if summary.player_won else "Loss",
        "mistakes": len(result.mistakes),
    }

    # Keep only last 10
    state.recent_analyses.insert(0, entry)
    state.recent_analyses = state.recent_analyses[:10]
