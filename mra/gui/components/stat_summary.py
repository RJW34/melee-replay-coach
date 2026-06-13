"""Statistics summary component."""

import streamlit as st

from mra.analysis import AnalysisResult


def render_stat_summary(result: AnalysisResult):
    """Render summary statistics."""
    stats = result.stats

    st.subheader("📊 Key Statistics")

    col1, col2, col3, col4 = st.columns(4)

    with col1:
        lc = stats.lcancel
        if lc.total_aerials > 0:
            st.metric(
                label="L-Cancel Rate",
                value=f"{lc.rate:.1f}%",
                delta=f"{lc.successful_lcancels}/{lc.total_aerials}",
            )
        else:
            st.metric(label="L-Cancel Rate", value="N/A")

    with col2:
        tech = stats.tech
        if tech.total_tech_situations > 0:
            st.metric(
                label="Tech Rate",
                value=f"{tech.rate:.1f}%",
                delta=f"{tech.successful_techs}/{tech.total_tech_situations}",
            )
        else:
            st.metric(label="Tech Rate", value="N/A")

    with col3:
        punish = stats.punish
        if punish.total_openings > 0:
            st.metric(
                label="Avg Punish Damage",
                value=f"{punish.average_damage_per_opening:.1f}%",
                delta=f"{punish.total_openings} openings",
            )
        else:
            st.metric(label="Avg Punish Damage", value="N/A")

    with col4:
        st.metric(
            label="Total Mistakes",
            value=len(result.mistakes),
            delta=f"{len(result.get_mistakes_by_severity(0.5))} severe",
            delta_color="inverse",
        )

    # Input quality if available
    input_stats = stats.input_quality
    if input_stats.di_quality_rates:
        st.markdown("#### Input Quality")

        col1, col2, col3 = st.columns(3)

        with col1:
            good_rate = input_stats.di_quality_rates.get("good", 0) + input_stats.di_quality_rates.get("optimal", 0)
            st.metric(
                label="Good DI Rate",
                value=f"{good_rate:.1f}%",
            )

        with col2:
            if input_stats.total_sdi_inputs > 0:
                st.metric(
                    label="SDI Inputs",
                    value=input_stats.total_sdi_inputs,
                    delta=f"{input_stats.avg_sdi_per_hitstun:.1f}/hitstun",
                )

        with col3:
            if input_stats.dash_dance_instances > 0:
                st.metric(
                    label="Dash Dances",
                    value=input_stats.dash_dance_instances,
                )
