"""Configure the dashboard and its Streamlit navigation."""

import streamlit as st


st.set_page_config(
    page_title="Norwegian Electricity Dashboard",
    page_icon=":material/electric_bolt:",
    layout="wide",
)

home = st.Page("pages/home_content.py", title="Home", icon=":material/home:", default=True)
map_page = st.Page("pages/interactive_map.py", title="Interactive Map", icon=":material/map:")
plots = st.Page("pages/reservoir_plots.py", title="Reservoir Plots", icon=":material/monitoring:")
analysis = st.Page("pages/reservoir_analysis.py", title="Reservoir Analysis", icon=":material/water_drop:")
weather = st.Page("pages/weather_analysis.py", title="Weather Analysis", icon=":material/partly_cloudy_day:")
correlations = st.Page("pages/weather_correlations.py", title="Weather Correlations", icon=":material/query_stats:")
forecast = st.Page("pages/reservoir_forecasting.py", title="Reservoir Forecasting", icon=":material/trending_up:")
flows = st.Page("pages/electricity_transfers.py", title="Cross-border Electricity Transfers", icon=":material/electric_bolt:")
about = st.Page("pages/about.py", title="About", icon=":material/info:")

st.navigation([home, map_page, plots, analysis, weather, correlations, forecast, flows, about]).run()