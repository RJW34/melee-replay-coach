"""Main Streamlit application entry point."""

import streamlit as st

from mra.gui.state import get_state

# Page configuration
st.set_page_config(
    page_title="Melee Replay Coach",
    page_icon="🎮",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Custom CSS
st.markdown("""
<style>
    .stMetric {
        background-color: #1e1e1e;
        padding: 10px;
        border-radius: 5px;
    }
    .mistake-card {
        border-left: 3px solid #ff6b6b;
        padding-left: 10px;
        margin: 10px 0;
    }
    .event-severity-high {
        color: #ff6b6b;
    }
    .event-severity-medium {
        color: #ffd93d;
    }
    .event-severity-low {
        color: #6bcb77;
    }
</style>
""", unsafe_allow_html=True)


def main():
    """Main application entry point."""
    get_state()

    # Sidebar navigation
    st.sidebar.title("Melee Replay Coach")
    st.sidebar.markdown("Replay analysis and coaching feedback")

    page = st.sidebar.radio(
        "Navigation",
        ["📤 Upload & Analyze", "📊 Report", "⚙️ Settings"],
        label_visibility="collapsed",
    )

    if page == "📤 Upload & Analyze":
        from mra.gui.pages.home import render_home_page
        render_home_page()
    elif page == "📊 Report":
        from mra.gui.pages.report import render_report_page
        render_report_page()
    elif page == "⚙️ Settings":
        from mra.gui.pages.settings import render_settings_page
        render_settings_page()

    # Footer
    st.sidebar.markdown("---")
    st.sidebar.markdown(
        "Built with [Melee Replay Coach](https://github.com/RJW34/melee-replay-coach) • "
        "[Report Issue](https://github.com/RJW34/melee-replay-coach/issues)"
    )


if __name__ == "__main__":
    main()
