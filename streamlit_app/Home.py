"""Configure the dashboard and group its pages by purpose."""

import streamlit as st


st.set_page_config(
    page_title="Norwegian Electricity Dashboard",
    page_icon=":material/electric_bolt:",
    layout="wide",
)

home = st.Page("pages/home_content.py", title="Home", icon=":material/home:", default=True)
map_page = st.Page("pages/interactive_map.py", title="Interactive Map", icon=":material/map:")
plots = st.Page("pages/reservoir_plots.py", title="Reservoir Plots & Table", icon=":material/monitoring:")
flows = st.Page("pages/electricity_transfers.py", title="Electricity Transfers", icon=":material/electric_bolt:")
reservoir_analysis = st.Page("pages/reservoir_analysis.py", title="Reservoir Analysis", icon=":material/water_drop:")
weather_analysis = st.Page("pages/weather_analysis.py", title="Weather Analysis", icon=":material/partly_cloudy_day:")
correlations = st.Page("pages/weather_correlations.py", title="Weather Correlations", icon=":material/query_stats:")
forecast = st.Page("pages/reservoir_forecasting.py", title="Reservoir Forecasting", icon=":material/trending_up:")
about = st.Page("pages/about.py", title="About", icon=":material/info:")

pages = {
    "Home": [home],
    "Explore": [map_page, plots, flows],
    "Analyse": [reservoir_analysis, weather_analysis, correlations],
    "Predict": [forecast],
    "Project": [about],
}

st.navigation(pages).run()