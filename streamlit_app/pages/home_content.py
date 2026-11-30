"""Home page introducing the dashboard's main workflows."""

import streamlit as st


st.title("Norwegian Electricity Dashboard", icon=":material/electric_bolt:")
st.write(
    "Explore Norwegian hydropower reservoirs, historical weather and cross-border "
    "electricity transfers, then analyse patterns and forecast reservoir filling."
)
st.caption(
    "Area selections are shared between relevant pages. "
    "Each page keeps its own time controls."
)

st.divider()

explore, analyse, predict = st.columns(3, gap="large")

with explore:
    with st.container(border=True):
        st.subheader("Explore", icon=":material/travel_explore:")
        st.write("View geographic areas and examine the underlying energy data.")
        st.page_link(
            "pages/interactive_map.py",
            label="Interactive Map",
            icon=":material/map:",
        )
        st.page_link(
            "pages/reservoir_plots.py",
            label="Reservoir Plots & Table",
            icon=":material/monitoring:",
        )
        st.page_link(
            "pages/electricity_transfers.py",
            label="Electricity Transfers",
            icon=":material/electric_bolt:",
        )

with analyse:
    with st.container(border=True):
        st.subheader("Analyse", icon=":material/analytics:")
        st.write("Investigate seasonal patterns, unusual observations and correlations.")
        st.page_link(
            "pages/reservoir_analysis.py",
            label="Reservoir Analysis",
            icon=":material/water_drop:",
        )
        st.page_link(
            "pages/weather_analysis.py",
            label="Weather Analysis",
            icon=":material/partly_cloudy_day:",
        )
        st.page_link(
            "pages/weather_correlations.py",
            label="Weather Correlations",
            icon=":material/query_stats:",
        )

with predict:
    with st.container(border=True):
        st.subheader("Predict", icon=":material/trending_up:")
        st.write("Forecast future reservoir filling using River SNARIMAX.")
        st.page_link(
            "pages/reservoir_forecasting.py",
            label="Reservoir Forecasting",
            icon=":material/trending_up:",
        )

st.divider()
st.page_link("pages/about.py", label="About This Project", icon=":material/info:")
